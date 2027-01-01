# Creator / Credit: Raj (@raj_dev_01) — https://t.me/raj_dev_01
# Root Dockerfile for direct GitHub -> Koyeb / Render / Docker deployment.
FROM golang:1.24-alpine AS go-builder
RUN apk add --no-cache git ca-certificates
WORKDIR /src
COPY raj_movie_bot/stream_server/go.mod raj_movie_bot/stream_server/main.go raj_movie_bot/stream_server/index.html ./
RUN go mod tidy && CGO_ENABLED=0 GOOS=linux go build -trimpath -ldflags="-w -s" -o /out/raj . && test -s /out/raj

FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends gcc && rm -rf /var/lib/apt/lists/*
COPY raj_movie_bot/requirements.txt ./requirements.txt
RUN pip wheel --no-cache-dir --wheel-dir /wheels -r requirements.txt

FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000

RUN useradd --create-home --shell /bin/bash botuser
WORKDIR /app

COPY --from=builder /wheels /wheels
COPY raj_movie_bot/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --no-index --find-links=/wheels -r requirements.txt && rm -rf /wheels

COPY --chown=botuser:botuser raj_movie_bot/ ./
RUN mkdir -p /app/stream_server /app/backups && chown -R botuser:botuser /app/stream_server /app/backups
COPY --from=go-builder --chown=botuser:botuser /out/raj /app/stream_server/raj
RUN chmod 755 /app/stream_server/raj && test -x /app/stream_server/raj

USER botuser
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.getenv(\"PORT\",\"8000\")}/healthz', timeout=4)"

CMD ["python", "bot.py"]
