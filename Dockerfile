FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

RUN groupadd --system app \
    && useradd --system --gid app --home-dir /app --shell /usr/sbin/nologin app

WORKDIR /app

COPY pyproject.toml ./
COPY src ./src
COPY data ./data

RUN python -m pip install --upgrade pip \
    && python -m pip install --no-cache-dir . \
    && chown -R app:app /app

USER app

RUN python -c "from deploydesk.ingest import ingest_corpus; ingest_corpus()"

EXPOSE 8080

CMD ["sh", "-c", "uvicorn deploydesk.app:app --host 0.0.0.0 --port ${PORT:-8080}"]
