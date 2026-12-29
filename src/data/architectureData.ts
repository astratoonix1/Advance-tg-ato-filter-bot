import type { SimLang } from '../types';

export interface CollectionSpec {
  name: string;
  purpose: string;
  indexes: string[];
  keyFields: string[];
}

export const MONGO_COLLECTIONS: CollectionSpec[] = [
  {
    name: 'users',
    purpose: 'User profiles, preferred language (EN/HI/BN/AS), ban status, and daily search quota counters.',
    indexes: ['uniq_user_id', 'idx_user_banned', 'idx_user_last_active', 'idx_user_language'],
    keyFields: ['user_id', 'first_name', 'username', 'language', 'is_banned', 'daily_searches', 'daily_search_date'],
  },
  {
    name: 'admins',
    purpose: 'Authorized owner and administrator registry checked server-side on every privileged action.',
    indexes: ['uniq_admin_user_id', 'idx_admin_role'],
    keyFields: ['user_id', 'role', 'username', 'added_by', 'created_at'],
  },
  {
    name: 'movies',
    purpose: 'Canonical movie catalog enriched with TMDB metadata, posters, genres, ratings, and IMDb IDs.',
    indexes: ['idx_movie_title_year', 'idx_movie_tmdb_id', 'idx_movie_imdb_id', 'txt_movie_search', 'idx_movie_popularity', 'idx_movie_rating'],
    keyFields: ['title', 'normalized_title', 'year', 'tmdb_id', 'imdb_id', 'rating', 'genres', 'poster_path'],
  },
  {
    name: 'files',
    purpose: 'Deduplicated authorized Telegram channel files with extracted quality, language, codec, and origin pointer.',
    indexes: ['uniq_file_fingerprint', 'uniq_file_origin', 'idx_file_norm_title', 'idx_file_quality', 'idx_file_languages', 'txt_file_search'],
    keyFields: ['fingerprint', 'channel_id', 'message_id', 'file_id', 'quality', 'languages', 'codec', 'source'],
  },
  {
    name: 'channels',
    purpose: 'Registered source indexing channels, force-subscribe gates, and update channel metadata.',
    indexes: ['uniq_channel_id', 'idx_channel_type_enabled'],
    keyFields: ['channel_id', 'title', 'channel_type', 'username', 'invite_link', 'enabled', 'last_message_id'],
  },
  {
    name: 'subscriptions',
    purpose: 'Editable Premium plans (7, 30, 90, 180 days, or custom) with pricing and daily search caps.',
    indexes: ['uniq_plan_id', 'idx_plan_active_days'],
    keyFields: ['plan_id', 'name', 'duration_days', 'price', 'currency', 'daily_search_limit', 'active'],
  },
  {
    name: 'premium_users',
    purpose: 'Active subscriber entitlements, expiry timestamps, granted_by audit, and renewal reminder flags.',
    indexes: ['uniq_premium_user_id', 'idx_premium_expires', 'idx_premium_active_exp'],
    keyFields: ['user_id', 'plan_id', 'active', 'daily_search_limit', 'expires_at', 'reminder_sent'],
  },
  {
    name: 'payments',
    purpose: 'Manual verification request ledger. Strictly enforces pending -> approved/rejected transitions.',
    indexes: ['uniq_payment_id', 'idx_payment_user', 'idx_payment_status', 'idx_payment_ref'],
    keyFields: ['payment_id', 'user_id', 'plan_id', 'amount', 'reference_id', 'proof_file_id', 'status', 'reviewed_by'],
  },
  {
    name: 'bot_settings',
    purpose: 'Dynamic runtime flags, owner profile, payment instructions, schema version, and translation overrides.',
    indexes: ['uniq_setting_key'],
    keyFields: ['key', 'value', 'updated_at'],
  },
  {
    name: 'search_history',
    purpose: 'Per-user query log powering history views and daily/monthly search analytics with 180-day TTL.',
    indexes: ['idx_hist_user_time', 'idx_hist_day', 'idx_hist_month', 'ttl_hist_180d'],
    keyFields: ['user_id', 'query', 'results_count', 'day_key', 'month_key', 'created_at'],
  },
  {
    name: 'broadcasts',
    purpose: 'Audit records of admin copy/forward broadcasts with delivered, blocked, and failed tallies.',
    indexes: ['uniq_broadcast_id', 'idx_broadcast_created'],
    keyFields: ['broadcast_id', 'admin_id', 'mode', 'total_targets', 'sent', 'failed', 'blocked'],
  },
  {
    name: 'activity_logs',
    purpose: 'Structured security and error event log with automatic 90-day TTL expiration.',
    indexes: ['idx_activity_created', 'idx_activity_event', 'idx_activity_level', 'ttl_activity_90d'],
    keyFields: ['event_type', 'level', 'message', 'actor_id', 'metadata', 'created_at'],
  },
  {
    name: 'indexing_jobs',
    purpose: 'Bulk indexing and reindexing progress tracker storing failed message IDs for recovery.',
    indexes: ['uniq_job_id', 'idx_job_channel_status', 'idx_job_started'],
    keyFields: ['job_id', 'channel_id', 'mode', 'status', 'processed', 'inserted', 'duplicates', 'failed_message_ids'],
  },
];

export interface CommandSpec {
  cmd: string;
  scope: 'User' | 'Admin' | 'Owner';
  description: string;
}

export const COMMAND_LIST: CommandSpec[] = [
  { cmd: '/start', scope: 'User', description: 'Personalized welcome card, status, stack info, and 12-item menu' },
  { cmd: '/search <title>', scope: 'User', description: 'Auto-filter search with inline quality, language, and year filters' },
  { cmd: '/trending', scope: 'User', description: 'Browse TMDB weekly trending movie cards' },
  { cmd: '/top', scope: 'User', description: 'Browse TMDB top rated catalog' },
  { cmd: '/latest', scope: 'User', description: 'List newly indexed authorized files' },
  { cmd: '/history', scope: 'User', description: 'Inspect and clear personal search history' },
  { cmd: '/account', scope: 'User', description: 'Plan tier, daily search quota, expiry, and language' },
  { cmd: '/myplan', scope: 'User', description: 'Browse Premium plans and submit manual payment reference' },
  { cmd: '/language', scope: 'User', description: 'Switch between English, Hindi, Bengali, and Assamese' },
  { cmd: '/settings', scope: 'User', description: 'User preferences and language shortcut' },
  { cmd: '/help', scope: 'User', description: 'Command guide and search filtering tips' },
  { cmd: '/about', scope: 'User', description: 'Owner info, channels, framework, DB, and uptime' },
  { cmd: '/admin · /stats', scope: 'Admin', description: 'Private dashboard metrics, DB latency, and export triggers' },
  { cmd: '/users', scope: 'Admin', description: 'Inspect recently active users and status' },
  { cmd: '/broadcast [forward]', scope: 'Admin', description: 'Throttled copy or forward announcement to active users' },
  { cmd: '/index <cid> <s_id> <e_id>', scope: 'Admin', description: 'Start or stop bulk authorized channel indexing' },
  { cmd: '/reindex <cid> [end_id]', scope: 'Admin', description: 'Rescan and resync an authorized source channel' },
  { cmd: '/addchannel · /removechannel', scope: 'Admin', description: 'Manage source, force-sub, and update channels' },
  { cmd: '/channels', scope: 'Admin', description: 'List connected channels and file totals' },
  { cmd: '/setforce <cid|off>', scope: 'Admin', description: 'Configure or disable force-subscribe verification' },
  { cmd: '/setupdate <link>', scope: 'Admin', description: 'Update official update channel link' },
  { cmd: '/addpremium · /removepremium', scope: 'Admin', description: 'Grant or revoke user Premium access' },
  { cmd: '/ban · /unban', scope: 'Admin', description: 'Restrict or restore user access' },
  { cmd: '/setowner <name|@user>', scope: 'Admin', description: 'Update displayed owner profile metadata' },
  { cmd: '/maintenance <on|off>', scope: 'Admin', description: 'Toggle maintenance mode (admins bypass)' },
  { cmd: '/logs [LEVEL]', scope: 'Admin', description: 'Inspect secret-redacted ring buffer or DB logs' },
  { cmd: '/addadmin · /removeadmin', scope: 'Owner', description: 'Promote or demote administrators' },
  { cmd: '/backup · /restore <file>', scope: 'Owner', description: 'SHA-256 verified gzip JSON archive backup/restore' },
];

export const MIDDLEWARE_PIPELINE = [
  { step: '01', name: 'ErrorLoggingMiddleware', role: 'Catches unhandled exceptions, persists sanitized ERROR logs to MongoDB, sends safe user fallback.' },
  { step: '02', name: 'AuthContextMiddleware', role: 'Upserts user profile, resolves Owner/Admin role from config + DB, blocks banned non-admin accounts.' },
  { step: '03', name: 'I18nMiddleware', role: 'Injects localized translator t() using user language (EN/HI/BN/AS) with live admin DB overrides.' },
  { step: '04', name: 'ThrottleMiddleware', role: 'Enforces Redis/memory sliding-window flood protection per user ID before heavy DB/API calls.' },
  { step: '05', name: 'ForceSubscribeMiddleware', role: 'Verifies membership in required channels with 90s cache and Verify button bypass.' },
];

export const FEATURE_CHECKLIST = [
  'Aiogram 3.25+ async modular architecture with permanent @raj_dev_01 credit',
  'Colorful Telegram Bot API ButtonStyle inline buttons (primary blue, success green, danger red)',
  'All 13 MongoDB collections with indexes, unique constraints, and TTL cleanup',
  'Versioned schema migrations & SHA-256 verified gzip backup/restore',
  'Redis async cache with bounded in-memory TTL fallback',
  'Automatic channel post indexing, bulk range jobs, stop & failure recovery',
  'Parser for title, year, quality (480p-2160p), 12 languages, codec, source, IMDb, S/E',
  'Fuzzy search, spelling correction, partial match, ranking, & 64-byte safe callbacks',
  'Full TMDB API v3 HTTPX client with retry, rate-limit backoff, & poster cards',
  'Multi-channel Force Subscribe gate with public/private invite resolution',
  'Strict manual payment verification workflow (never auto-approved)',
  '4-language localization (English, Hindi, Bengali, Assamese) with parity tests',
  'APScheduler jobs: expiry sweep, 48h renewal reminders, cache & DB health checks',
  'Secret-redacting logger, aiohttp /healthz & /readyz server, Docker, Koyeb & Render',
  'Developer profile photo asset (assets/developer_profile.jpg) with /developer command & bottom button',
  '27 passing automated unit tests (branding, button styles, photo asset, parser, fuzzy matcher, payments, security)',
];

export const SIM_TRANSLATIONS: Record<SimLang, Record<string, string>> = {
  en: {
    langName: 'English',
    welcome: 'Welcome, Raj!',
    subtitle: 'Your complete authorized movie discovery, indexing, and auto-filter ecosystem.',
    search: 'Search Movies',
    trending: 'Trending',
    top: 'Top Rated',
    popular: 'Popular',
    latest: 'Latest',
    available: 'Available',
    account: 'My Account',
    premium: 'Premium Plans',
    history: 'Search History',
    language: 'Language',
    help: 'Help',
    about: 'About',
    developer: 'Developer',
    developerProfile: 'Developer Profile',
    admin: 'Admin Panel',
    fsubTitle: 'Join Required Channels',
    fsubBody: 'Please join the official update channel below before using the bot, then tap Verify Joined.',
    verify: 'Verify Joined',
    searchHint: 'Type a movie name (e.g. avngers, pathaan 1080p, kantara)...',
    didYouMean: 'Did you mean:',
    noResults: 'No indexed files matched',
  },
  hi: {
    langName: 'हिन्दी',
    welcome: 'स्वागत है, Raj!',
    subtitle: 'आपका अधिकृत मूवी खोज, इंडेक्सिंग और ऑटो-फ़िल्टर प्लेटफ़ॉर्म।',
    search: 'फिल्में खोजें',
    trending: 'ट्रेंडिंग',
    top: 'टॉप रेटेड',
    popular: 'लोकप्रिय',
    latest: 'नवीनतम',
    available: 'उपलब्ध',
    account: 'मेरा खाता',
    premium: 'प्रीमियम प्लान',
    history: 'खोज इतिहास',
    language: 'भाषा सेटिंग्स',
    help: 'सहायता',
    about: 'जानकारी',
    developer: 'डेवलपर',
    developerProfile: 'डेवलपर प्रोफ़ाइल',
    admin: 'एडमिन पैनल',
    fsubTitle: 'आवश्यक चैनल जॉइन करें',
    fsubBody: 'बॉट उपयोग जारी रखने के लिए नीचे दिया गया चैनल जॉइन करें और सत्यापित करें दबाएं।',
    verify: 'सत्यापित करें',
    searchHint: 'फिल्म का नाम लिखें (जैसे avngers, pathaan 1080p, kantara)...',
    didYouMean: 'क्या आपका मतलब था:',
    noResults: 'कोई इंडेक्स फ़ाइल नहीं मिली:',
  },
  bn: {
    langName: 'বাংলা',
    welcome: 'স্বাগতম, Raj!',
    subtitle: 'আপনার অনুমোদিত সিনেমা অনুসন্ধান, ইনডেক্সিং ও অটো-ফিল্টার সিস্টেম।',
    search: 'সিনেমা খুঁজুন',
    trending: 'ট্রেন্ডিং',
    top: 'টপ রেটেড',
    popular: 'জনপ্রিয়',
    latest: 'সর্বশেষ',
    available: 'উপলব্ধ',
    account: 'আমার অ্যাকাউন্ট',
    premium: 'প্রিমিয়াম প্ল্যান',
    history: 'সার্চ ইতিহাস',
    language: 'ভাষা সেটিংস',
    help: 'সাহায্য',
    about: 'সম্পর্কে',
    developer: 'ডেভেলপার',
    developerProfile: 'ডেভেলপার প্রোফাইল',
    admin: 'অ্যাডমিন প্যানেল',
    fsubTitle: 'প্রয়োজনীয় চ্যানেলে যোগ দিন',
    fsubBody: 'বট ব্যবহার করতে নিচের চ্যানেলে যোগ দিন এবং যাচাই করুন চাপুন।',
    verify: 'যাচাই করুন',
    searchHint: 'সিনেমার নাম লিখুন (যেমন avngers, pathaan 1080p)...',
    didYouMean: 'আপনি কি বোঝাতে চেয়েছেন:',
    noResults: 'কোনো ফাইল পাওয়া যায়নি:',
  },
  as: {
    langName: 'অসমীয়া',
    welcome: 'স্বাগতম, Raj!',
    subtitle: 'আপোনাৰ অনুমোদিত চিনেমা অনুসন্ধান, ইণ্ডেক্সিং আৰু অটো-ফিল্টাৰ ব্যৱস্থা।',
    search: 'চিনেমা বিচাৰক',
    trending: 'ট্ৰেণ্ডিং',
    top: 'টপ ৰেটেড',
    popular: 'জনপ্ৰিয়',
    latest: 'শেহতীয়া',
    available: 'উপলব্ধ',
    account: 'মোৰ একাউণ্ট',
    premium: 'প্ৰিমিয়াম প্লেন',
    history: 'অনুসন্ধান ইতিহাস',
    language: 'ভাষা ছেটিংছ',
    help: 'সহায়',
    about: 'বিষয়ে',
    developer: 'ডেভেলপাৰ',
    developerProfile: 'ডেভেলপাৰ প্ৰফাইল',
    admin: 'এডমিন পেনেল',
    fsubTitle: 'প্ৰয়োজনীয় চেনেলত যোগ দিয়ক',
    fsubBody: 'বট ব্যৱহাৰ কৰিবলৈ তলৰ চেনেলত যোগ দি সত্যাপন কৰক টিপক।',
    verify: 'সত্যাপন কৰক',
    searchHint: 'চিনেমাৰ নাম লিখক (যেনে avngers, pathaan 1080p)...',
    didYouMean: 'আপুনি বুজাব বিচাৰিছে নেকি:',
    noResults: 'কোনো ফাইল পোৱা নগ\'ল:',
  },
};

export interface SimMovieItem {
  id: string;
  title: string;
  year: number;
  quality: '480p' | '720p' | '1080p' | '2160p';
  language: string;
  sizeMb: number;
  rating: number;
  codec: string;
  genres: string;
  overview: string;
}

export const SIM_SAMPLE_CATALOG: SimMovieItem[] = [
  { id: 'm1', title: 'Inception', year: 2010, quality: '2160p', language: 'Hindi / English', sizeMb: 4120, rating: 8.8, codec: 'HEVC', genres: 'Sci-Fi, Action', overview: 'A skilled thief who enters dreams to steal corporate secrets takes on an inverse mission: planting an idea.' },
  { id: 'm2', title: 'Inception', year: 2010, quality: '1080p', language: 'Hindi / English', sizeMb: 2150, rating: 8.8, codec: 'x265', genres: 'Sci-Fi, Action', overview: 'A skilled thief who enters dreams to steal corporate secrets takes on an inverse mission: planting an idea.' },
  { id: 'm3', title: 'Interstellar', year: 2014, quality: '1080p', language: 'English / Hindi', sizeMb: 2890, rating: 8.7, codec: 'x265', genres: 'Sci-Fi, Drama', overview: 'Explorers travel through a newly discovered wormhole in search of a habitable world for humanity.' },
  { id: 'm4', title: 'Interstellar', year: 2014, quality: '720p', language: 'Hindi', sizeMb: 1240, rating: 8.7, codec: 'x264', genres: 'Sci-Fi, Drama', overview: 'Explorers travel through a newly discovered wormhole in search of a habitable world for humanity.' },
  { id: 'm5', title: 'Kantara', year: 2022, quality: '1080p', language: 'Hindi / Kannada', sizeMb: 1980, rating: 8.2, codec: 'WEB-DL', genres: 'Action, Thriller', overview: 'A spirited village rebel clashes with an officer over ancestral forest land rooted in deep folklore.' },
  { id: 'm6', title: 'Pathaan', year: 2023, quality: '1080p', language: 'Hindi', sizeMb: 1840, rating: 6.7, codec: 'x265', genres: 'Action, Spy', overview: 'An exiled field agent returns to thwart a rogue mercenary group threatening national security.' },
  { id: 'm7', title: 'Pathaan', year: 2023, quality: '480p', language: 'Hindi', sizeMb: 512, rating: 6.7, codec: 'x264', genres: 'Action, Spy', overview: 'An exiled field agent returns to thwart a rogue mercenary group threatening national security.' },
  { id: 'm8', title: 'Jawan', year: 2023, quality: '2160p', language: 'Hindi / Tamil', sizeMb: 3740, rating: 7.0, codec: 'AV1', genres: 'Action, Drama', overview: 'A high-stakes vigilante sets out to expose systemic failures with an elite women-led tactical crew.' },
  { id: 'm9', title: 'Jawan', year: 2023, quality: '720p', language: 'Hindi', sizeMb: 1120, rating: 7.0, codec: 'x264', genres: 'Action, Drama', overview: 'A high-stakes vigilante sets out to expose systemic failures with an elite women-led tactical crew.' },
  { id: 'm10', title: 'Avengers Endgame', year: 2019, quality: '1080p', language: 'Hindi / English', sizeMb: 3200, rating: 8.4, codec: 'BluRay', genres: 'Action, Sci-Fi', overview: 'The surviving Avengers assemble one last time to reverse the snap and restore balance across the universe.' },
  { id: 'm11', title: 'Village Rockstars', year: 2017, quality: '1080p', language: 'Assamese', sizeMb: 1380, rating: 7.9, codec: 'WEB-DL', genres: 'Drama', overview: 'A young girl in rural Assam dreams of owning a real electric guitar and forming her own rock band.' },
  { id: 'm12', title: 'Pather Panchali', year: 1955, quality: '1080p', language: 'Bengali', sizeMb: 1690, rating: 8.6, codec: 'BluRay', genres: 'Classic, Drama', overview: 'Apu and his sister Durga grow up in a rural Bengali village amid hardship, wonder, and resilience.' },
];
