# AuthGuard API image: Python 3.12 with uv-managed dependencies.
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

WORKDIR /srv

# Dependencies first so source changes do not re-resolve the lockfile.
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy
COPY pyproject.toml uv.lock* ./
RUN uv sync --frozen --no-dev

COPY alembic.ini ./
COPY app ./app

ENV PATH="/srv/.venv/bin:$PATH"
EXPOSE 8000
# Render injects PORT; uvicorn binds 0.0.0.0 for the container.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
