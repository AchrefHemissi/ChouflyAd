# chouflyAd backend: the API, FFmpeg and Arabic-capable fonts. Built from this folder (docker-compose.yml).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DATA_DIR=/data \
    MEDIA_DIR=/media \
    FONT_PATH=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf

RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY alembic.ini run.py ./
COPY assets ./assets
COPY migrations ./migrations
COPY app ./app

# Run as a normal user; /data and /media are volumes that must survive restarts.
RUN useradd --create-home --uid 1000 sbou3i \
 && mkdir -p /data /media && chown -R sbou3i /data /media
USER sbou3i
VOLUME ["/data", "/media"]

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=4).status == 200 else 1)"

# One worker: background jobs and the rate limits live in this process (see docs/deployment.md, "Scaling later").
# --proxy-headers: the visitor's address comes from X-Forwarded-For, but only when the request comes from
# FORWARDED_ALLOW_IPS: nginx's fixed address in docker-compose.yml, nobody else (never "*": anyone could choose
# their address). --limit-concurrency: past 200 requests at once, answer "busy" (503) instead of slowing for all.
ENV FORWARDED_ALLOW_IPS=127.0.0.1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", \
     "--proxy-headers", "--limit-concurrency", "200"]
