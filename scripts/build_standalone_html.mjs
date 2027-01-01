import { execSync } from 'child_process';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT = path.resolve(__dirname, '..');
const DIST = path.join(ROOT, 'dist');
const PROJECT_ROOT = path.join(ROOT, 'raj_movie_bot');
const OUT_FILE = path.join(ROOT, 'public', 'raj_movie_bot_preview.html');

const SKIP_DIRS = new Set(['__pycache__', '.pytest_cache', '.venv', 'venv', 'node_modules', '.git']);
const IMAGE_EXTS = new Set(['.jpg', '.jpeg', '.png', '.webp', '.gif']);

const EMBED_FILES = new Set([
  'Dockerfile',
  'docker-compose.yml',
  'requirements.txt',
  'render.yaml',
  'koyeb.yaml',
  'Procfile',
  '.env.example',
  'runtime.txt',
  'README.md',
  'bot.py',
  'config.py',
]);

function scanProject(dir, relBase = '') {
  const entries = fs.readdirSync(dir, { withFileTypes: true }).filter((e) => !SKIP_DIRS.has(e.name));
  entries.sort((a, b) => {
    if (a.isDirectory() !== b.isDirectory()) return a.isDirectory() ? -1 : 1;
    return a.name.localeCompare(b.name);
  });

  const nodes = [];
  const files = {};
  let fileCount = 0;
  let pyCount = 0;
  let totalLines = 0;
  let totalBytes = 0;
  let testFiles = 0;

  for (const entry of entries) {
    const absPath = path.join(dir, entry.name);
    const relPath = relBase ? `${relBase}/${entry.name}` : entry.name;

    if (entry.isDirectory()) {
      const sub = scanProject(absPath, relPath);
      fileCount += sub.fileCount;
      pyCount += sub.pyCount;
      totalLines += sub.totalLines;
      totalBytes += sub.totalBytes;
      testFiles += sub.testFiles;
      Object.assign(files, sub.files);
      nodes.push({ name: entry.name, path: relPath, type: 'directory', children: sub.nodes });
    } else if (entry.isFile()) {
      const stat = fs.statSync(absPath);
      const ext = path.extname(entry.name).toLowerCase() || (entry.name.startsWith('.') ? entry.name.toLowerCase() : 'file');
      let lines = 0;
      if (!IMAGE_EXTS.has(ext) && ext !== '.mp3' && ext !== '.mp4') {
        const content = fs.readFileSync(absPath, 'utf-8');
        lines = content.length === 0 ? 0 : content.split(/\r?\n/).length;
        if (EMBED_FILES.has(relPath)) {
          files[relPath] = { path: relPath, name: entry.name, size: stat.size, lines, content };
        }
      }
      fileCount += 1;
      totalLines += lines;
      totalBytes += stat.size;
      if (ext === '.py') pyCount += 1;
      if (relPath.startsWith('tests/') && entry.name.startsWith('test_')) testFiles += 1;
      nodes.push({ name: entry.name, path: relPath, type: 'file', size: stat.size, lines, ext });
    }
  }

  return { nodes, files, fileCount, pyCount, totalLines, totalBytes, testFiles };
}

function getInlineDevImageDataUri() {
  const srcImg = path.join(ROOT, 'public', 'assets', 'aistudio', '1797266607180_2_0d57e964.jpg');
  if (!fs.existsSync(srcImg)) return '';
  const tmpOut = '/tmp/dev_profile_inline.jpg';
  try {
    execSync(`convert "${srcImg}" -resize "600x600>" -quality 82 "${tmpOut}"`, { stdio: 'ignore' });
    const buf = fs.readFileSync(tmpOut);
    fs.unlinkSync(tmpOut);
    return `data:image/jpeg;base64,${buf.toString('base64')}`;
  } catch {
    return `data:image/jpeg;base64,${fs.readFileSync(srcImg).toString('base64')}`;
  }
}

function escapeScriptContent(str) {
  return str.replace(/<\/script/gi, '<\\/script');
}

function main() {
  if (!fs.existsSync(DIST)) {
    throw new Error('dist/ not found. Run "npm run build" first.');
  }

  let html = fs.readFileSync(path.join(DIST, 'index.html'), 'utf-8');
  const snapshot = scanProject(PROJECT_ROOT);
  const devImgDataUri = getInlineDevImageDataUri();

  const payload = {
    rootName: 'raj_movie_bot',
    stats: {
      fileCount: snapshot.fileCount,
      pyCount: snapshot.pyCount,
      totalLines: snapshot.totalLines,
      totalBytes: snapshot.totalBytes,
      testFiles: snapshot.testFiles,
    },
    tree: snapshot.nodes,
    files: snapshot.files,
    devImgDataUri,
  };

  const inlineBootstrap = `
<script>
(function(){
  window.__STANDALONE_HTML__ = true;
  var SNAP = ${escapeScriptContent(JSON.stringify(payload))};
  window.__STANDALONE_DEV_IMG__ = SNAP.devImgDataUri || '';

  function rewriteImg(el) {
    if (!el || el.tagName !== 'IMG' || !SNAP.devImgDataUri) return;
    var s = el.getAttribute('src') || '';
    if (s.indexOf('1797266607180_2_0d57e964.jpg') !== -1 || s.indexOf('assets/developer_profile.jpg') !== -1 || s.indexOf('assets%2Fdeveloper_profile.jpg') !== -1) {
      el.setAttribute('src', SNAP.devImgDataUri);
    }
  }
  function rewriteLink(el) {
    if (!el || el.tagName !== 'A' || !SNAP.devImgDataUri) return;
    var h = el.getAttribute('href') || '';
    if (h.indexOf('assets/developer_profile.jpg') !== -1 || h.indexOf('assets%2Fdeveloper_profile.jpg') !== -1) {
      el.setAttribute('href', SNAP.devImgDataUri);
    }
  }
  var obs = new MutationObserver(function(muts){
    for (var i = 0; i < muts.length; i++) {
      var m = muts[i];
      if (m.type === 'attributes' && (m.attributeName === 'src' || m.attributeName === 'href')) {
        rewriteImg(m.target);
        rewriteLink(m.target);
      }
      if (m.addedNodes) {
        for (var j = 0; j < m.addedNodes.length; j++) {
          var n = m.addedNodes[j];
          if (n && n.nodeType === 1) {
            rewriteImg(n);
            rewriteLink(n);
            if (n.querySelectorAll) {
              n.querySelectorAll('img').forEach(rewriteImg);
              n.querySelectorAll('a').forEach(rewriteLink);
            }
          }
        }
      }
    }
  });
  obs.observe(document.documentElement, { childList: true, subtree: true, attributes: true, attributeFilter: ['src', 'href'] });

  var origFetch = window.fetch ? window.fetch.bind(window) : null;
  function jsonRes(obj, status) {
    return Promise.resolve(new Response(JSON.stringify(obj), {
      status: status || 200,
      headers: { 'Content-Type': 'application/json' }
    }));
  }

  window.fetch = function(input, init) {
    var urlStr = typeof input === 'string' ? input : (input && input.url ? input.url : '');
    if (urlStr.indexOf('/api/project/tree') !== -1) {
      return jsonRes({ rootName: SNAP.rootName, stats: SNAP.stats, tree: SNAP.tree });
    }
    if (urlStr.indexOf('/api/project/file') !== -1) {
      var qIdx = urlStr.indexOf('?');
      var params = new URLSearchParams(qIdx !== -1 ? urlStr.slice(qIdx) : '');
      var p = params.get('path') || '';
      if (SNAP.files[p]) {
        return jsonRes(SNAP.files[p]);
      }
      var placeholder = '# ' + p + '\\n# ---------------------------------------------------------------------------\\n# Standalone HTML Preview Mode\\n# Full Python source is omitted from this single-file HTML preview so it stays\\n# lightweight for browser & GitHub Pages hosting.\\n#\\n# Embedded preview files available offline:\\n#   ' + Object.keys(SNAP.files).sort().join(', ') + '\\n#\\n# Download the full project ZIP from the studio workspace to inspect/edit all ' + SNAP.stats.fileCount + ' files.\\n';
      return jsonRes({
        path: p,
        name: p.split('/').pop() || p,
        size: placeholder.length,
        lines: placeholder.split('\\n').length,
        content: placeholder
      });
    }
    if (urlStr.indexOf('/api/project/search') !== -1) {
      var sIdx = urlStr.indexOf('?');
      var sParams = new URLSearchParams(sIdx !== -1 ? urlStr.slice(sIdx) : '');
      var q = (sParams.get('q') || '').trim().toLowerCase();
      var hits = [];
      if (q.length >= 2) {
        Object.keys(SNAP.files).forEach(function(fp) {
          var f = SNAP.files[fp];
          var lines = (f.content || '').split(/\\r?\\n/);
          for (var i = 0; i < lines.length; i++) {
            if (lines[i].toLowerCase().indexOf(q) !== -1) {
              hits.push({ path: fp, line: i + 1, snippet: lines[i].trim().slice(0, 140) });
              if (hits.length >= 60) return;
            }
          }
        });
      }
      return jsonRes({ query: q, hits: hits });
    }
    return origFetch ? origFetch(input, init) : Promise.reject(new Error('Offline standalone preview'));
  };
})();
</script>`;

  // Inline local CSS <link rel="stylesheet" href="/assets/...">
  html = html.replace(/<link[^>]+rel="stylesheet"[^>]+href="(\/assets\/[^"]+)"[^>]*>/g, (_m, href) => {
    const cssPath = path.join(DIST, href.replace(/^\//, ''));
    if (!fs.existsSync(cssPath)) return _m;
    const css = fs.readFileSync(cssPath, 'utf-8');
    return `<style>\n${css}\n</style>`;
  });

  // Remove modulepreload links since JS will be inlined
  html = html.replace(/<link[^>]+rel="modulepreload"[^>]*>/g, '');

  // Inline local JS <script type="module" ... src="/assets/..."></script>
  html = html.replace(/<script[^>]+src="(\/assets\/[^"]+)"[^>]*><\/script>/g, (_m, src) => {
    const jsPath = path.join(DIST, src.replace(/^\//, ''));
    if (!fs.existsSync(jsPath)) return _m;
    let js = fs.readFileSync(jsPath, 'utf-8');
    // Replace hardcoded dev avatar path in bundle directly if present
    if (devImgDataUri) {
      js = js.replaceAll('/assets/aistudio/1797266607180_2_0d57e964.jpg', devImgDataUri);
    }
    return `<script type="module">\n${escapeScriptContent(js)}\n</script>`;
  });

  // Inject bootstrap right before </head> using a function replacer (avoids $&/$' expansion)
  html = html.replace('</head>', () => `${inlineBootstrap}\n</head>`);

  fs.mkdirSync(path.dirname(OUT_FILE), { recursive: true });
  fs.writeFileSync(OUT_FILE, html, 'utf-8');
  const sizeKb = (Buffer.byteLength(html, 'utf-8') / 1024).toFixed(1);
  console.log(`Generated standalone HTML: ${OUT_FILE} (${sizeKb} KB, ${Object.keys(snapshot.files).length} embedded preview files, ${snapshot.fileCount} indexed tree entries)`);
}

main();
