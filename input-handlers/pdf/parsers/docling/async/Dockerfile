# syntax=docker/dockerfile:1.7

# ─── Stage 1: build a self-contained virtualenv with uv ───────────────────────
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

# git is needed because requirements.txt has a git+https dep (tree-parser).
# build-essential is a safety net for any sdist that needs to compile.
RUN apt-get update && apt-get install -y --no-install-recommends \
        git \
        build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install uv (small static binary). Need >= 0.5.14 for --torch-backend.
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/

WORKDIR /app

# Create the venv first so it can be cache-mounted across builds
RUN uv venv /opt/venv
ENV VIRTUAL_ENV=/opt/venv \
    PATH="/opt/venv/bin:$PATH"

# Install deps. --torch-backend=cpu mirrors the command you ran locally.
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/uv \
    uv pip install -r requirements.txt --torch-backend=cpu


# ─── Stage 2: minimal runtime image ───────────────────────────────────────────
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VIRTUAL_ENV=/opt/venv \
    PATH="/opt/venv/bin:$PATH" \
    TASKS_DB_PATH=/data/tasks.db \
    HOME=/tmp \
    USER=app \
    HF_HOME=/tmp/huggingface \
    TORCHINDUCTOR_CACHE_DIR=/tmp/torchinductor

# Runtime libs needed by opencv-python / rapidocr / pillow.
# libgomp1 is pulled in by torch/numpy.
RUN apt-get update && apt-get install -y --no-install-recommends \
        libgl1 \
        libglib2.0-0 \
        libgomp1 \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Bring the pre-built venv across, no compilers in the final image.
COPY --from=builder /opt/venv /opt/venv

WORKDIR /app

# App code
COPY server/ ./server/

# Persistent volume mount points (outputs + sqlite db).
# World-writable so the container can run as any host UID via
# `user: "${UID}:${GID}"` in compose (or `docker run --user`).
RUN mkdir -p /app/outputs /data && chmod -R 0777 /app/outputs /data
VOLUME ["/app/outputs", "/data"]

EXPOSE 8000

# Sanity check — fails the container if the API isn't responding.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request,sys; \
sys.exit(0) if urllib.request.urlopen('http://127.0.0.1:8000/docs', timeout=3).status==200 else sys.exit(1)"

# 1 uvicorn worker is correct: the in-process ThreadPoolExecutor + SQLite
# store assume a single process. Scale horizontally with multiple containers
# (each with its own tasks.db) if you need more throughput.
CMD ["uvicorn", "server.main:app", \
     "--host", "0.0.0.0", "--port", "8000", \
     "--workers", "1"]
