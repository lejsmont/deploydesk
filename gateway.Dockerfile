FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

RUN groupadd --system app \
    && useradd --system --gid app --home-dir /app --shell /usr/sbin/nologin app

WORKDIR /app
COPY pyproject.toml uv.lock ./

# why: Keep uv out of the running image and leave installed packages owned by root.
RUN uv_version="$(python -c 'import tomllib; print(next(p["version"] for p in tomllib.load(open("uv.lock", "rb"))["package"] if p["name"] == "uv"))')" \
    && python -m venv /tmp/uv-bootstrap \
    && /tmp/uv-bootstrap/bin/python -m pip install --no-cache-dir --no-deps "uv==$uv_version" \
    && UV_PROJECT_ENVIRONMENT=/opt/venv /tmp/uv-bootstrap/bin/python -m uv sync --locked --only-group gateway --no-install-project --no-python-downloads --no-cache \
    && rm -rf /tmp/uv-bootstrap

COPY src/deploydesk_gateway ./src/deploydesk_gateway
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONPATH=/app/src

USER app
EXPOSE 8080

# why: An access log would write a code from a refused query string.
CMD ["sh", "-c", "exec uvicorn deploydesk_gateway.app:app --host 0.0.0.0 --port ${PORT:-8080} --no-access-log"]
