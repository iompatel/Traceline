FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml requirements.lock README.md alembic.ini ./
COPY app ./app
COPY migrations ./migrations

RUN pip install --requirement requirements.lock \
    && pip install --no-deps .
RUN python -m spacy download en_core_web_sm

RUN groupadd --system traceline \
    && useradd --system --gid traceline --home-dir /app traceline \
    && mkdir -p /app/storage/evidence /app/storage/exports \
    && chown -R traceline:traceline /app/storage

USER traceline

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && python -m app.db.seed && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-server-header"]
