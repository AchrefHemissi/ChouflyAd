# chouflyAd backend: the API, FFmpeg and Arabic-capable fonts.
# Built from the repository root (docker-compose.yml) because it still serves the old frontend in web/.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DATA_DIR=/data \
    MEDIA_DIR=/media \
    FONT_PATH=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf \
    WEB_DIR=/app/web

RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY backend/requirements.txt .
RUN pip install -r requirements.txt

COPY backend/alembic.ini backend/run.py ./
COPY backend/assets ./assets
COPY backend/migrations ./migrations
COPY backend/app ./app
COPY web ./web

# Run as a normal user; /data and /media are volumes that must survive restarts.
RUN useradd --create-home --uid 1000 Sbou3i \
 && mkdir -p /data /media && chown -R Sbou3i /data /media
USER Sbou3i
VOLUME ["/data", "/media"]

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=4).status == 200 else 1)"

# One worker: background jobs and login throttling live in this process (see README, "Scaling").
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", \
     "--proxy-headers", "--forwarded-allow-ips", "*"]
