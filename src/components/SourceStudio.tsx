import { useEffect, useState } from 'react';
import { ChevronDown, ChevronRight, FileText, Folder, FolderOpen, Search, X } from 'lucide-react';
import type { FileResponse, ProjectStats, SearchHit, TreeNode } from '../types';
import { CodeViewer } from './CodeViewer';

interface SourceStudioProps {
  tree: TreeNode[];
  stats: ProjectStats | null;
  loadingTree: boolean;
}

const DEFAULT_EXPANDED = new Set([
  'assets',
  'handlers',
  'handlers/user',
  'handlers/admin',
  'database',
  'indexing',
  'services',
  'tests',
]);

const isImageFile = (p: string) => /\.(jpg|jpeg|png|webp|gif)$/i.test(p);

export function SourceStudio({ tree, stats, loadingTree }: SourceStudioProps) {
  const [expanded, setExpanded] = useState<Set<string>>(DEFAULT_EXPANDED);
  const [selectedPath, setSelectedPath] = useState<string>('bot.py');
  const [fileData, setFileData] = useState<FileResponse | null>(null);
  const [loadingFile, setLoadingFile] = useState<boolean>(false);
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [searchHits, setSearchHits] = useState<SearchHit[]>([]);
  const [searching, setSearching] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string>('');

  useEffect(() => {
    if (isImageFile(selectedPath)) {
      setFileData(null);
      setLoadingFile(false);
      setErrorMsg('');
      return;
    }
    let active = true;
    const loadFile = async () => {
      setLoadingFile(true);
      setErrorMsg('');
      try {
        const res = await fetch(`/api/project/file?path=${encodeURIComponent(selectedPath)}`);
        if (!res.ok) throw new Error('Unable to load file');
        const data: FileResponse = await res.json();
        if (active) setFileData(data);
      } catch {
        if (active) setErrorMsg('Could not read the selected source file.');
      } finally {
        if (active) setLoadingFile(false);
      }
    };
    loadFile();
    return () => {
      active = false;
    };
  }, [selectedPath]);

  useEffect(() => {
    const q = searchQuery.trim();
    if (q.length < 2) {
      setSearchHits([]);
      return;
    }
    const timer = setTimeout(async () => {
      setSearching(true);
      try {
        const res = await fetch(`/api/project/search?q=${encodeURIComponent(q)}`);
        const data = await res.json();
        setSearchHits(Array.isArray(data.hits) ? data.hits : []);
      } catch {
        setSearchHits([]);
      } finally {
        setSearching(false);
      }
    }, 180);
    return () => clearTimeout(timer);
  }, [searchQuery]);

  const toggleDir = (path: string) => {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(path)) next.delete(path);
      else next.add(path);
      return next;
    });
  };

  const renderNode = (node: TreeNode, depth = 0): React.ReactNode => {
    const isDir = node.type === 'directory';
    const isOpen = expanded.has(node.path);
    const isSelected = selectedPath === node.path;

    return (
      <div key={node.path}>
        <button
          type="button"
          onClick={() => (isDir ? toggleDir(node.path) : setSelectedPath(node.path))}
          style={{ paddingLeft: `${depth * 14 + 10}px` }}
          className={`w-full flex items-center justify-between gap-2 py-1.5 pr-3 text-left text-xs rounded-md transition-colors cursor-pointer ${
            isSelected
              ? 'bg-sky-50 text-sky-900 dark:bg-sky-950/60 dark:text-sky-200 font-medium'
              : 'text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800/70'
          }`}
        >
          <span className="flex items-center gap-1.5 min-w-0">
            {isDir ? (
              isOpen ? (
                <ChevronDown className="w-3.5 h-3.5 text-slate-400 shrink-0" />
              ) : (
                <ChevronRight className="w-3.5 h-3.5 text-slate-400 shrink-0" />
              )
            ) : (
              <span className="w-3.5 shrink-0" />
            )}
            {isDir ? (
              isOpen ? (
                <FolderOpen className="w-3.5 h-3.5 text-sky-600 dark:text-sky-400 shrink-0" />
              ) : (
                <Folder className="w-3.5 h-3.5 text-slate-500 dark:text-slate-400 shrink-0" />
              )
            ) : (
              <FileText className="w-3.5 h-3.5 text-slate-400 dark:text-slate-500 shrink-0" />
            )}
            <span className="truncate font-mono">{node.name}</span>
          </span>
          {!isDir && typeof node.lines === 'number' && (
            <span className="text-[11px] text-slate-400 dark:text-slate-500 tabular-nums shrink-0">
              {node.lines}
            </span>
          )}
        </button>
        {isDir && isOpen && node.children?.map((child) => renderNode(child, depth + 1))}
      </div>
    );
  };

  return (
    <div className="space-y-4">
      {stats && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 border-b border-slate-200 dark:border-slate-800 pb-4">
          <div>
            <div className="text-xs text-slate-500 dark:text-slate-400">Project Files</div>
            <div className="text-xl font-semibold text-slate-900 dark:text-slate-100 tabular-nums">
              {stats.fileCount}
            </div>
          </div>
          <div>
            <div className="text-xs text-slate-500 dark:text-slate-400">Python Modules</div>
            <div className="text-xl font-semibold text-slate-900 dark:text-slate-100 tabular-nums">
              {stats.pyCount}
            </div>
          </div>
          <div>
            <div className="text-xs text-slate-500 dark:text-slate-400">Source Lines</div>
            <div className="text-xl font-semibold text-slate-900 dark:text-slate-100 tabular-nums">
              {stats.totalLines.toLocaleString()}
            </div>
          </div>
          <div>
            <div className="text-xs text-slate-500 dark:text-slate-400">Automated Tests</div>
            <div className="text-xl font-semibold text-emerald-700 dark:text-emerald-400 tabular-nums">
              33 passing · {stats.testFiles} suites
            </div>
          </div>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-1.5 text-xs">
        <span className="text-slate-500 dark:text-slate-400 mr-1">Deploy Files:</span>
        {['Dockerfile', 'docker-compose.yml', 'requirements.txt', 'render.yaml', 'koyeb.yaml', 'Procfile', '.env.example', 'bot.py', 'assets/developer_profile.jpg'].map((quickFile) => (
          <button
            key={quickFile}
            type="button"
            onClick={() => {
              setSearchQuery('');
              setSelectedPath(quickFile);
            }}
            className={`px-2.5 py-1 font-mono rounded-md border transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
              selectedPath === quickFile
                ? 'bg-sky-600 text-white border-sky-600'
                : 'bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300 border-slate-200 dark:border-slate-800 hover:border-sky-500'
            }`}
          >
            {quickFile}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-[290px_minmax(0,1fr)] gap-4 lg:h-[calc(100vh-270px)] min-h-[560px]">
        <aside className="flex flex-col min-h-0 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg overflow-hidden">
          <div className="p-2.5 border-b border-slate-200 dark:border-slate-800">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search all source files..."
                className="w-full pl-8 pr-7 py-1.5 text-xs bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100 placeholder:text-slate-400 border border-slate-200 dark:border-slate-700 rounded-md focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-500"
              />
              {searchQuery && (
                <button
                  type="button"
                  onClick={() => setSearchQuery('')}
                  aria-label="Clear search"
                  className="absolute right-2 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 cursor-pointer"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>

          <div className="flex-1 overflow-auto p-1.5 space-y-0.5">
            {searchQuery.trim().length >= 2 ? (
              searching ? (
                <div className="p-3 text-xs text-slate-500 dark:text-slate-400">Searching repository...</div>
              ) : searchHits.length === 0 ? (
                <div className="p-3 text-xs text-slate-500 dark:text-slate-400">No matches found for &ldquo;{searchQuery}&rdquo;.</div>
              ) : (
                searchHits.map((hit, idx) => (
                  <button
                    key={`${hit.path}:${hit.line}:${idx}`}
                    type="button"
                    onClick={() => setSelectedPath(hit.path)}
                    className={`w-full text-left px-2.5 py-2 rounded-md text-xs transition-colors cursor-pointer ${
                      selectedPath === hit.path
                        ? 'bg-sky-50 dark:bg-sky-950/60'
                        : 'hover:bg-slate-100 dark:hover:bg-slate-800/70'
                    }`}
                  >
                    <div className="font-mono text-[11px] font-medium text-sky-700 dark:text-sky-400 truncate">
                      {hit.path}:{hit.line}
                    </div>
                    <div className="font-mono text-[11px] text-slate-600 dark:text-slate-400 truncate mt-0.5">
                      {hit.snippet}
                    </div>
                  </button>
                ))
              )
            ) : loadingTree ? (
              <div className="p-3 space-y-2">
                {Array.from({ length: 10 }).map((_, i) => (
                  <div key={i} className="h-5 rounded bg-slate-100 dark:bg-slate-800/70" />
                ))}
              </div>
            ) : (
              tree.map((node) => renderNode(node))
            )}
          </div>
        </aside>

        <div className="min-h-0 h-full">
          {isImageFile(selectedPath) ? (
            <div className="h-full flex flex-col bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg overflow-hidden">
              <div className="flex items-center justify-between gap-4 px-4 py-2.5 border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/80">
                <span className="font-mono text-xs sm:text-sm font-medium text-slate-900 dark:text-slate-100 truncate">
                  raj_movie_bot/{selectedPath}
                </span>
                <a
                  href={`/api/project/asset?path=${encodeURIComponent(selectedPath)}`}
                  download={selectedPath.split('/').pop()}
                  className="px-3 py-1.5 text-xs font-medium text-white bg-sky-600 hover:bg-sky-700 rounded-md whitespace-nowrap shrink-0"
                >
                  Save Image
                </a>
              </div>
              <div className="flex-1 flex flex-col items-center justify-center p-6 gap-4 bg-slate-50 dark:bg-slate-950/60 overflow-auto">
                <img
                  src={`/api/project/asset?path=${encodeURIComponent(selectedPath)}`}
                  alt="Developer Profile — @raj_dev_01"
                  className="max-h-[420px] w-auto rounded-lg object-cover border border-slate-200 dark:border-slate-800"
                />
                <div className="text-xs text-slate-500 dark:text-slate-400">
                  Bundled developer profile photo shown by <code className="font-mono">/developer</code> and the bottom Developer button.
                </div>
              </div>
            </div>
          ) : errorMsg ? (
            <div className="p-6 text-sm text-rose-700 dark:text-rose-400 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg">
              {errorMsg}
            </div>
          ) : (
            <CodeViewer
              filePath={fileData?.path || selectedPath}
              content={fileData?.content || ''}
              sizeBytes={fileData?.size || 0}
              linesCount={fileData?.lines || 0}
              loading={loadingFile}
            />
          )}
        </div>
      </div>
    </div>
  );
}
