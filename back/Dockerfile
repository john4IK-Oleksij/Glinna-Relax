# Portable Production Dockerfile (Railway, Hetzner, OVH, any VPS)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir uv

COPY back/pyproject.toml back/uv.lock /app/back/
COPY front/static /app/front/static
COPY back /app/back

WORKDIR /app/back
RUN uv sync --frozen --no-dev

RUN useradd --create-home appuser && mkdir -p /app/media /app/back/staticfiles && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000
CMD ["sh", "-c", "uv run python manage.py migrate --noinput && uv run python manage.py collectstatic --noinput && uv run gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 2"]
