# syntax=docker/dockerfile:1

# Serving image for CABAL — Reabasto Inteligente (por Soberana IA): Vue frontend +
# FastAPI in one container (M9). nginx serves the compiled SPA at `/` and proxies
# `/api/` (plus the legacy root endpoints) to uvicorn on localhost:8000, so a single
# `docker run -p 8080:8080` brings up the whole product.
#
# The model is trained offline (`make train`) and its artifacts are committed
# to the repository; nothing trains at build time.

# ---------------------------------------------------------------------------
# Frontend builder: compile the Vue 3 + Vuetify app into static assets.
# ---------------------------------------------------------------------------
FROM node:22-alpine AS frontend-builder

WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
RUN npm run build

# ---------------------------------------------------------------------------
# Backend builder: resolve and build the Python wheel once.
# ---------------------------------------------------------------------------
FROM python:3.12-slim AS builder

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /build
# Only the build inputs are copied so the wheel layer is invalidated by
# packaging/source changes, never by data, artifacts or docs.
COPY pyproject.toml README.md ./
COPY src ./src
RUN python -m pip wheel --wheel-dir /wheels .

# ---------------------------------------------------------------------------
# Runtime: slim, non-root image with nginx + uvicorn and the committed
# dataset/model artifacts.
# ---------------------------------------------------------------------------
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    MLFC_ENV=production \
    PYTHONPATH=/app

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends nginx \
    && rm -rf /var/lib/apt/lists/*

# Dependencies plus the project wheel, installed fully offline from the builder.
COPY --from=builder /wheels /wheels
RUN python -m pip install --no-index --find-links=/wheels cabal-reabasto-inteligente \
    && rm -rf /wheels

# Dedicated unprivileged account; nothing in /app is written at runtime
# except tenant ingests under /app/data/tenants.
RUN groupadd --gid 10001 appuser \
    && useradd --uid 10001 --gid appuser --create-home --shell /usr/sbin/nologin appuser

# The dataset and artifacts are committed deliverables (synthetic data only).
COPY --chown=appuser:appuser data ./data
COPY --chown=appuser:appuser artifacts ./artifacts
# Kept next to the installed package so src.config.PROJECT_ROOT resolves to /app.
COPY --chown=appuser:appuser src ./src
COPY --chown=appuser:appuser README.md ./

# Frontend static assets served by nginx, plus its config and the entrypoint
# that starts uvicorn behind nginx (both writable under /tmp for non-root).
COPY --from=frontend-builder --chown=appuser:appuser /frontend/dist /usr/share/nginx/html
COPY --chown=appuser:appuser docker/nginx.conf.template /etc/nginx/nginx.conf.template
COPY --chown=appuser:appuser docker/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

USER appuser

EXPOSE 8080

# Liveness only: nginx proxies /health to the API; no model or key needed.
HEALTHCHECK --interval=30s --timeout=5s --start-period=25s --retries=3 \
    CMD python -c "import os, sys, urllib.request; port = os.environ.get('PORT', '8080'); sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:' + port + '/health', timeout=3).status == 200 else 1)"

ENTRYPOINT ["/entrypoint.sh"]
