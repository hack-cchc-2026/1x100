FROM node:22-slim AS frontend-builder

WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
RUN npm run build

FROM python:3.12-slim AS py-builder

ENV PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements-core.txt ./
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --upgrade pip \
    && /opt/venv/bin/pip install -r requirements-core.txt

FROM python:3.12-slim AS runner

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    AGUILA_DB_PATH=/app/data/aguila_v2.db \
    AGUILA_EVIDENCE_DIR=/app/data/evidence \
    AGUILA_FRONTEND_DIST=/app/frontend/dist \
    AZURE_CONFIG_DIR=/home/aguila/.azure

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl gnupg \
    && curl -fsSL https://aka.ms/InstallAzureCLIDeb -o /tmp/install-azure-cli.sh \
    && bash /tmp/install-azure-cli.sh \
    && rm -f /tmp/install-azure-cli.sh \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --shell /bin/sh aguila
WORKDIR /app

COPY --from=py-builder /opt/venv /opt/venv
COPY --from=frontend-builder /frontend/dist ./frontend/dist
COPY aguila ./aguila
COPY config ./config
COPY data/fixtures ./data/fixtures
COPY supabase/migrations ./supabase/migrations

RUN mkdir -p /app/data/evidence /home/aguila/.azure \
    && chown -R aguila:aguila /app /home/aguila/.azure \
    && chmod 700 /home/aguila/.azure
USER aguila

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.getenv(\"PORT\",\"8000\")}/api/v1/health')" || exit 1

CMD ["sh", "-c", "exec uvicorn aguila.backend.app:create_app --factory --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
