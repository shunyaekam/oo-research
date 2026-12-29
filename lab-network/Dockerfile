# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TOORUS_DATA_DIR=/data
WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends gosu \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 toorus \
    && useradd --uid 10001 --gid 10001 --no-create-home toorus \
    && install -d -m 0700 -o toorus -g toorus /data \
    && pip install --no-cache-dir 'mcp==1.30.0' 'httpx>=0.27,<1' 'jsonschema>=4.20,<5' 'Pillow>=11,<14' 'cryptography>=44' 'uvicorn>=0.30' 'starlette>=0.40' 'boto3>=1.34,<2' 'websockets>=14,<16'

# Use the repository root as build context. Include only the server and its source data.
COPY lab-network/engine/ /app/lab-network/engine/
COPY lab-network/exchange/ /app/lab-network/exchange/
COPY lab-network/registry/ /app/lab-network/registry/
COPY lab-network/evidence/ /app/lab-network/evidence/
COPY lab-network/*.py /app/lab-network/
COPY toorus/install.sh toorus/start.txt toorus/llms.txt toorus/SKILL.md /app/toorus/
COPY toorus/skills/ /app/toorus/skills/
RUN chmod -R a+rX /app/lab-network /app/toorus

# Set container-specific listening defaults.
COPY <<'PY' /app/toorus_web.py
from os import environ

from engine.browser import BrowserPolicy
from engine.server import serve

if __name__ == "__main__":
    environ["TOORUS_HOST"] = "0.0.0.0"
    environ["TOORUS_PORT"] = environ.get("PORT") or "8080"
    serve()
PY

COPY <<'SH' /usr/local/bin/toorus-entrypoint
#!/bin/sh
set -eu
# Fly.io and Railway mount fresh volumes as root. Give the service user the mount.
if [ "$(id -u)" = "0" ]; then
    install -d -m 0700 -o toorus -g toorus "$TOORUS_DATA_DIR"
    exec gosu toorus "$@"
fi
exec "$@"
SH
RUN chmod 0755 /usr/local/bin/toorus-entrypoint
ENV PYTHONPATH=/app/lab-network
WORKDIR /app/lab-network
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + (os.getenv('PORT') or '8080') + '/health', timeout=3).close()"]
ENTRYPOINT ["/usr/local/bin/toorus-entrypoint"]
CMD ["python", "/app/toorus_web.py"]
