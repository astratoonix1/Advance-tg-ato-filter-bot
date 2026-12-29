import { useMemo, useState } from 'react';
import { Check, Home, Search, ShieldCheck, Send } from 'lucide-react';
import { SIM_SAMPLE_CATALOG, SIM_TRANSLATIONS, type SimMovieItem } from '../data/architectureData';
import type { SimLang, SimRole } from '../types';

type Screen =
  | 'home'
  | 'search'
  | 'movie'
  | 'account'
  | 'premium'
  | 'history'
  | 'language'
  | 'admin'
  | 'help'
  | 'about'
  | 'developer';

type AdminTab = 'stats' | 'settings' | 'payments' | 'users' | 'channels';

interface PaymentRequest {
  id: string;
  userId: string;
  planName: string;
  amount: number;
  ref: string;
  status: 'pending' | 'approved' | 'rejected';
}

function levenshtein(a: string, b: string): number {
  const m = a.length;
  const n = b.length;
  if (m === 0) return n;
  if (n === 0) return m;
  const dp: number[] = Array.from({ length: n + 1 }, (_, j) => j);
  for (let i = 1; i <= m; i += 1) {
    let prev = dp[0];
    dp[0] = i;
    for (let j = 1; j <= n; j += 1) {
      const temp = dp[j];
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      dp[j] = Math.min(dp[j] + 1, dp[j - 1] + 1, prev + cost);
      prev = temp;
    }
  }
  return dp[n];
}

function fuzzyScore(query: string, candidate: string): number {
  const q = query.toLowerCase().trim();
  const c = candidate.toLowerCase().trim();
  if (!q || !c) return 0;
  if (q === c) return 1;
  if (c.includes(q)) return 0.92;
  const fullDist = levenshtein(q, c);
  const fullScore = 1 - fullDist / Math.max(q.length, c.length);
  const wordScores = c.split(/\s+/).map((w) => {
    const d = levenshtein(q, w);
    return 1 - d / Math.max(q.length, w.length);
  });
  return Math.max(fullScore, ...wordScores);
}

export function BotSimulator() {
  const [lang, setLang] = useState<SimLang>('en');
  const [role, setRole] = useState<SimRole>('free');
  const [forceSubActive, setForceSubActive] = useState<boolean>(false);
  const [joinedChannel, setJoinedChannel] = useState<boolean>(false);
  const [maintenance, setMaintenance] = useState<boolean>(false);
  const [fuzzyEnabled, setFuzzyEnabled] = useState<boolean>(true);
  const [screen, setScreen] = useState<Screen>('home');
  const [adminTab, setAdminTab] = useState<AdminTab>('stats');
  const [query, setQuery] = useState<string>('');
  const [qualityFilter, setQualityFilter] = useState<'all' | '480p' | '720p' | '1080p' | '2160p'>('all');
  const [page, setPage] = useState<number>(1);
  const [searchCount, setSearchCount] = useState<number>(4);
  const [selectedMovie, setSelectedMovie] = useState<SimMovieItem | null>(null);
  const [history, setHistory] = useState<string[]>(['Inception 1080p', 'Kantara', 'Village Rockstars']);
  const [payRef, setPayRef] = useState<string>('');
  const [payPlan, setPayPlan] = useState<string>('Monthly Pro (30d · INR 149)');
  const [payments, setPayments] = useState<PaymentRequest[]>([
    { id: 'PAY-A94K2M11', userId: '519082341', planName: 'Monthly Pro', amount: 149, ref: 'UPI409128334512', status: 'pending' },
  ]);
  const [toast, setToast] = useState<string>('');

  const t = SIM_TRANSLATIONS[lang];
  const dailyLimit = role === 'admin' ? 'Unlimited' : role === 'premium' ? '250' : '20';
  const pendingCount = payments.filter((p) => p.status === 'pending').length;

  const notify = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(''), 2400);
  };

  const goHome = () => {
    setScreen('home');
  };

  const selectLanguage = (code: SimLang) => {
    setLang(code);
    notify(`${SIM_TRANSLATIONS[code].langUpdated} ${SIM_TRANSLATIONS[code].langName}`);
  };

  const searchResults = useMemo(() => {
    const cleaned = query.trim().toLowerCase();
    const tokens = cleaned.split(/\s+/).filter(Boolean);
    const extractedQ = ['480p', '720p', '1080p', '2160p'].find((q) => tokens.includes(q));
    const effectiveQ = qualityFilter !== 'all' ? qualityFilter : extractedQ || 'all';
    const textTokens = tokens.filter((tok) => !['480p', '720p', '1080p', '2160p'].includes(tok));

    const matched = SIM_SAMPLE_CATALOG.filter((item) => {
      if (effectiveQ !== 'all' && item.quality !== effectiveQ) return false;
      if (textTokens.length === 0) return true;
      const hay = `${item.title} ${item.year} ${item.language} ${item.codec}`.toLowerCase();
      return textTokens.every((tok) => hay.includes(tok));
    });

    let suggestion: string | null = null;
    if (fuzzyEnabled && matched.length === 0 && textTokens.length > 0) {
      const target = textTokens.join(' ');
      let bestScore = 0;
      const uniqueTitles = Array.from(new Set(SIM_SAMPLE_CATALOG.map((m) => m.title)));
      uniqueTitles.forEach((title) => {
        const s = fuzzyScore(target, title);
        if (s > bestScore && s >= 0.55) {
          bestScore = s;
          suggestion = title;
        }
      });
    }
    return { matched, suggestion };
  }, [query, qualityFilter, fuzzyEnabled]);

  const perPage = 4;
  const totalPages = Math.max(1, Math.ceil(searchResults.matched.length / perPage));
  const safePage = Math.min(page, totalPages);
  const pageItems = searchResults.matched.slice((safePage - 1) * perPage, safePage * perPage);

  const runSearch = (raw: string) => {
    setQuery(raw);
    setPage(1);
    setScreen('search');
    const trimmed = raw.trim();
    if (trimmed.length >= 2) {
      setSearchCount((c) => c + 1);
      setHistory((prev) => [trimmed, ...prev.filter((h) => h !== trimmed)].slice(0, 12));
    }
  };

  const blockedByForceSub = forceSubActive && !joinedChannel && role !== 'admin';
  const blockedByMaintenance = maintenance && role !== 'admin';

  const renderBackHomeButton = (label = t.backHome) => (
    <button
      type="button"
      onClick={goHome}
      className="w-full inline-flex items-center justify-center gap-1.5 px-3.5 py-2 text-xs font-medium text-white bg-sky-600 hover:bg-sky-700 rounded-md transition-colors cursor-pointer"
    >
      <Home className="w-3.5 h-3.5" />
      {label}
    </button>
  );

  const handleRoleChange = (nextRole: SimRole) => {
    setRole(nextRole);
    if (nextRole !== 'admin' && screen === 'admin') {
      setScreen('home');
      notify('Returned to Main Menu (Admin role required for Admin Panel)');
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-[290px_minmax(0,1fr)] gap-6 items-start">
      <section className="space-y-5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4">
        <div>
          <h2 className="text-sm font-semibold text-slate-900 dark:text-slate-100">Simulator Controls</h2>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Preview the Telegram bot UX across languages, tiers, admin toggles, and gates.
          </p>
        </div>

        <div className="space-y-2">
          <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">{t.language}</label>
          <div className="grid grid-cols-2 gap-1.5">
            {(['en', 'hi', 'bn', 'as'] as SimLang[]).map((code) => (
              <button
                key={code}
                type="button"
                onClick={() => selectLanguage(code)}
                className={`px-3 py-1.5 text-xs font-medium rounded-md border transition-colors cursor-pointer ${
                  lang === code
                    ? 'bg-emerald-600 text-white border-emerald-600'
                    : 'bg-slate-50 dark:bg-slate-950 text-slate-700 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800'
                }`}
              >
                {lang === code ? `✓ ${SIM_TRANSLATIONS[code].langName}` : SIM_TRANSLATIONS[code].langName}
              </button>
            ))}
          </div>
        </div>

        <div className="space-y-2">
          <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">Active Role</label>
          <div className="grid grid-cols-3 gap-1 p-1 bg-slate-100 dark:bg-slate-950 rounded-md border border-slate-200 dark:border-slate-800">
            {(['free', 'premium', 'admin'] as SimRole[]).map((r) => (
              <button
                key={r}
                type="button"
                onClick={() => handleRoleChange(r)}
                className={`py-1.5 text-xs font-medium rounded capitalize transition-colors cursor-pointer ${
                  role === r
                    ? 'bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100 shadow-xs'
                    : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-200'
                }`}
              >
                {r}
              </button>
            ))}
          </div>
        </div>

        <div className="space-y-3 pt-2 border-t border-slate-200 dark:border-slate-800">
          <label className="flex items-center justify-between text-xs text-slate-700 dark:text-slate-300 cursor-pointer">
            <span>{t.fsubLabel}</span>
            <input
              type="checkbox"
              checked={forceSubActive}
              onChange={(e) => {
                setForceSubActive(e.target.checked);
                if (!e.target.checked) setJoinedChannel(false);
              }}
              className="accent-sky-600 w-4 h-4"
            />
          </label>
          <label className="flex items-center justify-between text-xs text-slate-700 dark:text-slate-300 cursor-pointer">
            <span>{t.maintLabel}</span>
            <input
              type="checkbox"
              checked={maintenance}
              onChange={(e) => setMaintenance(e.target.checked)}
              className="accent-sky-600 w-4 h-4"
            />
          </label>
          <label className="flex items-center justify-between text-xs text-slate-700 dark:text-slate-300 cursor-pointer">
            <span>{t.fuzzyLabel}</span>
            <input
              type="checkbox"
              checked={fuzzyEnabled}
              onChange={(e) => setFuzzyEnabled(e.target.checked)}
              className="accent-sky-600 w-4 h-4"
            />
          </label>
        </div>

        <div className="pt-2 border-t border-slate-200 dark:border-slate-800 text-xs text-slate-500 dark:text-slate-400 space-y-1">
          <div>
            Pending payments:{' '}
            <span className="font-mono text-slate-900 dark:text-slate-100 tabular-nums">{pendingCount}</span>
          </div>
          <div>
            Role quota:{' '}
            <span className="font-mono text-slate-900 dark:text-slate-100 tabular-nums">{dailyLimit}/day</span>
          </div>
          <div>
            Screen: <span className="font-mono text-slate-900 dark:text-slate-100">{screen}</span>
          </div>
        </div>
      </section>

      <section className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg overflow-hidden">
        <div className="flex items-center justify-between px-4 py-3 border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950/60">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-8 h-8 rounded-full bg-sky-600 text-white font-semibold text-xs flex items-center justify-center shrink-0">
              RM
            </div>
            <div className="min-w-0">
              <div className="text-sm font-semibold text-slate-900 dark:text-slate-100 truncate">Raj Movie Bot</div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400 truncate">
                @raj_dev_01 · {role.toUpperCase()} · {t.langName}
              </div>
            </div>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            <button
              type="button"
              onClick={goHome}
              className="px-3 py-1.5 text-xs font-medium text-white bg-sky-600 hover:bg-sky-700 rounded-md whitespace-nowrap cursor-pointer"
            >
              /start
            </button>
          </div>
        </div>

        <div className="p-4 sm:p-5 space-y-4 min-h-[490px] bg-slate-50/60 dark:bg-slate-950/40">
          {toast && (
            <div className="px-3 py-2 text-xs font-medium text-emerald-800 dark:text-emerald-300 bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200 dark:border-emerald-800 rounded-md flex items-center gap-2">
              <Check className="w-3.5 h-3.5 shrink-0" />
              {toast}
            </div>
          )}

          {blockedByMaintenance ? (
            <div className="max-w-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 space-y-2">
              <div className="text-sm font-semibold text-amber-700 dark:text-amber-400">{t.maintTitle}</div>
              <p className="text-xs text-slate-600 dark:text-slate-300">{t.maintBody}</p>
            </div>
          ) : blockedByForceSub ? (
            <div className="max-w-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 space-y-3">
              <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-slate-100">
                <ShieldCheck className="w-4 h-4 text-sky-600 dark:text-sky-400" />
                {t.fsubTitle}
              </div>
              <p className="text-xs text-slate-600 dark:text-slate-300">{t.fsubBody}</p>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => notify('Opened official update channel link')}
                  className="px-3.5 py-2 text-xs font-medium text-white bg-sky-600 rounded-md hover:bg-sky-700 cursor-pointer"
                >
                  Join @RajMovieUpdates
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setJoinedChannel(true);
                    notify('Force-subscribe verified!');
                  }}
                  className="px-3.5 py-2 text-xs font-medium text-white bg-emerald-600 rounded-md hover:bg-emerald-700 cursor-pointer"
                >
                  {t.verify}
                </button>
              </div>
            </div>
          ) : (
            <div className="max-w-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-4 space-y-3.5">
              {screen === 'home' && (
                <>
                  <div className="space-y-1.5 text-xs sm:text-[13px] text-slate-700 dark:text-slate-300 leading-relaxed">
                    <div className="text-sm font-semibold text-slate-900 dark:text-slate-100">{t.welcome}</div>
                    <p>{t.subtitle}</p>
                    <div className="pt-2 space-y-1 text-xs text-slate-600 dark:text-slate-400 font-mono">
                      <div>Bot: Raj Movie Bot v3.0.0 · Owner: Raj (@raj_dev_01)</div>
                      <div>Developer: Raj (@raj_dev_01) · Status: {maintenance ? 'Maintenance' : 'Operational'}</div>
                      <div>Database: MongoDB (Motor) · Cache: Redis</div>
                      <div>Stack: Python 3.12 · Aiogram 3.25+ · Language: {t.langName}</div>
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-1.5 pt-1">
                    {[
                      { label: t.search, color: 'primary', action: () => setScreen('search') },
                      { label: t.trending, color: 'success', action: () => { setQuery(''); setQualityFilter('all'); setPage(1); setScreen('search'); } },
                      { label: t.top, color: 'primary', action: () => { setQuery(''); setQualityFilter('all'); setPage(1); setScreen('search'); } },
                      { label: t.popular, color: 'primary', action: () => { setQuery(''); setQualityFilter('all'); setPage(1); setScreen('search'); } },
                      { label: t.latest, color: 'success', action: () => { setQuery('2023'); setQualityFilter('all'); setPage(1); setScreen('search'); } },
                      { label: t.available, color: 'primary', action: () => { setQuery(''); setQualityFilter('all'); setPage(1); setScreen('search'); } },
                      { label: t.account, color: 'primary', action: () => setScreen('account') },
                      { label: t.premium, color: 'success', action: () => setScreen('premium') },
                      { label: t.history, color: 'primary', action: () => setScreen('history') },
                      { label: t.language, color: 'primary', action: () => setScreen('language') },
                      { label: t.help, color: 'primary', action: () => setScreen('help') },
                      { label: t.about, color: 'primary', action: () => setScreen('about') },
                    ].map((btn) => (
                      <button
                        key={btn.label}
                        type="button"
                        onClick={btn.action}
                        className={`px-3 py-2 text-xs font-medium text-white rounded-md transition-colors cursor-pointer truncate ${
                          btn.color === 'success'
                            ? 'bg-emerald-600 hover:bg-emerald-700'
                            : 'bg-sky-600 hover:bg-sky-700'
                        }`}
                      >
                        {btn.label}
                      </button>
                    ))}
                  </div>
                  <div className="grid grid-cols-2 gap-1.5">
                    <button
                      type="button"
                      onClick={() => setScreen('developer')}
                      className="px-3 py-2 text-xs font-medium text-white bg-emerald-600 hover:bg-emerald-700 rounded-md transition-colors cursor-pointer truncate"
                    >
                      {t.developer}
                    </button>
                    <a
                      href="https://t.me/raj_dev_01"
                      target="_blank"
                      rel="noreferrer"
                      className="px-3 py-2 text-xs font-medium text-white bg-sky-600 hover:bg-sky-700 rounded-md transition-colors cursor-pointer truncate text-center"
                    >
                      {t.developerProfile}
                    </a>
                  </div>
                  {role === 'admin' && (
                    <button
                      type="button"
                      onClick={() => {
                        setAdminTab('stats');
                        setScreen('admin');
                      }}
                      className="w-full px-3 py-2 text-xs font-medium text-white bg-rose-600 rounded-md hover:bg-rose-700 transition-colors cursor-pointer"
                    >
                      {t.admin}
                    </button>
                  )}
                </>
              )}

              {screen === 'language' && (
                <div className="space-y-3">
                  <div className="text-sm font-semibold text-slate-900 dark:text-slate-100">{t.langPrompt}</div>
                  <div className="grid grid-cols-2 gap-1.5">
                    {(['en', 'hi', 'bn', 'as'] as SimLang[]).map((code) => {
                      const active = code === lang;
                      return (
                        <button
                          key={code}
                          type="button"
                          onClick={() => selectLanguage(code)}
                          className={`px-3 py-2.5 text-xs font-medium text-white rounded-md transition-colors cursor-pointer ${
                            active ? 'bg-emerald-600 hover:bg-emerald-700' : 'bg-sky-600 hover:bg-sky-700'
                          }`}
                        >
                          {active ? `✓ ${SIM_TRANSLATIONS[code].langName}` : SIM_TRANSLATIONS[code].langName}
                        </button>
                      );
                    })}
                  </div>
                  <div className="pt-1">{renderBackHomeButton()}</div>
                </div>
              )}

              {screen === 'search' && (
                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="font-semibold text-slate-900 dark:text-slate-100">
                      {t.resultsLabel} · {searchResults.matched.length} {t.foundLabel} · {t.pageLabel} {safePage}/{totalPages}
                    </span>
                  </div>

                  <div className="flex items-center gap-1 p-1 bg-slate-100 dark:bg-slate-950 rounded-md">
                    {(['all', '480p', '720p', '1080p', '2160p'] as const).map((q) => (
                      <button
                        key={q}
                        type="button"
                        onClick={() => { setQualityFilter(q); setPage(1); }}
                        className={`flex-1 py-1 text-[11px] font-medium rounded transition-colors cursor-pointer ${
                          qualityFilter === q
                            ? 'bg-emerald-600 text-white'
                            : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-100'
                        }`}
                      >
                        {q === 'all' ? t.allLabel : q}
                      </button>
                    ))}
                  </div>

                  {pageItems.length === 0 ? (
                    <div className="text-xs text-slate-600 dark:text-slate-400 py-3 space-y-2">
                      <div>{t.noResults} &ldquo;{query}&rdquo;.</div>
                      {searchResults.suggestion && (
                        <button
                          type="button"
                          onClick={() => runSearch(searchResults.suggestion!)}
                          className="px-3 py-1.5 text-xs font-medium text-white bg-emerald-600 hover:bg-emerald-700 rounded-md cursor-pointer"
                        >
                          {t.didYouMean} {searchResults.suggestion}
                        </button>
                      )}
                    </div>
                  ) : (
                    <div className="space-y-1.5">
                      {pageItems.map((m) => (
                        <button
                          key={m.id}
                          type="button"
                          onClick={() => { setSelectedMovie(m); setScreen('movie'); }}
                          className={`w-full flex items-center justify-between gap-2 px-3 py-2 text-left text-xs text-white rounded-md transition-colors cursor-pointer ${
                            m.quality === '1080p' || m.quality === '2160p'
                              ? 'bg-emerald-600 hover:bg-emerald-700'
                              : 'bg-sky-600 hover:bg-sky-700'
                          }`}
                        >
                          <span className="font-medium truncate">
                            {m.title} ({m.year}) · {m.language}
                          </span>
                          <span className="font-mono text-[11px] opacity-90 tabular-nums shrink-0">
                            {m.quality} · {(m.sizeMb / 1024).toFixed(1)} GB
                          </span>
                        </button>
                      ))}
                    </div>
                  )}

                  <div className="flex items-center justify-between pt-1 text-xs">
                    <button
                      type="button"
                      disabled={safePage <= 1}
                      onClick={() => setPage((p) => Math.max(1, p - 1))}
                      className="px-3 py-1.5 rounded text-white bg-sky-600 disabled:opacity-40 cursor-pointer"
                    >
                      {t.prev}
                    </button>
                    <span className="font-mono text-slate-600 dark:text-slate-300 tabular-nums">{safePage} / {totalPages}</span>
                    <button
                      type="button"
                      disabled={safePage >= totalPages}
                      onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                      className="px-3 py-1.5 rounded text-white bg-sky-600 disabled:opacity-40 cursor-pointer"
                    >
                      {t.next}
                    </button>
                  </div>

                  {renderBackHomeButton()}
                </div>
              )}

              {screen === 'movie' && selectedMovie && (
                <div className="space-y-3 text-xs">
                  <div className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                    {selectedMovie.title} ({selectedMovie.year})
                  </div>
                  <div className="text-slate-500 dark:text-slate-400 tabular-nums">
                    Rating {selectedMovie.rating.toFixed(1)}/10 · {selectedMovie.quality} · {selectedMovie.language} · {selectedMovie.codec} · {selectedMovie.genres}
                  </div>
                  <p className="text-slate-700 dark:text-slate-300 leading-relaxed">{selectedMovie.overview}</p>
                  <div className="grid grid-cols-2 gap-2">
                    <button
                      type="button"
                      onClick={() => notify(`Authorized file queued: ${selectedMovie.title} (${selectedMovie.quality})`)}
                      className="px-3.5 py-2 font-medium text-white bg-emerald-600 rounded-md hover:bg-emerald-700 cursor-pointer"
                    >
                      {t.sendFile}
                    </button>
                    <button
                      type="button"
                      onClick={() => setScreen('search')}
                      className="px-3.5 py-2 font-medium text-white bg-sky-600 rounded-md hover:bg-sky-700 cursor-pointer"
                    >
                      {t.back}
                    </button>
                  </div>
                  {renderBackHomeButton()}
                </div>
              )}

              {screen === 'account' && (
                <div className="space-y-3 text-xs text-slate-700 dark:text-slate-300">
                  <div className="text-sm font-semibold text-slate-900 dark:text-slate-100">{t.account}</div>
                  <div className="font-mono space-y-1">
                    <div>{t.tierLabel}: {role.toUpperCase()}</div>
                    <div>{t.dailySearches}: {searchCount} / {dailyLimit}</div>
                    <div>{t.language}: {t.langName}</div>
                    <div>{t.historyLimit}: {role === 'free' ? 15 : 100} {t.entries}</div>
                  </div>
                  <div className="grid grid-cols-2 gap-2 pt-1">
                    <button
                      type="button"
                      onClick={() => setScreen('language')}
                      className="px-3 py-2 text-xs font-medium text-white bg-emerald-600 hover:bg-emerald-700 rounded-md cursor-pointer"
                    >
                      {t.language}
                    </button>
                    <button
                      type="button"
                      onClick={() => setScreen('premium')}
                      className="px-3 py-2 text-xs font-medium text-white bg-sky-600 hover:bg-sky-700 rounded-md cursor-pointer"
                    >
                      {t.premium}
                    </button>
                  </div>
                  {renderBackHomeButton()}
                </div>
              )}

              {screen === 'history' && (
                <div className="space-y-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-semibold text-slate-900 dark:text-slate-100">{t.history}</span>
                    {history.length > 0 && (
                      <button
                        type="button"
                        onClick={() => { setHistory([]); notify('Search history cleared'); }}
                        className="px-2.5 py-1 text-white bg-rose-600 hover:bg-rose-700 rounded cursor-pointer"
                      >
                        {t.clear}
                      </button>
                    )}
                  </div>
                  {history.length === 0 ? (
                    <div className="text-slate-500">{t.historyEmpty}</div>
                  ) : (
                    <div className="space-y-1">
                      {history.map((item) => (
                        <button
                          key={item}
                          type="button"
                          onClick={() => runSearch(item)}
                          className="block w-full text-left font-mono px-2.5 py-1.5 rounded bg-slate-50 dark:bg-slate-800/60 hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300 cursor-pointer"
                        >
                          {item}
                        </button>
                      ))}
                    </div>
                  )}
                  {renderBackHomeButton()}
                </div>
              )}

              {screen === 'premium' && (
                <div className="space-y-3 text-xs">
                  <div className="text-sm font-semibold text-slate-900 dark:text-slate-100">{t.premium}</div>
                  <p className="text-slate-500 dark:text-slate-400">{t.premiumNote}</p>
                  <select
                    value={payPlan}
                    onChange={(e) => setPayPlan(e.target.value)}
                    className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-700 rounded-md text-slate-900 dark:text-slate-100"
                  >
                    <option>Weekly Starter (7d · INR 49)</option>
                    <option>Monthly Pro (30d · INR 149)</option>
                    <option>Quarterly Plus (90d · INR 399)</option>
                    <option>Half-Yearly Max (180d · INR 699)</option>
                  </select>
                  <div className="flex gap-2">
                    <input
                      type="text"
                      value={payRef}
                      onChange={(e) => setPayRef(e.target.value)}
                      placeholder={t.refPlaceholder}
                      className="flex-1 px-3 py-2 bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-700 rounded-md text-slate-900 dark:text-slate-100"
                    />
                    <button
                      type="button"
                      onClick={() => {
                        if (payRef.trim().length < 4) {
                          notify('Reference ID must be at least 4 characters');
                          return;
                        }
                        const id = `PAY-${Math.random().toString(36).slice(2, 10).toUpperCase()}`;
                        const amount = payPlan.includes('49') ? 49 : payPlan.includes('399') ? 399 : payPlan.includes('699') ? 699 : 149;
                        setPayments((prev) => [
                          { id, userId: '998123400', planName: payPlan.split(' (')[0], amount, ref: payRef.trim(), status: 'pending' },
                          ...prev,
                        ]);
                        setPayRef('');
                        notify(`Submitted ${id} for manual admin verification`);
                      }}
                      className="px-3.5 py-2 font-medium text-white bg-emerald-600 rounded-md hover:bg-emerald-700 whitespace-nowrap cursor-pointer"
                    >
                      {t.submit}
                    </button>
                  </div>
                  {renderBackHomeButton()}
                </div>
              )}

              {screen === 'admin' && (
                role !== 'admin' ? (
                  <div className="space-y-3 text-xs">
                    <div className="text-sm font-semibold text-rose-600 dark:text-rose-400">{t.unauthTitle}</div>
                    <p className="text-slate-600 dark:text-slate-300">{t.unauthBody}</p>
                    {renderBackHomeButton()}
                  </div>
                ) : (
                  <div className="space-y-3 text-xs">
                    <div className="text-sm font-semibold text-slate-900 dark:text-slate-100">{t.adminTitle}</div>

                    <div className="grid grid-cols-2 sm:grid-cols-3 gap-1.5">
                      <button
                        type="button"
                        onClick={() => setAdminTab('stats')}
                        className={`px-2.5 py-2 font-medium text-white rounded-md cursor-pointer ${
                          adminTab === 'stats' ? 'bg-emerald-600' : 'bg-sky-600 hover:bg-sky-700'
                        }`}
                      >
                        {t.adminStats}
                      </button>
                      <button
                        type="button"
                        onClick={() => setAdminTab('settings')}
                        className={`px-2.5 py-2 font-medium text-white rounded-md cursor-pointer ${
                          adminTab === 'settings' ? 'bg-emerald-600' : 'bg-sky-600 hover:bg-sky-700'
                        }`}
                      >
                        {t.adminSettings}
                      </button>
                      <button
                        type="button"
                        onClick={() => setAdminTab('payments')}
                        className={`px-2.5 py-2 font-medium text-white rounded-md cursor-pointer ${
                          adminTab === 'payments' ? 'bg-emerald-600' : 'bg-sky-600 hover:bg-sky-700'
                        }`}
                      >
                        {t.adminPayments} ({pendingCount})
                      </button>
                      <button
                        type="button"
                        onClick={() => setAdminTab('users')}
                        className={`px-2.5 py-2 font-medium text-white rounded-md cursor-pointer ${
                          adminTab === 'users' ? 'bg-emerald-600' : 'bg-sky-600 hover:bg-sky-700'
                        }`}
                      >
                        {t.adminUsers}
                      </button>
                      <button
                        type="button"
                        onClick={() => setAdminTab('channels')}
                        className={`px-2.5 py-2 font-medium text-white rounded-md cursor-pointer ${
                          adminTab === 'channels' ? 'bg-emerald-600' : 'bg-sky-600 hover:bg-sky-700'
                        }`}
                      >
                        {t.adminChannels}
                      </button>
                      <button
                        type="button"
                        onClick={goHome}
                        className="px-2.5 py-2 font-medium text-white bg-rose-600 hover:bg-rose-700 rounded-md cursor-pointer"
                      >
                        {t.backHome}
                      </button>
                    </div>

                    {adminTab === 'stats' && (
                      <div className="p-3 bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 rounded-md font-mono space-y-1 text-slate-700 dark:text-slate-300">
                        <div>Indexed Movies: {SIM_SAMPLE_CATALOG.length} · Channels: 2</div>
                        <div>Pending Payments: {pendingCount} · Searches: {searchCount}</div>
                        <div>Fuzzy Search: {fuzzyEnabled ? 'ON' : 'OFF'} · Force-Sub: {forceSubActive ? 'ON' : 'OFF'}</div>
                        <div>Maintenance: {maintenance ? 'ON' : 'OFF'}</div>
                        <div>Developer Credit: @raj_dev_01</div>
                      </div>
                    )}

                    {adminTab === 'settings' && (
                      <div className="space-y-1.5">
                        <button
                          type="button"
                          onClick={() => {
                            const next = !maintenance;
                            setMaintenance(next);
                            notify(`${t.maintLabel}: ${next ? 'ON' : 'OFF'}`);
                          }}
                          className={`w-full px-3 py-2 font-medium text-white rounded-md cursor-pointer ${
                            maintenance ? 'bg-rose-600 hover:bg-rose-700' : 'bg-emerald-600 hover:bg-emerald-700'
                          }`}
                        >
                          {t.maintLabel}: {maintenance ? 'ON' : 'OFF'}
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            const next = !forceSubActive;
                            setForceSubActive(next);
                            if (!next) setJoinedChannel(false);
                            notify(`${t.fsubLabel}: ${next ? 'ON' : 'OFF'}`);
                          }}
                          className={`w-full px-3 py-2 font-medium text-white rounded-md cursor-pointer ${
                            forceSubActive ? 'bg-emerald-600 hover:bg-emerald-700' : 'bg-rose-600 hover:bg-rose-700'
                          }`}
                        >
                          {t.fsubLabel}: {forceSubActive ? 'ON' : 'OFF'}
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            const next = !fuzzyEnabled;
                            setFuzzyEnabled(next);
                            notify(`${t.fuzzyLabel}: ${next ? 'ON' : 'OFF'}`);
                          }}
                          className={`w-full px-3 py-2 font-medium text-white rounded-md cursor-pointer ${
                            fuzzyEnabled ? 'bg-emerald-600 hover:bg-emerald-700' : 'bg-rose-600 hover:bg-rose-700'
                          }`}
                        >
                          {t.fuzzyLabel}: {fuzzyEnabled ? 'ON' : 'OFF'}
                        </button>
                      </div>
                    )}

                    {adminTab === 'payments' && (
                      <div className="space-y-2">
                        {payments.length === 0 ? (
                          <div className="p-3 bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 rounded-md text-slate-500">
                            {t.noPendingPay}
                          </div>
                        ) : (
                          payments.map((p) => (
                            <div
                              key={p.id}
                              className="p-3 bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 rounded-md flex flex-wrap items-center justify-between gap-2"
                            >
                              <div className="font-mono">
                                <div className="font-medium text-slate-900 dark:text-slate-100">
                                  {p.id} · {p.planName} (INR {p.amount})
                                </div>
                                <div className="text-slate-500 dark:text-slate-400">
                                  Ref: {p.ref} · {p.status.toUpperCase()}
                                </div>
                              </div>
                              {p.status === 'pending' && (
                                <div className="flex gap-1.5">
                                  <button
                                    type="button"
                                    onClick={() => {
                                      setPayments((prev) =>
                                        prev.map((item) => (item.id === p.id ? { ...item, status: 'approved' } : item))
                                      );
                                      notify(`Approved ${p.id}`);
                                    }}
                                    className="px-2.5 py-1 text-white bg-emerald-600 rounded hover:bg-emerald-700 cursor-pointer"
                                  >
                                    {t.approve}
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => {
                                      setPayments((prev) =>
                                        prev.map((item) => (item.id === p.id ? { ...item, status: 'rejected' } : item))
                                      );
                                      notify(`Rejected ${p.id}`);
                                    }}
                                    className="px-2.5 py-1 text-white bg-rose-600 rounded hover:bg-rose-700 cursor-pointer"
                                  >
                                    {t.reject}
                                  </button>
                                </div>
                              )}
                            </div>
                          ))
                        )}
                      </div>
                    )}

                    {adminTab === 'users' && (
                      <div className="p-3 bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 rounded-md font-mono space-y-1 text-slate-700 dark:text-slate-300">
                        <div>• Raj (@raj_dev_01) · OWNER · {lang.toUpperCase()}</div>
                        <div>• User 519082341 · ACTIVE · EN</div>
                        <div>• User 998123400 · ACTIVE · HI</div>
                      </div>
                    )}

                    {adminTab === 'channels' && (
                      <div className="p-3 bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 rounded-md font-mono space-y-1 text-slate-700 dark:text-slate-300">
                        <div>• Authorized Vault (source) · ON · {SIM_SAMPLE_CATALOG.length} files</div>
                        <div>• @RajMovieUpdates (force_sub) · {forceSubActive ? 'ON' : 'OFF'}</div>
                      </div>
                    )}

                    {renderBackHomeButton()}
                  </div>
                )
              )}

              {screen === 'help' && (
                <div className="space-y-3 text-xs text-slate-700 dark:text-slate-300">
                  <div className="text-sm font-semibold text-slate-900 dark:text-slate-100">{t.commandsTitle}</div>
                  <div className="grid grid-cols-3 gap-1.5 font-mono">
                    {[
                      { cmd: '/start', go: () => goHome() },
                      { cmd: '/search', go: () => setScreen('search') },
                      { cmd: '/trending', go: () => { setQuery(''); setScreen('search'); } },
                      { cmd: '/history', go: () => setScreen('history') },
                      { cmd: '/account', go: () => setScreen('account') },
                      { cmd: '/myplan', go: () => setScreen('premium') },
                      { cmd: '/language', go: () => setScreen('language') },
                      { cmd: '/about', go: () => setScreen('about') },
                      { cmd: '/developer', go: () => setScreen('developer') },
                    ].map((item) => (
                      <button
                        key={item.cmd}
                        type="button"
                        onClick={item.go}
                        className="px-2 py-1.5 text-[11px] font-medium text-white bg-sky-600 hover:bg-sky-700 rounded cursor-pointer"
                      >
                        {item.cmd}
                      </button>
                    ))}
                  </div>
                  <div className="text-slate-500">{t.commandsTip}</div>
                  {renderBackHomeButton()}
                </div>
              )}

              {screen === 'about' && (
                <div className="space-y-3 text-xs text-slate-700 dark:text-slate-300">
                  <div className="text-sm font-semibold text-slate-900 dark:text-slate-100">{t.aboutTitle}</div>
                  <div className="space-y-1 font-mono">
                    <div>Version 3.0.0 · Python 3.12 · Aiogram 3.25+</div>
                    <div>Developer: Raj (@raj_dev_01)</div>
                    <div>Database: MongoDB (Motor) · Cache: Redis</div>
                    <div>TMDB API v3 · APScheduler · Docker</div>
                  </div>
                  {renderBackHomeButton()}
                </div>
              )}

              {screen === 'developer' && (
                <div className="space-y-3 text-xs">
                  <div className="overflow-hidden rounded-lg border border-slate-200 dark:border-slate-700 max-w-[260px] bg-slate-100 dark:bg-slate-950">
                    <img
                      src="/assets/aistudio/1797266607180_2_0d57e964.jpg"
                      alt="Raj (@raj_dev_01) developer profile"
                      referrerPolicy="no-referrer"
                      className="w-full aspect-square object-cover"
                    />
                  </div>
                  <div className="space-y-1 text-slate-700 dark:text-slate-300 font-mono">
                    <div className="text-sm font-sans font-semibold text-slate-900 dark:text-slate-100">{t.devTitle}</div>
                    <div>Name: Raj · Username: @raj_dev_01</div>
                    <div>Project: Raj Movie Bot — Ultimate Pro Max v3.0.0</div>
                    <div>Asset: raj_movie_bot/assets/developer_profile.jpg</div>
                  </div>
                  <div className="grid grid-cols-2 gap-2 pt-1">
                    <a
                      href="https://t.me/raj_dev_01"
                      target="_blank"
                      rel="noreferrer"
                      className="px-3.5 py-2 text-xs font-medium text-white bg-sky-600 hover:bg-sky-700 rounded-md transition-colors text-center"
                    >
                      {t.contactDev}
                    </a>
                    <button
                      type="button"
                      onClick={goHome}
                      className="px-3.5 py-2 text-xs font-medium text-white bg-emerald-600 hover:bg-emerald-700 rounded-md transition-colors cursor-pointer"
                    >
                      {t.backHome}
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            runSearch(query);
          }}
          className="flex items-center gap-2 px-4 py-3 border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900"
        >
          <Search className="w-4 h-4 text-slate-400 shrink-0" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t.searchHint}
            className="flex-1 text-xs sm:text-sm bg-transparent text-slate-900 dark:text-slate-100 placeholder:text-slate-400 focus:outline-none"
          />
          <button
            type="submit"
            className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium text-white bg-sky-600 rounded-md hover:bg-sky-700 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
          >
            <Send className="w-3.5 h-3.5" />
            {t.searchBtn}
          </button>
        </form>
      </section>
    </div>
  );
}
