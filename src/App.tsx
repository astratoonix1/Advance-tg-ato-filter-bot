/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import { useEffect, useState } from 'react';
import { Download, Moon, Sun } from 'lucide-react';
import { ArchitectureView } from './components/ArchitectureView';
import { BotSimulator } from './components/BotSimulator';
import { DeployGuideView } from './components/DeployGuideView';
import { SourceStudio } from './components/SourceStudio';
import type { AppView, ProjectStats, ProjectTreeResponse, TreeNode } from './types';

const NAV_ITEMS: { id: AppView; label: string }[] = [
  { id: 'studio', label: 'Source Studio' },
  { id: 'simulator', label: 'Bot Simulator' },
  { id: 'architecture', label: 'Architecture' },
  { id: 'deploy', label: 'Deploy Guide' },
];

export default function App() {
  const [view, setView] = useState<AppView>('studio');
  const [dark, setDark] = useState<boolean>(true);
  const [tree, setTree] = useState<TreeNode[]>([]);
  const [stats, setStats] = useState<ProjectStats | null>(null);
  const [loadingTree, setLoadingTree] = useState<boolean>(true);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark);
  }, [dark]);

  useEffect(() => {
    let active = true;
    fetch('/api/project/tree')
      .then((res) => res.json())
      .then((data: ProjectTreeResponse) => {
        if (!active) return;
        setTree(Array.isArray(data.tree) ? data.tree : []);
        setStats(data.stats || null);
      })
      .catch(() => {
        if (active) setTree([]);
      })
      .finally(() => {
        if (active) setLoadingTree(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const isStandalone =
    typeof window !== 'undefined' &&
    Boolean((window as unknown as { __STANDALONE_HTML__?: boolean }).__STANDALONE_HTML__);

  const handleDownloadZip = () => {
    const a = document.createElement('a');
    a.href = '/api/project/download';
    a.download = 'raj_movie_bot.zip';
    a.click();
  };

  const handleDownloadHtml = () => {
    const a = document.createElement('a');
    a.href = '/raj_movie_bot_preview.html';
    a.download = 'raj_movie_bot_preview.html';
    a.click();
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100 transition-colors">
      <header className="sticky top-0 z-20 bg-white/95 dark:bg-slate-950/95 backdrop-blur border-b border-slate-200 dark:border-slate-800">
        <div className="max-w-[1440px] mx-auto px-4 sm:px-6 h-14 flex items-center justify-between gap-8">
          <button
            type="button"
            onClick={() => setView('studio')}
            className="text-base font-bold tracking-tight text-slate-900 dark:text-slate-100 whitespace-nowrap shrink-0 cursor-pointer"
          >
            Raj Movie Bot
          </button>

          <nav className="hidden md:flex items-center gap-6 text-sm font-medium">
            {NAV_ITEMS.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setView(item.id)}
                className={`py-1 border-b-2 transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                  view === item.id
                    ? 'border-sky-600 dark:border-sky-400 text-slate-900 dark:text-slate-100'
                    : 'border-transparent text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-200'
                }`}
              >
                {item.label}
              </button>
            ))}
          </nav>

          {isStandalone ? (
            <span className="text-xs font-medium text-slate-500 dark:text-slate-400 whitespace-nowrap shrink-0">
              Standalone HTML
            </span>
          ) : (
            <div className="flex items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={handleDownloadHtml}
                className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium text-slate-700 dark:text-slate-200 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-md transition-colors whitespace-nowrap shrink-0 cursor-pointer"
              >
                <Download className="w-3.5 h-3.5" />
                Download HTML
              </button>
              <button
                type="button"
                onClick={handleDownloadZip}
                className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-medium text-white bg-sky-600 hover:bg-sky-700 rounded-md transition-colors whitespace-nowrap shrink-0 cursor-pointer"
              >
                <Download className="w-3.5 h-3.5" />
                Download ZIP
              </button>
            </div>
          )}
        </div>
      </header>

      <main className="max-w-[1440px] mx-auto px-4 sm:px-6 py-5 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl sm:text-2xl font-semibold tracking-tight text-slate-900 dark:text-slate-100 [text-wrap:balance]">
              {view === 'studio' && 'Source Studio'}
              {view === 'simulator' && 'Interactive Telegram Bot Simulator'}
              {view === 'architecture' && 'System Architecture & Parser Workbench'}
              {view === 'deploy' && 'Setup & Cloud Deployment Guide'}
            </h1>
            <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-0.5">
              Ultimate Pro Max Edition · Creator: @raj_dev_01 · Python 3.12 · Aiogram 3.25+ · MongoDB · Redis · TMDB
            </p>
          </div>

          <div className="flex items-center gap-2">
            <div className="flex md:hidden items-center gap-1 p-1 bg-slate-200/70 dark:bg-slate-900 rounded-md overflow-x-auto">
              {NAV_ITEMS.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setView(item.id)}
                  className={`px-2.5 py-1 text-xs font-medium rounded whitespace-nowrap shrink-0 cursor-pointer ${
                    view === item.id
                      ? 'bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100'
                      : 'text-slate-600 dark:text-slate-400'
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </div>
            <button
              type="button"
              onClick={() => setDark((d) => !d)}
              aria-label="Toggle color theme"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 dark:text-slate-200 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-md hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              {dark ? <Sun className="w-3.5 h-3.5" /> : <Moon className="w-3.5 h-3.5" />}
              {dark ? 'Light' : 'Dark'}
            </button>
          </div>
        </div>

        {view === 'studio' && <SourceStudio tree={tree} stats={stats} loadingTree={loadingTree} />}
        {view === 'simulator' && <BotSimulator />}
        {view === 'architecture' && <ArchitectureView />}
        {view === 'deploy' && <DeployGuideView />}
      </main>
    </div>
  );
}
