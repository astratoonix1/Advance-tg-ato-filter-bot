import { useState } from 'react';
import { Check, Copy, Download } from 'lucide-react';

interface SnippetCardProps {
  title: string;
  code: string;
  description?: string;
}

function SnippetBlock({ title, code, description }: SnippetCardProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    } catch {
      // Ignore clipboard failure
    }
  };

  return (
    <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg overflow-hidden">
      <div className="flex items-center justify-between gap-4 px-4 py-2.5 border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950/60">
        <div>
          <h3 className="text-xs sm:text-sm font-semibold text-slate-900 dark:text-slate-100">{title}</h3>
          {description && <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">{description}</p>}
        </div>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 dark:text-slate-200 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-md hover:bg-slate-100 dark:hover:bg-slate-700 whitespace-nowrap shrink-0 cursor-pointer"
        >
          {copied ? <Check className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
          {copied ? 'Copied' : 'Copy'}
        </button>
      </div>
      <pre className="p-4 overflow-x-auto text-xs font-mono leading-5 text-slate-800 dark:text-slate-200">
        <code>{code}</code>
      </pre>
    </div>
  );
}

const LOCAL_INSTALL = `cd raj_movie_bot
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python bot.py`;

const DOCKER_RUN = `cd raj_movie_bot
cp .env.example .env
docker compose up -d --build
docker compose logs -f bot
curl http://127.0.0.1:8000/healthz
curl http://127.0.0.1:8000/readyz`;

const TEST_COMMANDS = `cd raj_movie_bot
python3 -m compileall -q .
python3 -m unittest discover -s tests -v
pytest -v`;

const GITHUB_PUSH = `cd raj_movie_bot
git init
git add .
git commit -m "feat: Raj Movie Bot Ultimate Pro Max Edition"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/raj-movie-bot.git
git push -u origin main`;

export function DeployGuideView() {
  const [ownerName, setOwnerName] = useState('Raj');
  const [ownerUsername, setOwnerUsername] = useState('raj_dev_01');
  const [dbName, setDbName] = useState('raj_movie_bot');
  const [freeLimit, setFreeLimit] = useState('20');
  const [premiumLimit, setPremiumLimit] = useState('250');
  const [defaultLang, setDefaultLang] = useState('en');
  const [hosting, setHosting] = useState('Koyeb');

  const generatedEnv = `# Generated template — fill in real secrets locally or in your cloud host panel
BOT_TOKEN="YOUR_TELEGRAM_BOT_TOKEN_FROM_BOTFATHER"
OWNER_ID="123456789"
OWNER_NAME="${ownerName}"
OWNER_USERNAME="${ownerUsername.replace(/^@/, '')}"
ADMIN_IDS="123456789"
BOT_NAME="Raj Movie Bot"
BOT_VERSION="3.0.0"
DEVELOPER_CREDIT="Raj (@raj_dev_01)"
OFFICIAL_CHANNEL="https://t.me/your_official_channel"
UPDATE_CHANNEL="https://t.me/your_update_channel"
SUPPORT_GROUP="https://t.me/your_support_group"
FORCE_SUB_CHANNELS=""
MONGO_URI="mongodb+srv://USERNAME:PASSWORD@cluster.example.mongodb.net/?retryWrites=true&w=majority"
MONGO_DB_NAME="${dbName}"
REDIS_URL="redis://localhost:6379/0"
TMDB_API_KEY="YOUR_TMDB_V3_API_KEY"
FREE_DAILY_SEARCH_LIMIT="${freeLimit}"
PREMIUM_DAILY_SEARCH_LIMIT="${premiumLimit}"
RESULTS_PER_PAGE="8"
DEFAULT_LANGUAGE="${defaultLang}"
HOSTING_PROVIDER="${hosting}"
PORT="8000"
LOG_LEVEL="INFO"`;

  const downloadEnvTemplate = () => {
    const blob = new Blob([generatedEnv], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = '.env.example';
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <SnippetBlock title="1. Local Python 3.12+ Installation" code={LOCAL_INSTALL} />
        <SnippetBlock title="2. Automated Test Suite" code={TEST_COMMANDS} description="Runs syntax compile check + 21 unit tests" />
        <SnippetBlock title="3. Docker Compose (Bot + Mongo 7 + Redis 7)" code={DOCKER_RUN} />
        <SnippetBlock title="4. Push to Private GitHub Repo" code={GITHUB_PUSH} description=".gitignore excludes .env and backups/" />
      </div>

      <section className="grid grid-cols-1 md:grid-cols-2 gap-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-5 text-xs text-slate-700 dark:text-slate-300 leading-relaxed">
        <div className="space-y-2">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">Koyeb Deployment</h3>
          <ol className="list-decimal list-inside space-y-1">
            <li>Push <code className="font-mono">raj_movie_bot/</code> to a private GitHub repository.</li>
            <li>Create a new Web Service linked to GitHub using the Dockerfile builder.</li>
            <li>Set exposed port to <code className="font-mono">8000</code> and health check path to <code className="font-mono">/healthz</code>.</li>
            <li>Add secrets from <code className="font-mono">.env.example</code> in Koyeb Environment Variables.</li>
            <li>Deploy and verify <code className="font-mono">/readyz</code> reports <code className="font-mono">database_ok: true</code>.</li>
          </ol>
        </div>
        <div className="space-y-2">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">Render Deployment</h3>
          <ol className="list-decimal list-inside space-y-1">
            <li>Included <code className="font-mono">render.yaml</code> defines the Docker service and health check.</li>
            <li>Select New → Blueprint on Render and connect your repository.</li>
            <li>Provide <code className="font-mono">BOT_TOKEN</code>, <code className="font-mono">OWNER_ID</code>, <code className="font-mono">MONGO_URI</code>, <code className="font-mono">REDIS_URL</code>, and <code className="font-mono">TMDB_API_KEY</code>.</li>
            <li>MongoDB Atlas indexes and schema migrations execute automatically on boot.</li>
          </ol>
        </div>
        <div className="space-y-2 pt-3 border-t border-slate-200 dark:border-slate-800">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">MongoDB Atlas &amp; Redis</h3>
          <p>
            Create a free MongoDB Atlas M0 cluster, grant read/write user access, allow container IP egress under Network Access, and paste the <code className="font-mono">mongodb+srv://</code> string into <code className="font-mono">MONGO_URI</code>. Redis is optional: if omitted, the bot runs cleanly on its bounded in-memory TTL cache.
          </p>
        </div>
        <div className="space-y-2 pt-3 border-t border-slate-200 dark:border-slate-800">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">BotFather &amp; TMDB Setup</h3>
          <p>
            Run <code className="font-mono">/newbot</code> in @BotFather for <code className="font-mono">BOT_TOKEN</code>. Make the bot an Administrator in your authorized source and force-subscribe channels, then register them with <code className="font-mono">/addchannel</code>. Grab a v3 API key from TMDB Settings → API for posters, ratings, and trending lists.
          </p>
        </div>
      </section>

      <section className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-lg p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">.env.example Template Builder</h3>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              Generates a local template with non-secret defaults. Never enter live API keys or bot tokens in a browser.
            </p>
          </div>
          <button
            type="button"
            onClick={downloadEnvTemplate}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-medium text-white bg-sky-600 rounded-md hover:bg-sky-700 whitespace-nowrap cursor-pointer"
          >
            <Download className="w-3.5 h-3.5" />
            Download .env.example
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
          <label className="space-y-1">
            <span className="text-slate-600 dark:text-slate-400">Owner Name</span>
            <input value={ownerName} onChange={(e) => setOwnerName(e.target.value)} className="w-full px-3 py-1.5 bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-700 rounded-md text-slate-900 dark:text-slate-100" />
          </label>
          <label className="space-y-1">
            <span className="text-slate-600 dark:text-slate-400">Owner Username</span>
            <input value={ownerUsername} onChange={(e) => setOwnerUsername(e.target.value)} className="w-full px-3 py-1.5 bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-700 rounded-md text-slate-900 dark:text-slate-100" />
          </label>
          <label className="space-y-1">
            <span className="text-slate-600 dark:text-slate-400">MongoDB Name</span>
            <input value={dbName} onChange={(e) => setDbName(e.target.value)} className="w-full px-3 py-1.5 font-mono bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-700 rounded-md text-slate-900 dark:text-slate-100" />
          </label>
          <label className="space-y-1">
            <span className="text-slate-600 dark:text-slate-400">Hosting Target</span>
            <select value={hosting} onChange={(e) => setHosting(e.target.value)} className="w-full px-3 py-1.5 bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-700 rounded-md text-slate-900 dark:text-slate-100">
              <option>Koyeb</option>
              <option>Render</option>
              <option>Docker / VPS</option>
            </select>
          </label>
          <label className="space-y-1">
            <span className="text-slate-600 dark:text-slate-400">Free Daily Limit</span>
            <input type="number" min={1} value={freeLimit} onChange={(e) => setFreeLimit(e.target.value)} className="w-full px-3 py-1.5 font-mono tabular-nums bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-700 rounded-md text-slate-900 dark:text-slate-100" />
          </label>
          <label className="space-y-1">
            <span className="text-slate-600 dark:text-slate-400">Premium Daily Limit</span>
            <input type="number" min={1} value={premiumLimit} onChange={(e) => setPremiumLimit(e.target.value)} className="w-full px-3 py-1.5 font-mono tabular-nums bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-700 rounded-md text-slate-900 dark:text-slate-100" />
          </label>
          <label className="space-y-1">
            <span className="text-slate-600 dark:text-slate-400">Default Language</span>
            <select value={defaultLang} onChange={(e) => setDefaultLang(e.target.value)} className="w-full px-3 py-1.5 bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-700 rounded-md text-slate-900 dark:text-slate-100">
              <option value="en">English (en)</option>
              <option value="hi">Hindi (hi)</option>
              <option value="bn">Bengali (bn)</option>
              <option value="as">Assamese (as)</option>
            </select>
          </label>
        </div>

        <pre className="p-4 rounded-md bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-[11.5px] leading-5 font-mono text-slate-800 dark:text-slate-200 overflow-x-auto">
          <code>{generatedEnv}</code>
        </pre>
      </section>
    </div>
  );
}
