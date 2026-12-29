import { useMemo, useState } from 'react';
import { Check } from 'lucide-react';
import { COMMAND_LIST, FEATURE_CHECKLIST, MIDDLEWARE_PIPELINE, MONGO_COLLECTIONS } from '../data/architectureData';

function parseFilenameLive(raw: string) {
  const clean = raw.replace(/_/g, ' ').replace(/\.(mkv|mp4|avi|mov|webm|m4v|ts)$/i, '');
  const yearMatch = clean.match(/\b((?:19|20)\d{2})\b/);
  const qualityMatch = clean.match(/\b(2160p|4k|uhd|1080p|fhd|720p|480p)\b/i);
  const langMatches = Array.from(
    new Set(
      (clean.match(/\b(hindi|english|bengali|bangla|assamese|asomiya|tamil|telugu|malayalam|kannada|punjabi|marathi|korean|japanese)\b/gi) || []).map((l) => l.toLowerCase())
    )
  );
  const codecMatch = clean.match(/\b(x264|x265|hevc|h\.?264|h\.?265|av1|10bit|hdr|aac|dd5\.?1|atmos)\b/i);
  const sourceMatch = clean.match(/\b(web[\s.-]?dl|webrip|bluray|blu[\s.-]?ray|hdrip|dvdrip|remux)\b/i);
  const imdbMatch = clean.match(/\b(tt\d{7,9})\b/i);
  const seMatch = clean.match(/\bS(\d{1,2})[\s._-]*E(\d{1,3})\b/i);

  const withoutBrackets = clean.replace(/\[[^\]]*\]/g, ' ').replace(/@\w+/g, ' ').replace(/\./g, ' ');
  const cutoffTokens = [yearMatch?.[0], qualityMatch?.[0], seMatch?.[0], sourceMatch?.[0], codecMatch?.[0], ...langMatches].filter(Boolean) as string[];
  let cutIndex = withoutBrackets.length;
  for (const tok of cutoffTokens) {
    const idx = withoutBrackets.toLowerCase().indexOf(tok.toLowerCase());
    if (idx > 1 && idx < cutIndex) cutIndex = idx;
  }
  const title = withoutBrackets.slice(0, cutIndex).replace(/[()[\]{}|:/\\-]+/g, ' ').trim().replace(/\s+/g, ' ') || 'Untitled';
  const qualityRaw = qualityMatch?.[1]?.toLowerCase() || '';
  const quality = qualityRaw === '4k' || qualityRaw === 'uhd' ? '2160p' : qualityRaw === 'fhd' ? '1080p' : qualityRaw || 'Unknown';

  return {
    title,
    year: yearMatch?.[1] || 'N/A',
    quality,
    languages: langMatches.length ? langMatches.join(', ') : 'Not detected',
    codec: codecMatch?.[0]?.toUpperCase() || '—',
    source: sourceMatch?.[0]?.toUpperCase() || '—',
    imdb: imdbMatch?.[1]?.toLowerCase() || '—',
    episode: seMatch ? `S${seMatch[1].padStart(2, '0')}E${seMatch[2].padStart(2, '0')}` : '—',
  };
}

export function ArchitectureView() {
  const [sampleName, setSampleName] = useState('[@RajVault] Inception.2010.1080p.BluRay.Hindi.English.x265.tt1375666.mkv');
  const [cmdScope, setCmdScope] = useState<'All' | 'User' | 'Admin' | 'Owner'>('All');

  const parsed = useMemo(() => parseFilenameLive(sampleName), [sampleName]);
  const filteredCommands = COMMAND_LIST.filter((c) => cmdScope === 'All' || c.scope === cmdScope);

  return (
    <div className="space-y-8">
      <section className="space-y-3">
        <div>
          <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">Live Filename Parser Tester</h2>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
            Mirrors <code className="font-mono">indexing/parser.py</code> extraction logic for authorized release filenames.
          </p>
        </div>
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 space-y-4">
          <input
            type="text"
            value={sampleName}
            onChange={(e) => setSampleName(e.target.value)}
            placeholder="Paste any movie or series filename..."
            className="w-full px-3.5 py-2 text-xs sm:text-sm font-mono bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100 border border-slate-200 dark:border-slate-700 rounded-md focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-500"
          />
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs">
            <div><span className="text-slate-500 dark:text-slate-400 block">Title</span><span className="font-semibold text-slate-900 dark:text-slate-100">{parsed.title}</span></div>
            <div><span className="text-slate-500 dark:text-slate-400 block">Year</span><span className="font-mono text-slate-900 dark:text-slate-100 tabular-nums">{parsed.year}</span></div>
            <div><span className="text-slate-500 dark:text-slate-400 block">Quality</span><span className="font-mono text-sky-700 dark:text-sky-400">{parsed.quality}</span></div>
            <div><span className="text-slate-500 dark:text-slate-400 block">Languages</span><span className="text-slate-900 dark:text-slate-100 capitalize">{parsed.languages}</span></div>
            <div><span className="text-slate-500 dark:text-slate-400 block">Codec</span><span className="font-mono text-slate-900 dark:text-slate-100">{parsed.codec}</span></div>
            <div><span className="text-slate-500 dark:text-slate-400 block">Source</span><span className="font-mono text-slate-900 dark:text-slate-100">{parsed.source}</span></div>
            <div><span className="text-slate-500 dark:text-slate-400 block">IMDb ID</span><span className="font-mono text-slate-900 dark:text-slate-100">{parsed.imdb}</span></div>
            <div><span className="text-slate-500 dark:text-slate-400 block">Episode</span><span className="font-mono text-slate-900 dark:text-slate-100">{parsed.episode}</span></div>
          </div>
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">Middleware Pipeline</h2>
        <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg divide-y divide-slate-200 dark:divide-slate-800">
          {MIDDLEWARE_PIPELINE.map((mw) => (
            <div key={mw.step} className="grid grid-cols-1 md:grid-cols-[240px_1fr] gap-2 px-4 py-3 text-xs">
              <div className="font-mono font-medium text-slate-900 dark:text-slate-100 tabular-nums">
                {mw.step}. {mw.name}
              </div>
              <div className="text-slate-600 dark:text-slate-400">{mw.role}</div>
            </div>
          ))}
        </div>
      </section>

      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">13 MongoDB Collections</h2>
          <span className="text-xs text-slate-500 dark:text-slate-400 tabular-nums">Motor Async · Versioned Migrations · SHA-256 Backups</span>
        </div>
        <div className="overflow-x-auto bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950/60 text-slate-600 dark:text-slate-400">
                <th className="py-2.5 px-4 font-medium">Collection</th>
                <th className="py-2.5 px-4 font-medium">Purpose</th>
                <th className="py-2.5 px-4 font-medium">Indexes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {MONGO_COLLECTIONS.map((col) => (
                <tr key={col.name} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                  <td className="py-2.5 px-4 font-mono font-medium text-sky-700 dark:text-sky-400 whitespace-nowrap">{col.name}</td>
                  <td className="py-2.5 px-4 text-slate-700 dark:text-slate-300">{col.purpose}</td>
                  <td className="py-2.5 px-4 font-mono text-[11px] text-slate-500 dark:text-slate-400">{col.indexes.join(' · ')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">Command Reference</h2>
          <div className="flex items-center gap-1 p-1 bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md">
            {(['All', 'User', 'Admin', 'Owner'] as const).map((scope) => (
              <button
                key={scope}
                type="button"
                onClick={() => setCmdScope(scope)}
                className={`px-3 py-1 text-xs font-medium rounded transition-colors cursor-pointer ${
                  cmdScope === scope
                    ? 'bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100 shadow-xs'
                    : 'text-slate-600 dark:text-slate-400'
                }`}
              >
                {scope}
              </button>
            ))}
          </div>
        </div>
        <div className="overflow-x-auto bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950/60 text-slate-600 dark:text-slate-400">
                <th className="py-2.5 px-4 font-medium">Command</th>
                <th className="py-2.5 px-4 font-medium">Scope</th>
                <th className="py-2.5 px-4 font-medium">Behavior</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {filteredCommands.map((c) => (
                <tr key={c.cmd} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                  <td className="py-2 px-4 font-mono text-slate-900 dark:text-slate-100 whitespace-nowrap">{c.cmd}</td>
                  <td className="py-2 px-4 text-slate-500 dark:text-slate-400 whitespace-nowrap">{c.scope}</td>
                  <td className="py-2 px-4 text-slate-700 dark:text-slate-300">{c.description}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">Completed Feature Checklist</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 text-xs text-slate-700 dark:text-slate-300">
          {FEATURE_CHECKLIST.map((item) => (
            <div key={item} className="flex items-start gap-2">
              <Check className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400 mt-0.5 shrink-0" />
              <span>{item}</span>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
