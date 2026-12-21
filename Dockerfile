# syntax=docker/dockerfile:1.7
# Multi-stage: Node only builds the stylesheet; the runtime image is Python only and has no database driver.

FROM node:22.22-bookworm-slim AS assets
WORKDIR /build
COPY package.json package-lock.json ./
# Optional deps must stay: Tailwind 4 loads its native lightningcss binary from an optional package.
RUN npm ci --ignore-scripts
COPY frontend ./frontend
COPY templates ./templates
COPY apps ./apps
COPY static ./static
RUN npm run build

FROM python:3.13.16-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH=/opt/venv/bin:$PATH
COPY --from=ghcr.io/astral-sh/uv:0.12.23 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY . .
COPY --from=assets /build/static/dist ./static/dist
RUN DJANGO_SETTINGS_MODULE=config.settings.production \
    DJANGO_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(64))')" \
    DJANGO_ALLOWED_HOSTS=build \
    python manage.py collectstatic --noinput
RUN useradd --system --uid 10001 --home /app sadra && chown -R sadra /app
USER sadra
EXPOSE 8001
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8001/health/live', timeout=2).status == 200 else 1)"
# 4 workers: the BFF is I/O-bound (each page fans out to several core API calls); ~55 MB RSS/worker.
# See ../SadraAko_main/audit/LOAD_TEST_REPORT.md.
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8001", "--workers", "4", "--timeout", "30", "--access-logfile", "-"]
