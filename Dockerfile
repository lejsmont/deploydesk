FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

RUN groupadd --system app \
    && useradd --system --gid app --home-dir /app --shell /usr/sbin/nologin app

WORKDIR /app

COPY pyproject.toml uv.lock ./
COPY src ./src
COPY data ./data

# why: Install uv in a temporary environment so the runtime image doesn't ship it.
# Keep installed packages outside /app so the server user cannot rewrite them.
RUN uv_version="$(python -c 'import tomllib; print(next(p["version"] for p in tomllib.load(open("uv.lock", "rb"))["package"] if p["name"] == "uv"))')" \
    && python -m venv /tmp/uv-bootstrap \
    && /tmp/uv-bootstrap/bin/python -m pip install --no-cache-dir --no-deps "uv==$uv_version" \
    && UV_PROJECT_ENVIRONMENT=/opt/venv /tmp/uv-bootstrap/bin/python -m uv sync --locked --no-editable --no-python-downloads --no-cache \
    && rm -rf /tmp/uv-bootstrap \
    && chown -R app:app /app

ENV PATH="/opt/venv/bin:$PATH"

USER app

ENV EMBEDDINGS=local \
    EMBEDDING_MODEL_CACHE=/app/.fastembed

# why: Fetch the model once while building, so a cold start never waits on a download.
RUN python -c "from deploydesk.embeddings import configured_embedder; configured_embedder(allow_model_download=True)"

RUN python -c "from deploydesk.ingest import ingest_corpus; ingest_corpus()"

EXPOSE 8080

CMD ["sh", "-c", "uvicorn deploydesk.app:app --host 0.0.0.0 --port ${PORT:-8080}"]
