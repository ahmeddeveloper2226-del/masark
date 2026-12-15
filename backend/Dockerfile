# The parent / teacher web dashboard (../dashboard), built here so the server never needs Node.
# "dashboard-src" is an extra build context given by docker-compose.yml.
FROM node:24-alpine AS dashboard
WORKDIR /web
COPY --from=dashboard-src package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY --from=dashboard-src . .
RUN npm run build

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# No browser / scraping dependencies any more: the image is small and starts fast.
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY scripts ./scripts
COPY --from=dashboard /web/dist ./dashboard

# /app/uploads holds the community's photos and PDFs (a named volume, so they survive rebuilds)
RUN useradd --create-home --shell /bin/bash masark && mkdir -p /app/uploads && chown -R masark:masark /app
USER masark

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s \
  CMD curl -f http://localhost:${PORT:-8000}/health || exit 1

# One worker: the reminder scheduler runs inside the process (several workers would
# each run it; the per-day claim prevents duplicates, but one worker is simpler).
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
