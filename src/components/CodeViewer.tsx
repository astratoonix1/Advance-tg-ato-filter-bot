import { useMemo, useState } from 'react';
import { Check, Copy, Download, FileCode2 } from 'lucide-react';

interface CodeViewerProps {
  filePath: string;
  content: string;
  sizeBytes?: number;
  linesCount?: number;
  loading?: boolean;
}

const PY_KEYWORDS = new Set([
  'async', 'await', 'def', 'class', 'return', 'from', 'import', 'as', 'if', 'elif', 'else',
  'for', 'while', 'in', 'not', 'and', 'or', 'try', 'except', 'finally', 'raise', 'with',
  'pass', 'continue', 'break', 'True', 'False', 'None', 'lambda', 'yield', 'assert', 'global',
]);

function highlightLine(line: string, isPython: boolean): React.ReactNode {
  if (!isPython) {
    if (/^\s*#/.test(line)) {
      return <span className="text-slate-400 dark:text-slate-500">{line}</span>;
    }
    return line;
  }

  const trimmed = line.trimStart();
  if (trimmed.startsWith('#')) {
    return <span className="text-slate-400 dark:text-slate-500">{line}</span>;
  }

  const tokens = line.split(/(\s+|[()[\]{}:,."'=+-/*]|@[\w.]+)/g);
  return tokens.map((tok, i) => {
    if (!tok) return null;
    if (PY_KEYWORDS.has(tok)) {
      return (
        <span key={i} className="text-sky-700 dark:text-sky-400 font-medium">
          {tok}
        </span>
      );
    }
    if (tok.startsWith('@') && tok.length > 1) {
      return (
        <span key={i} className="text-amber-700 dark:text-amber-400">
          {tok}
        </span>
      );
    }
    if (/^\d+$/.test(tok)) {
      return (
        <span key={i} className="text-emerald-700 dark:text-emerald-400">
          {tok}
        </span>
      );
    }
    return tok;
  });
}

export function CodeViewer({ filePath, content, sizeBytes = 0, linesCount = 0, loading = false }: CodeViewerProps) {
  const [copied, setCopied] = useState(false);

  const lines = useMemo(() => content.split(/\r?\n/), [content]);
  const isPython = filePath.endsWith('.py');

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(content);
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    } catch {
      // Clipboard unavailable in restricted contexts
    }
  };

  const handleDownload = () => {
    const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filePath.split('/').pop() || 'source.txt';
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="flex flex-col h-full min-h-0 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg overflow-hidden">
      <div className="flex items-center justify-between gap-4 px-4 py-2.5 border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/80">
        <div className="flex items-center gap-2.5 min-w-0">
          <FileCode2 className="w-4 h-4 text-sky-600 dark:text-sky-400 shrink-0" />
          <span className="font-mono text-xs sm:text-sm font-medium text-slate-900 dark:text-slate-100 truncate">
            raj_movie_bot/{filePath}
          </span>
          <span className="hidden sm:inline text-xs text-slate-500 dark:text-slate-400 tabular-nums whitespace-nowrap shrink-0">
            {linesCount} lines · {(sizeBytes / 1024).toFixed(1)} KB
          </span>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={handleCopy}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 dark:text-slate-200 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-md hover:bg-slate-100 dark:hover:bg-slate-700 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            {copied ? <Check className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
            {copied ? 'Copied' : 'Copy'}
          </button>
          <button
            type="button"
            onClick={handleDownload}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 dark:text-slate-200 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-md hover:bg-slate-100 dark:hover:bg-slate-700 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            <Download className="w-3.5 h-3.5" />
            Save
          </button>
        </div>
      </div>

      <div className="flex-1 overflow-auto min-h-0">
        {loading ? (
          <div className="p-6 space-y-2.5">
            {Array.from({ length: 12 }).map((_, i) => (
              <div key={i} className="h-4 rounded bg-slate-100 dark:bg-slate-800/70" style={{ width: `${55 + ((i * 17) % 40)}%` }} />
            ))}
          </div>
        ) : (
          <pre className="py-3 text-[12.5px] leading-5 font-mono text-slate-800 dark:text-slate-200 tabular-nums">
            <code>
              {lines.map((line, index) => (
                <div
                  key={index}
                  className="flex px-3 hover:bg-slate-50 dark:hover:bg-slate-800/40"
                >
                  <span className="w-10 pr-4 text-right select-none text-slate-400 dark:text-slate-600 shrink-0">
                    {index + 1}
                  </span>
                  <span className="whitespace-pre">{highlightLine(line, isPython)}</span>
                </div>
              ))}
            </code>
          </pre>
        )}
      </div>
    </div>
  );
}
