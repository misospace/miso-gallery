FROM python:3.15-slim

LABEL org.opencontainers.image.licenses="AGPL-3.0-only" \
      org.opencontainers.image.source="https://github.com/misospace/miso-gallery"

WORKDIR /app
COPY LICENSE NOTICE /usr/share/doc/miso-gallery/
COPY LICENSES/GPL-3.0.txt /usr/share/doc/miso-gallery/LICENSES/GPL-3.0.txt

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py auth.py security.py tag_store.py trash.py health.py thumbnails.py metadata.py oidc.py llm_api.py gallery_scan.py webhook_tasks.py ./
COPY templates/ templates/
COPY assets/ assets/
COPY entrypoint.sh .

# APP_VERSION is deliberately NOT set in the image: app.py's
# DEFAULT_APP_VERSION is the single release-managed version source
# (release-please keeps it in sync with pyproject.toml and
# .release-please-manifest.json), and health.py's /health endpoint falls back
# to it when the env is unset (issue #631). Pinning a version literal here
# would drift from the release on the next version bump.

# Create unprivileged user and ensure /data is writable.
# If the container needs to bind to a privileged port (<1024), a root-init
# wrapper is needed; the default PORT=5000 does not require this.
RUN groupadd -r appuser && \
    useradd -r -g appuser -u 10001 appuser && \
    mkdir -p /data && \
    chown -R appuser:appuser /data

EXPOSE 5000

# Worker count is controlled by WEB_CONCURRENCY env var.
# entrypoint.sh defaults to 2 workers when a Redis URL is configured
# (REDIS_URL / RATE_LIMIT_REDIS_URL) so cross-worker rate limiting is real.
# Without a Redis URL it defaults to 1 worker, because the in-memory rate
# limiter in security.py is NOT shared across workers and would otherwise
# silently multiply the effective request quota by WEB_CONCURRENCY,
# weakening brute-force and webhook protection (issue #419).
USER 10001
ENTRYPOINT ["/bin/sh", "/app/entrypoint.sh"]

# Health check against the read-only /health endpoint (issue #789).
# python:3.15-slim has no curl/wget, so probe with the stdlib; the app binds
# ${PORT:-5000} and /health answers 503 when storage is unhealthy, which
# urllib turns into a non-zero exit. Uses JSON (exec) form per DL3025; the
# Python code reads PORT at runtime via os.environ.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:'+(os.environ.get('PORT') or '5000')+'/health',timeout=4)"]
