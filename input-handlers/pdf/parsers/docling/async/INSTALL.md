# Installation

Setup guide for the PDF Pipeline API.

## Prerequisites

- **Docker** ≥ 24 with the Compose v2 plugin
- A running **vLLM** server hosting `lightonai/LightOnOCR-2-1B`, reachable from the host
- ~6 GB free disk for the built image (CPU torch + docling)

The service itself runs CPU-only. All heavy ML work happens in the external vLLM.

---

## 1. Clone & enter the directory

```bash
cd input-handlers/pdf/parsers/docling/async
```

## 2. Point the service at your vLLM

Edit `docker-compose.yml` and set `VLM_URL` to where your vLLM is listening:

```yaml
environment:
  VLM_URL: "http://host.docker.internal:8007/v1/chat/completions"
```

- **vLLM running on the host:** the default above works on Linux thanks to the
  `extra_hosts: host.docker.internal:host-gateway` mapping.
- **vLLM in another container on a user-defined Docker network:** set
  `VLM_URL` to `http://<vllm-container-name>:<vllm-internal-port>/v1/chat/completions`
  and attach this service to the same network (`networks:` block).
- **vLLM on a remote host:** use that host's IP/DNS name directly.

Verify before starting the service:

```bash
curl http://<vllm-host>:<port>/v1/models
```

## 3. Build & start

```bash
# Export host UID/GID so files written to ./outputs are owned by you.
# (Bash sets UID but doesn't export it.)
export UID GID=$(id -g)

docker compose up -d --build
```

First build pulls torch (CPU) + docling and takes a while. Subsequent builds are cached.

## 4. Verify

```bash
# Container should be healthy after ~20s
docker compose ps

# OpenAPI docs
curl -s http://localhost:8010/docs | head -n 1
```

Submit a test PDF:

```bash
curl -F user=test \
     -F file=@/path/to/sample.pdf \
     http://localhost:8010/api/convert
```

You should get back `{"task_id": "...", "status": "pending", ...}`. Poll with
`GET /api/poll/<task_id>` until `status == "done"`, then fetch artifacts from
`/api/results/<task_id>/{markdown,tree,images}`. See [README.md](README.md) for
the full API.

---

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `VLM_URL` | `http://host.docker.internal:8007/v1/chat/completions` | vLLM chat completions endpoint. |
| `TASKS_DB_PATH` | `/data/tasks.db` | SQLite task store (kept on the `pdf-pipeline-db` named volume). |
| `UID` / `GID` | host user | UID:GID the container runs as; controls ownership of `./outputs`. |

Host port can be changed in `docker-compose.yml` (`"8010:8000"` → pick any free host port).

---

## Persistence

| Path in container | Mount | Notes |
|---|---|---|
| `/app/outputs` | bind mount → `./outputs` | Per-task artifacts (markdown, tree, figures). |
| `/data` | named volume `pdf-pipeline-db` | SQLite task DB. Survives `compose down`. |

Both must persist across restarts; deleting either loses task history or artifacts.

---

## Common operations

```bash
# Tail logs
docker compose logs -f pdf-pipeline

# Restart after editing source under server/ (rebuild needed; code is COPYed in)
docker compose up -d --build

# Restart after editing only docker-compose.yml / env
docker compose up -d --force-recreate

# Stop, keep volumes
docker compose down

# Stop and wipe the task DB (artifacts on the bind mount survive)
docker compose down -v
```

---

## Troubleshooting

**`Connection refused` to vLLM in logs.**
Inside the container, `localhost` is the container — not the host. Use
`host.docker.internal` (Linux: requires the `extra_hosts` entry already in
`docker-compose.yml`) or attach to the same Docker network as the vLLM container.

**`PermissionError: 'outputs/<user>'`.**
The bind-mounted `./outputs` directory is owned by a different UID than the one
the container runs as. Either:

```bash
sudo chown -R "$(id -u):$(id -g)" outputs
```

or remove `./outputs` and let compose recreate it under your UID.

**`KeyError: 'getpwuid(): uid not found'` on startup.**
The container is running as a UID with no `/etc/passwd` entry and `USER` env
var got unset. The Dockerfile already sets `USER=app` and `HOME=/tmp` to avoid
this — make sure you haven't overridden them.

**`ImportError` from `docling` / `transformers` on startup.**
Don't pin `docling` and `docling-slim` to mismatched versions in
`requirements.txt`. Pick one (`docling` is the full package).

---

## Bare-metal install (no Docker)

If you really need to skip Docker:

```bash
python3.12 -m venv .venv
source .venv/bin/activate

pip install uv
uv pip install -r requirements.txt --torch-backend=cpu

export VLM_URL="http://localhost:8007/v1/chat/completions"
uvicorn server.main:app --host 0.0.0.0 --port 8000
```

System packages required: `libgl1`, `libglib2.0-0`, `libgomp1`, `git`.
