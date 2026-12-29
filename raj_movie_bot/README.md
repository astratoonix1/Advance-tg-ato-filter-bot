# Raj Movie Bot — Ultimate Pro Max Edition

> **Creator & Developer:** Raj Dev ([@raj_dev_01](https://t.me/raj_dev_01))
>
> **License & Attribution:** Licensed under the terms in [`LICENSE`](./LICENSE). Original copyright and creator attribution banners must remain intact. Operator contact links (`MOVIE_GROUP`, `UPDATE_CHANNEL`, `SUPPORT_GROUP`) and `BANNER_URL` can be customized via `.env`.

Production-ready asynchronous Telegram auto-filter, movie discovery, subscription, and administration ecosystem built with **Python 3.12+**, **Aiogram 3.25+ (with colorful `ButtonStyle` inline buttons: Blue/Primary, Green/Success, Red/Danger)**, **MongoDB (Motor)**, **Redis**, **TMDB API**, **HTTPX**, **APScheduler**, and **Docker**.

> **Compliance Notice:** Only index and distribute Telegram channel media that you own or are explicitly authorized to distribute.

## Key Environment Variables

- `BANNER_URL`: HTTPS URL or Telegram `file_id` for the `/start` banner (falls back to `assets/banner.jpg`).
- `MOVIE_GROUP` / `UPDATE_CHANNEL` / `SUPPORT_GROUP`: Operator links shown first to users (empty values fall back to verified remote creator defaults).
- `LOG_CHANNEL_ID`: Optional channel ID strictly for operational activity logs (`0` disables logging).
- `DB_CHANNEL_IDS`: Comma-separated authorized movie database channel IDs for automatic indexing.

## Quick Start (Local)

```bash
cd raj_movie_bot
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your BOT_TOKEN, OWNER_ID, MONGO_URI, REDIS_URL, TMDB_API_KEY
python bot.py
```

## Run Automated Tests

```bash
python -m unittest discover -s tests -v
# or with pytest:
pytest -v
```

## MongoDB Atlas Setup

1. Create a free M0 cluster on MongoDB Atlas.
2. Add a database user with **Read and write to any database** permissions.
3. Under **Network Access**, allow your hosting provider IP (or `0.0.0.0/0` for dynamic PaaS containers).
4. Copy the `mongodb+srv://...` connection string into `MONGO_URI` and set `MONGO_DB_NAME="raj_movie_bot"`.
5. Indexes and versioned migrations execute automatically on startup across all 13 collections.

## Redis Setup

- Local/Docker: `REDIS_URL="redis://redis:6379/0"`
- Cloud: Upstash / Redis Cloud TLS URL (`rediss://...`)
- Optional: If `REDIS_URL` is omitted or temporarily unreachable, the bot degrades cleanly to a bounded in-memory TTL cache.

## TMDB API Setup

1. Register at `https://www.themoviedb.org/`.
2. Open **Settings → API** and generate a v3 API key.
3. Set `TMDB_API_KEY` in `.env`. Trending, Top Rated, Popular, Upcoming, and poster cards activate automatically.

## Telegram BotFather Setup

1. Message `@BotFather` → `/newbot`.
2. Copy the issued token to `BOT_TOKEN`.
3. Add the bot as **Administrator** in your authorized source channel(s) and force-subscribe channel(s).
4. Find your numeric Telegram ID and set `OWNER_ID`.
5. Register channels inside Telegram using `/addchannel <channel_id> source` and `/setforce <channel_id>`.

## Docker Compose Deployment (VPS)

```bash
cp .env.example .env
# Configure environment variables
docker compose up -d --build
docker compose logs -f bot
curl http://127.0.0.1:8000/healthz
curl http://127.0.0.1:8000/readyz
```

## Koyeb Deployment

1. Push `raj_movie_bot/` to a private GitHub repository (verify `.env` is ignored).
2. In Koyeb, create a **Web Service** linked to your GitHub repo using the **Dockerfile** builder.
3. Set port `8000` and health check path `/healthz`.
4. Add environment variables from `.env.example` as encrypted Koyeb secrets.
5. Deploy and monitor logs until `Bot authenticated as @...` appears.

## Render Deployment

1. Push `raj_movie_bot/` to GitHub (includes ready-to-use `render.yaml`).
2. Create a **New Blueprint** or **Web Service (Docker)** on Render.
3. Supply `BOT_TOKEN`, `OWNER_ID`, `MONGO_URI`, `REDIS_URL`, and `TMDB_API_KEY` in the Environment tab.
4. Confirm health check path is `/healthz` and `PORT=8000`.

## Troubleshooting

- **`BOT_TOKEN is missing or malformed`**: Ensure no trailing spaces or quotes break the token format `123456:ABC...`.
- **`Failed to connect to MongoDB`**: Check Atlas Network Access IP allowlist and verify password URL encoding.
- **Force-subscribe not blocking users**: Confirm the bot is an **Admin** inside every force-sub channel and `/setforce <channel_id>` is enabled.
- **Bulk `/index` skips messages**: Telegram Bot API cannot enumerate deleted messages; set `LOG_CHANNEL_ID` to a private staging channel where the bot is Admin.
- **Readiness returns 503**: `/readyz` checks live MongoDB connectivity; verify `MONGO_URI` and container network routing.
