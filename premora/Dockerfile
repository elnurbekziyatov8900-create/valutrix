# syntax=docker/dockerfile:1.7
# ---------- build stage: Mini App frontend ----------
FROM node:20-alpine AS webapp
WORKDIR /w
COPY webapp/package*.json ./
RUN npm ci
COPY webapp ./
RUN npm run build

# ---------- build stage: compile wheels ----------
FROM python:3.12-slim AS builder
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /build
COPY requirements.txt .
RUN pip wheel --wheel-dir /wheels -r requirements.txt

# ---------- runtime stage ----------
FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8080
WORKDIR /app

RUN groupadd --system premora && useradd --system --gid premora --home /app premora
COPY --from=builder /wheels /wheels
RUN pip install --no-index --find-links=/wheels /wheels/* && rm -rf /wheels

COPY alembic.ini ./
COPY migrations ./migrations
COPY app ./app
COPY --from=webapp /w/dist ./webapp/dist
COPY docker-entrypoint.sh ./
RUN chmod +x docker-entrypoint.sh && chown -R premora:premora /app
USER premora

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:${PORT}/health', timeout=4)"

ENTRYPOINT ["./docker-entrypoint.sh"]
CMD ["python", "-m", "app.main"]
