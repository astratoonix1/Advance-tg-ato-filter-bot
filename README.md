# Raj Movie Bot — Ultimate Pro Max Edition

> **Creator & Developer:** Raj Dev ([@raj_dev_01](https://t.me/raj_dev_01))
>
> **License & Attribution:** See [`LICENSE`](./LICENSE). Original creator attribution headers and license notice must be preserved across forks and deployments.

This GitHub repository is ready for **direct deployment** on **Koyeb**, **Render**, **Docker Compose**, and **VPS** — all deployment files (`Dockerfile`, `docker-compose.yml`, `render.yaml`, `koyeb.yaml`, `requirements.txt`, `Procfile`, `runtime.txt`, `.env.example`) are placed right at the repository root, and the full modular Python bot lives inside [`raj_movie_bot/`](./raj_movie_bot/).

## Quick Deploy (Direct from GitHub)

### Koyeb
1. Create a new **Web Service** linked to this GitHub repository.
2. Choose **Docker** — Koyeb automatically uses the root [`Dockerfile`](./Dockerfile).
3. Set port `8000` and health check path `/healthz`.
4. Add secrets: `BOT_TOKEN`, `OWNER_ID`, `MONGO_URI`, optional `REDIS_URL`, `TMDB_API_KEY`.

### Render
1. Choose **New → Blueprint** and connect this GitHub repo (uses [`render.yaml`](./render.yaml)).
2. Supply `BOT_TOKEN`, `OWNER_ID`, `MONGO_URI`, `REDIS_URL`, and `TMDB_API_KEY`.

### Docker Compose (VPS / Local)
```bash
cp .env.example .env
# Fill in your credentials in .env
docker compose up -d --build
docker compose logs -f bot
curl http://127.0.0.1:8000/healthz
```

### Run Bot Locally (Python 3.12+)
```bash
pip install -r requirements.txt
cp .env.example .env
python raj_movie_bot/bot.py
```

### Run Automated Tests
```bash
cd raj_movie_bot
python3 -m unittest discover -s tests -v
```

### Web Source Studio & Bot Simulator
```bash
npm install
npm run dev
```

See [`raj_movie_bot/README.md`](./raj_movie_bot/README.md) for full MongoDB Atlas, Redis, TMDB API, BotFather, and troubleshooting documentation.
