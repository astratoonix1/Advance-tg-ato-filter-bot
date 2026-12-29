import express, { type Request, type Response } from 'express';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
import JSZip from 'jszip';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const PROJECT_ROOT = path.resolve(__dirname, 'raj_movie_bot');
const DIST_ROOT = path.resolve(__dirname, 'dist');
const PORT = Number(process.env.PORT || 3000);
const isProduction = process.env.NODE_ENV === 'production';

interface TreeNode {
  name: string;
  path: string;
  type: 'file' | 'directory';
  size?: number;
  lines?: number;
  ext?: string;
  children?: TreeNode[];
}

interface SearchHit {
  path: string;
  line: number;
  snippet: string;
}

const SKIP_DIRS = new Set(['__pycache__', '.pytest_cache', '.venv', 'venv', 'node_modules', '.git']);
const IMAGE_EXTS = new Set(['.jpg', '.jpeg', '.png', '.webp', '.gif']);

function resolveSafeProjectPath(relPath: string): string | null {
  const cleaned = relPath.replace(/^\/+/, '').replace(/\\/g, '/');
  if (!cleaned || cleaned.includes('..') || cleaned.includes('\0')) {
    return null;
  }
  const resolved = path.resolve(PROJECT_ROOT, cleaned);
  if (resolved !== PROJECT_ROOT && !resolved.startsWith(PROJECT_ROOT + path.sep)) {
    return null;
  }
  return resolved;
}

function scanTree(dir: string, relBase = ''): { nodes: TreeNode[]; fileCount: number; pyCount: number; totalLines: number; totalBytes: number; testFiles: number } {
  const entries = fs.readdirSync(dir, { withFileTypes: true }).filter((e) => !SKIP_DIRS.has(e.name));
  entries.sort((a, b) => {
    if (a.isDirectory() !== b.isDirectory()) return a.isDirectory() ? -1 : 1;
    return a.name.localeCompare(b.name);
  });

  const nodes: TreeNode[] = [];
  let fileCount = 0;
  let pyCount = 0;
  let totalLines = 0;
  let totalBytes = 0;
  let testFiles = 0;

  for (const entry of entries) {
    const absPath = path.join(dir, entry.name);
    const relPath = relBase ? `${relBase}/${entry.name}` : entry.name;

    if (entry.isDirectory()) {
      const sub = scanTree(absPath, relPath);
      fileCount += sub.fileCount;
      pyCount += sub.pyCount;
      totalLines += sub.totalLines;
      totalBytes += sub.totalBytes;
      testFiles += sub.testFiles;
      nodes.push({
        name: entry.name,
        path: relPath,
        type: 'directory',
        children: sub.nodes,
      });
    } else if (entry.isFile()) {
      const stat = fs.statSync(absPath);
      const ext = path.extname(entry.name).toLowerCase() || (entry.name.startsWith('.') ? entry.name.toLowerCase() : 'file');
      let lines = 0;
      if (!IMAGE_EXTS.has(ext)) {
        const content = fs.readFileSync(absPath, 'utf-8');
        lines = content.length === 0 ? 0 : content.split(/\r?\n/).length;
      }

      fileCount += 1;
      totalLines += lines;
      totalBytes += stat.size;
      if (ext === '.py') pyCount += 1;
      if (relPath.startsWith('tests/') && entry.name.startsWith('test_')) testFiles += 1;

      nodes.push({
        name: entry.name,
        path: relPath,
        type: 'file',
        size: stat.size,
        lines,
        ext,
      });
    }
  }

  return { nodes, fileCount, pyCount, totalLines, totalBytes, testFiles };
}

function addDirToZip(zip: JSZip, dir: string, relBase = 'raj_movie_bot'): void {
  const entries = fs.readdirSync(dir, { withFileTypes: true }).filter((e) => !SKIP_DIRS.has(e.name));
  for (const entry of entries) {
    const absPath = path.join(dir, entry.name);
    const zipPath = `${relBase}/${entry.name}`;
    if (entry.isDirectory()) {
      addDirToZip(zip, absPath, zipPath);
    } else if (entry.isFile()) {
      zip.file(zipPath, fs.readFileSync(absPath));
    }
  }
}

function searchFiles(dir: string, needle: string, relBase = '', hits: SearchHit[] = [], limit = 80): SearchHit[] {
  if (hits.length >= limit) return hits;
  const entries = fs.readdirSync(dir, { withFileTypes: true }).filter((e) => !SKIP_DIRS.has(e.name));
  const lower = needle.toLowerCase();

  for (const entry of entries) {
    if (hits.length >= limit) break;
    const absPath = path.join(dir, entry.name);
    const relPath = relBase ? `${relBase}/${entry.name}` : entry.name;
    if (entry.isDirectory()) {
      searchFiles(absPath, needle, relPath, hits, limit);
    } else if (entry.isFile()) {
      const ext = path.extname(entry.name).toLowerCase();
      if (IMAGE_EXTS.has(ext)) continue;
      const lines = fs.readFileSync(absPath, 'utf-8').split(/\r?\n/);
      for (let i = 0; i < lines.length; i += 1) {
        if (lines[i].toLowerCase().includes(lower)) {
          hits.push({
            path: relPath,
            line: i + 1,
            snippet: lines[i].trim().slice(0, 140),
          });
          if (hits.length >= limit) break;
        }
      }
    }
  }
  return hits;
}

async function startServer(): Promise<void> {
  const app = express();
  app.use(express.json());

  app.get('/api/project/tree', (_req: Request, res: Response) => {
    try {
      if (!fs.existsSync(PROJECT_ROOT)) {
        res.status(404).json({ error: 'Project directory not found' });
        return;
      }
      const result = scanTree(PROJECT_ROOT);
      res.json({
        rootName: 'raj_movie_bot',
        stats: {
          fileCount: result.fileCount,
          pyCount: result.pyCount,
          totalLines: result.totalLines,
          totalBytes: result.totalBytes,
          testFiles: result.testFiles,
        },
        tree: result.nodes,
      });
    } catch (err) {
      res.status(500).json({ error: 'Failed to read project tree', detail: String(err) });
    }
  });

  app.get('/api/project/file', (req: Request, res: Response) => {
    const relPath = String(req.query.path || '');
    const safePath = resolveSafeProjectPath(relPath);
    if (!safePath || !fs.existsSync(safePath) || !fs.statSync(safePath).isFile()) {
      res.status(404).json({ error: 'File not found' });
      return;
    }
    try {
      const content = fs.readFileSync(safePath, 'utf-8');
      const stat = fs.statSync(safePath);
      res.json({
        path: relPath,
        name: path.basename(safePath),
        size: stat.size,
        lines: content.length === 0 ? 0 : content.split(/\r?\n/).length,
        content,
      });
    } catch (err) {
      res.status(500).json({ error: 'Failed to read file', detail: String(err) });
    }
  });

  app.get('/api/project/asset', (req: Request, res: Response) => {
    const relPath = String(req.query.path || '');
    const safePath = resolveSafeProjectPath(relPath);
    if (!safePath || !fs.existsSync(safePath) || !fs.statSync(safePath).isFile()) {
      res.status(404).json({ error: 'Asset not found' });
      return;
    }
    const ext = path.extname(safePath).toLowerCase();
    const mimeMap: Record<string, string> = {
      '.jpg': 'image/jpeg',
      '.jpeg': 'image/jpeg',
      '.png': 'image/png',
      '.webp': 'image/webp',
      '.gif': 'image/gif',
    };
    const mime = mimeMap[ext];
    if (!mime) {
      res.status(400).json({ error: 'Unsupported asset type' });
      return;
    }
    res.setHeader('Content-Type', mime);
    res.sendFile(safePath);
  });

  app.get('/api/project/search', (req: Request, res: Response) => {
    const q = String(req.query.q || '').trim();
    if (q.length < 2) {
      res.json({ query: q, hits: [] });
      return;
    }
    try {
      const hits = searchFiles(PROJECT_ROOT, q);
      res.json({ query: q, hits });
    } catch (err) {
      res.status(500).json({ error: 'Search failed', detail: String(err) });
    }
  });

  app.get('/api/project/download', async (_req: Request, res: Response) => {
    try {
      if (!fs.existsSync(PROJECT_ROOT)) {
        res.status(404).json({ error: 'Project directory not found' });
        return;
      }
      const zip = new JSZip();
      addDirToZip(zip, PROJECT_ROOT);
      const buffer = await zip.generateAsync({ type: 'nodebuffer', compression: 'DEFLATE', compressionOptions: { level: 6 } });
      res.setHeader('Content-Type', 'application/zip');
      res.setHeader('Content-Disposition', 'attachment; filename="raj_movie_bot.zip"');
      res.setHeader('Content-Length', String(buffer.length));
      res.send(buffer);
    } catch (err) {
      res.status(500).json({ error: 'Failed to generate ZIP archive', detail: String(err) });
    }
  });

  if (!isProduction) {
    const { createServer: createViteServer } = await import('vite');
    const vite = await createViteServer({
      server: { middlewareMode: true },
      appType: 'spa',
    });
    app.use(vite.middlewares);
  } else {
    app.use(express.static(DIST_ROOT));
    app.get('*', (_req: Request, res: Response) => {
      res.sendFile(path.join(DIST_ROOT, 'index.html'));
    });
  }

  app.listen(PORT, '0.0.0.0', () => {
    console.log(`Raj Movie Bot Studio listening on http://localhost:${PORT}`);
  });
}

startServer().catch((err) => {
  console.error('Failed to start server:', err);
  process.exit(1);
});
