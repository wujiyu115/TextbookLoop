# 与 StreamCap 当前架构一致：Node 构建 React SPA，Python/FastAPI 托管构建产物。
FROM node:20-slim AS frontend-build
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build

FROM node:24-bookworm-slim AS pi-build
WORKDIR /app/pi-agent
COPY pi-agent/package*.json ./
RUN npm ci --omit=dev
COPY pi-agent/ ./

FROM python:3.12-slim-bookworm AS runtime
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    TZ=Asia/Shanghai \
    HOST=0.0.0.0 \
    PORT=8080 \
    HOME=/data \
    TCHMATERIAL_DATA_DIR=/data \
    TCHMATERIAL_FRONTEND_DIR=/app/frontend/dist \
    TCHMATERIAL_PI_AGENT_DIR=/app/pi-agent
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 libstdc++6 \
    && rm -rf /var/lib/apt/lists/*
COPY requirements-web.txt ./
RUN pip install --no-cache-dir -r requirements-web.txt
COPY src/ ./src/
COPY pyproject.toml README.md LICENSE ./
COPY licenses/ ./licenses/
RUN pip install --no-cache-dir --no-deps .
COPY --from=frontend-build /frontend/dist ./frontend/dist
COPY --from=pi-build /usr/local/bin/node /usr/local/bin/node
COPY --from=pi-build /app/pi-agent ./pi-agent
RUN node --version
COPY docker/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh && mkdir -p /data/downloads
EXPOSE 8080
VOLUME ["/data"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.getenv('PORT', '8080') + '/api/health', timeout=4)" || exit 1
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["python", "-m", "tchmaterial_parser.web"]
