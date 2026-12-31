<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:22e4ff,50:9b6bff,100:ff4fc3&height=200&section=header&text=Raj%20Movie%20Bot&fontSize=52&fontColor=ffffff&desc=Ultimate%20Pro%20Max%20Edition&descAlignY=62" width="100%" alt="Raj Movie Bot, Ultimate Pro Max Edition">

### ✦ Crafted by Raj Dev · @raj_dev_01 · AstraToonix ✦

<a href="https://astratoonix1.github.io/work-book-s-t/"><img src="https://img.shields.io/badge/🚀_OPEN_SETUP_GUIDE-Click_Here-7c3aed?style=for-the-badge" height="48" alt="Open Setup Guide"></a>

<a href="https://t.me/raj_dev_01"><img src="https://img.shields.io/badge/Telegram-@raj__dev__01-26A5E4?style=for-the-badge&logo=telegram&logoColor=white" alt="Telegram @raj_dev_01"></a>
<a href="https://youtube.com/@AstraToonix"><img src="https://img.shields.io/badge/YouTube-@AstraToonix-FF0000?style=for-the-badge&logo=youtube&logoColor=white" alt="YouTube @AstraToonix"></a>

<img src="https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white" alt="Python 3.12+">
<img src="https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker&logoColor=white" alt="Docker ready">
<img src="https://img.shields.io/badge/Deploy-Koyeb_·_Render_·_VPS-9b6bff" alt="Koyeb, Render, VPS">

</div>

---

## 📖 Bot Guide

| Kaam | Kaise karein |
|---|---|
| 🔎 Movie search | `/search Movie Name` ya seedha naam type karein |
| 🔥 Popular movies | `/top` |
| 📨 Movie request | Request feature se admin tak bhejein |
| 🌐 Language | English, Hindi, Bengali, Assamese |
| 🎁 Invite & Earn | +2 credits |
| 📅 Daily Bonus | 7-day streak par +2 |
| 🎟 Redeem Code | Code daal kar credits lein |

## ⚡ Setup: 4 Steps

1. **Fork** karein is repository ko.
2. **Credentials** banayein (neeche table).
3. **Deploy** karein Koyeb, Render ya Docker par.
4. **Test** karein: bot ko `/start` bhejein aur logs dekhein.

### 🔑 Credentials

| Variable | Kahan se milega |
|---|---|
| `BOT_TOKEN` | Telegram par @BotFather |
| `OWNER_ID` | @userinfobot |
| `MONGO_URI` | MongoDB Atlas |
| `REDIS_URL` *(optional)* | Upstash ya Redis Cloud |
| `TMDB_API_KEY` | TMDB → Settings → API |

Baaki variables `.env.example` mein dekhein.

> [!WARNING]
> Token aur passwords kabhi GitHub par commit na karein.

## 🚀 Deploy

<details>
<summary><b>Koyeb</b></summary>

1. Is GitHub repository se linked **Web Service** banayein.
2. **Docker** chunein. Koyeb root ka [`Dockerfile`](./Dockerfile) use karta hai.
3. Port `8000` aur health check path `/healthz` set karein.
4. Secrets add karein: `BOT_TOKEN`, `OWNER_ID`, `MONGO_URI`, optional `REDIS_URL`, `TMDB_API_KEY`.

</details>

<details>
<summary><b>Render</b></summary>

1. **New → Blueprint** chunein aur repo connect karein ([`render.yaml`](./render.yaml) use hoga).
2. `BOT_TOKEN`, `OWNER_ID`, `MONGO_URI`, `REDIS_URL` aur `TMDB_API_KEY` bharein.

</details>

<details>
<summary><b>Docker Compose (VPS / Local)</b></summary>

```bash
cp .env.example .env
# .env mein apni credentials bharein
docker compose up -d --build
docker compose logs -f bot
curl http://127.0.0.1:8000/healthz
```

</details>

<details>
<summary><b>Local (Python 3.12+)</b></summary>

```bash
pip install -r requirements.txt
cp .env.example .env
python raj_movie_bot/bot.py
```

</details>

## 🧪 Tests

```bash
cd raj_movie_bot
python3 -m unittest discover -s tests -v
```

## 🖥️ Web Source Studio & Bot Simulator

```bash
npm install
npm run dev
```

## 📚 Full Documentation

MongoDB Atlas, Redis, TMDB, BotFather aur troubleshooting: [`raj_movie_bot/README.md`](./raj_movie_bot/README.md)

## 📜 License & Attribution

**Creator & Developer:** Raj Dev ([@raj_dev_01](https://t.me/raj_dev_01))

[`LICENSE`](./LICENSE) dekhein. Forks aur deployments mein original creator attribution headers aur license notice rakhna zaroori hai.

<div align="center">

**© 2027 Raj Dev · AstraToonix** · Educational Purpose

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:ff4fc3,50:9b6bff,100:22e4ff&height=110&section=footer" width="100%" alt="">

</div>
