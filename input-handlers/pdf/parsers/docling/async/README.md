# PDF Pipeline API

Asynchronous PDF → Markdown / Tree / Figures service backed by a VLM (LightOnOCR-3-4B served by vLLM).

Submit a PDF, receive a `task_id`, then poll for status and download artifacts when the task reaches `done`.

---

## Prerequisite: serve LightOnOCR with vLLM

For Intel XPU, follow the [vLLM v0.34.0 source build and launch instructions](../sync/README.md#intel-xpu-build-vllm-from-source).

The pipeline does not bundle the model — it calls an OpenAI-compatible
`/v1/chat/completions` endpoint serving `lightonai/LightOnOCR-3-4B`. Bring
the model up before starting the pipeline.

### 1. Pull the vLLM CPU image

Pull the latest vLLM CPU image from ECR and tag it locally:

```bash
docker pull public.ecr.aws/q9t5s3a7/vllm-cpu-release-repo:latest
docker tag public.ecr.aws/q9t5s3a7/vllm-cpu-release-repo:latest vllm-cpu-env
```

### 2. Start the vLLM Server

```bash
docker run -d --rm -p 8000:8000 \
    --name vllm-lightonocr-3-4b \
    --security-opt seccomp=unconfined \
    --cap-add SYS_NICE \
    --shm-size=8g \
    -e VLLM_CPU_KVCACHE_SPACE=40 \
    -e VLLM_CPU_OMP_THREADS_BIND="0-31|32-63" \
    -e VLLM_ENGINE_ITERATION_TIMEOUT_S=600 \
    -e VLLM_ALLOW_LONG_MAX_MODEL_LEN=1 \
    -e LD_PRELOAD="/usr/lib/x86_64-linux-gnu/libtcmalloc_minimal.so.4:/opt/venv/lib/libiomp5.so:${LD_PRELOAD}" \
    vllm-cpu-env \
    lightonai/LightOnOCR-3-4B \
    --host 0.0.0.0 \
    --port 8000 \
    --limit-mm-per-prompt '{"image": 1}' \
    --mm-processor-cache-gb 0 \
    --enable-prefix-caching \
    -tp 2
```

### 3. Point the pipeline at it

The pipeline reads the endpoint from the `VLM_URL` environment variable
(default `http://localhost:8007/v1/chat/completions`). With the server
above listening on port 8000, set it accordingly:

- **Docker Compose:** in `docker-compose.yml`, set
  `VLM_URL: "http://host.docker.internal:8000/v1/chat/completions"`
- **Kubernetes:** in `manifests/configmap.yaml`, set `VLM_URL` to the
  in-cluster endpoint (see [Kubernetes deployment](#kubernetes-deployment))

Verify the model is up before submitting PDFs:

```bash
curl -s http://localhost:8000/v1/models | jq
# → should list "lightonai/LightOnOCR-3-4B"
```

---

## Run the async API with Python (no Docker)

From the IIL-Benchmarking repository root:

```bash
cd AIComps/input-handlers/pdf/parsers/docling/async
```

With `uv` and Git installed, create a Python 3.12 environment. The requirements fetch [tree-parser](https://github.com/navchetna/tree-parser) at a pinned commit and install Docling `2.156.x` for `lightonocr_markdown`. No local parser checkout is needed.

```bash
uv venv --python 3.12 .venv
source .venv/bin/activate
uv pip install -r requirements.txt --torch-backend=cpu
```

Start the API in the foreground. `VLM_URL` points to the **model server**; port `8001` is for the **PDF API**. Keep one Uvicorn worker because the task executor and SQLite store assume a single process.

```bash
export VLM_URL=http://localhost:8000/v1/chat/completions
export TASKS_DB_PATH="$PWD/tasks.db"
export OUTPUTS_ROOT="$PWD/outputs"
python -m uvicorn server.main:app --host 127.0.0.1 --port 8001 --workers 1
```

Open <http://127.0.0.1:8001/docs>, or submit a PDF from another terminal and poll using the returned `task_id`:

```bash
curl -fsS -F "user=$USER" -F 'file=@/path/to/document.pdf' http://localhost:8001/api/convert
curl -fsS http://localhost:8001/api/poll/REPLACE_WITH_TASK_ID
```

## Docker Compose: bind-mount permissions

The container writes artifacts to `./outputs` on the host. To avoid
`PermissionError: [Errno 13] Permission denied: 'outputs/<user>'`, the
container must run as **your** UID/GID and `./outputs` must be owned by
that same user.

Bash does not export `UID` by default, so set both explicitly before
`docker compose up`:

```bash
cd input-handlers/pdf/parsers/docling/async

# Make sure outputs/ is owned by you (fixes a pre-existing root-owned dir)
mkdir -p outputs
sudo chown -R "$(id -u):$(id -g)" outputs

# Export UID/GID for docker-compose substitution
export UID GID=$(id -g)

docker compose up -d --force-recreate
```

> **If you need `sudo` to run docker:** `sudo` strips your environment, so
> `${UID:-1000}` falls back to the default `1000` and the container ends up
> running as the wrong user. Pass the values through explicitly:
>
> ```bash
> sudo -E UID="$(id -u)" GID="$(id -g)" docker compose up -d --force-recreate
> ```
>
> The long-term fix is to add your user to the `docker` group
> (`sudo usermod -aG docker $USER`, then log out/in) so you don't need
> `sudo` for docker at all.

Verify the container is running as you:

```bash
docker inspect pdf-pipeline --format '{{.Config.User}}'
# → should print "<your-uid>:<your-gid>" (matching `id -u`:`id -g`)
```

### Already started the container as the wrong user?

If a previous `docker compose up` ran as the default `1000:1000`, both the
bind-mounted `./outputs` directory **and** the named volume backing
`/data/tasks.db` may now be owned by UID 1000. Symptoms:

- `PermissionError: [Errno 13] Permission denied: 'outputs/<user>'`
- `sqlite3.OperationalError: attempt to write a readonly database`

Re-own both before restarting (keeps task history and artifacts):

```bash
# Fix the bind mount
sudo chown -R "$(id -u):$(id -g)" outputs

# Fix the named volume holding the SQLite task DB
sudo docker compose down
sudo docker run --rm -v pdf-pipeline-db:/data alpine \
    chown -R "$(id -u):$(id -g)" /data

# Restart with the correct UID/GID
sudo -E UID="$(id -u)" GID="$(id -g)" docker compose up -d
```

Or, if you don't care about task history, wipe the volume entirely
(`./outputs` artifacts are not affected):

```bash
sudo docker compose down -v
sudo -E UID="$(id -u)" GID="$(id -g)" docker compose up -d
```

See [INSTALL.md](INSTALL.md) for the full setup guide.

---

## Quick start

```bash
# 1. Submit a PDF
curl -F user=<user> \
     -F file=@/path/to/document.pdf \
     http://134.191.217.242:8069/parse-pdf-v1/api/convert
# → {"task_id":"<uuid>","status":"pending", ...}

# 2. Poll status
curl http://134.191.217.242:8069/parse-pdf-v1/api/poll/7517e618-fd51-4915-a78f-3c7abe80f538

# 3. When status == "done", download what you need
curl -OJ http://134.191.217.242:8069/parse-pdf-v1/api/results/<task_id>/markdown   # → <stem>.md
curl -OJ http://134.191.217.242:8069/parse-pdf-v1/api/results/<task_id>/tree       # → <stem>_output_tree.json
curl -s  http://134.191.217.242:8069/parse-pdf-v1/api/results/<task_id>/images | jq
```

The bundled client `fetch_task_result.py` polls and saves the markdown + PDF in one shot:

```bash
python fetch_task_result.py <task_id>
```

---

## Task lifecycle

```
pending → running → done       (terminal, success)
                  ↘ failed     (terminal, failure)
```

- `pending` — task accepted, not yet started.
- `running` — pipeline executing.
- `done` — every artifact written and validated. Result fields populated.
- `failed` — error captured in `error`; no partial artifacts left on disk.

Status transitions are enforced server-side; terminal states are immutable.

---

## Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/convert` | Submit a PDF, get a `task_id`. |
| `GET`  | `/api/poll/{task_id}` | Poll task status / metadata. |
| `GET`  | `/api/results/{task_id}/markdown` | Download the rendered Markdown (`text/plain`). |
| `GET`  | `/api/results/{task_id}/tree` | Download the structured tree JSON (`application/json`). |
| `GET`  | `/api/results/{task_id}/toc` | Download the table of contents (`text/plain`). |
| `GET`  | `/api/results/{task_id}/images` | List all extracted figures with metadata + URLs. |
| `GET`  | `/api/results/{task_id}/images/{page}/{filename}` | Download a single figure (PNG/JPEG/WebP). |

---

### `POST /api/convert`

Submit a PDF for processing.

**Form fields**

| Field | Required | Description |
|---|---|---|
| `user` | yes | Logical owner; namespaces output on disk. |
| `file` | yes | The PDF to process. `.pdf` only, capped at 200 MB. |

**Response — `202 Accepted`**

```json
{
  "task_id": "ec8b7181-9f4b-49f1-b45a-7f95507922c4",
  "status": "pending",
  "result": null,
  "error": null,
  "created_at": "2026-05-07T10:14:22.103Z",
  "updated_at": "2026-05-07T10:14:22.103Z",
  "finished_at": null
}
```

**Errors**

- `400` — empty `user`, empty file, or non-PDF upload.
- `413` — upload exceeded 200 MB.

**Example**

```bash
curl -F user=<user> \
     -F file=@/path/to/document.pdf \
     http://134.191.217.242:8069/parse-pdf-v1/api/convert
```

---

### `GET /api/poll/{task_id}`

Fetch task state. Safe to call repeatedly.

**Response — `200 OK`** (when `done`)

```json
{
  "task_id": "<task_id>",
  "status": "done",
  "result": {
    "toc_entries": 12,
    "figure_count": 87
  },
  "error": null,
  "elapsed_s": 87.34,
  "created_at":  "2026-05-07T10:14:22.103Z",
  "updated_at":  "2026-05-07T10:15:49.412Z",
  "finished_at": "2026-05-07T10:15:49.412Z"
}
```

When `failed`, `result` is `null` and `error` carries the message.

**Errors**

- `404` — unknown `task_id`.

**Example**

```bash
curl http://134.191.217.242:8069/parse-pdf-v1/api/poll/<task_id>
```

---

### `GET /api/results/{task_id}/markdown`

Returns the rendered Markdown as `text/markdown; charset=utf-8`. The response sets `Content-Disposition` so `curl -OJ` saves it as `<original_stem>.md`.

**Errors**

- `404` — task not found.
- `409` — task not yet `done`.
- `410` — markdown file missing on disk.

**Example**

```bash
# -OJ honors the server-supplied filename
curl -OJ http://134.191.217.242:8069/parse-pdf-v1/api/results/<task_id>/markdown
```

---

### `GET /api/results/{task_id}/tree`

Returns the structured tree JSON produced by the tree parser. The response sets `Content-Disposition` so `curl -OJ` saves it as `<original_stem>_output_tree.json`.

**Example**

```bash
curl -OJ http://134.191.217.242:8069/parse-pdf-v1/api/results/<task_id>/tree

# Or pipe straight into jq
curl -s http://134.191.217.242:8069/parse-pdf-v1/api/results/<task_id>/tree | jq '.children | length'
```

---

### `GET /api/results/{task_id}/images`

Lists every figure extracted for the task. Returns metadata only; download each image via the supplied `url`.

**Response — `200 OK`**

```json
{
  "task_id": "<task_id>",
  "count": 4,
  "images": [
    {
      "page": 1,
      "name": "figure_1.png",
      "size": 18234,
      "url": "/api/results/<task_id>/images/page_1/figure_1.png"
    },
    {
      "page": 6,
      "name": "figure_20.png",
      "size": 9412,
      "url": "/api/results/<task_id>/images/page_6/figure_20.png"
    }
  ]
}
```

If no figures were extracted, `count` is `0` and `images` is empty.

**Example — list, then fetch all**

```bash
TASK=<task_id>

# List images
curl -s http://134.191.217.242:8069/parse-pdf-v1/api/convert/$TASK/images | jq

# Download every figure into ./figures/page_<n>/<name>
curl -s http://134.191.217.242:8069/parse-pdf-v1/api/convert/$TASK/images \
  | jq -r '.images[] | "\(.url)\t\(.page)\t\(.name)"' \
  | while IFS=$'\t' read -r url page name; do
      mkdir -p "figures/page_${page}"
      curl -s -o "figures/page_${page}/${name}" "http://134.191.217.242:8069/parse-pdf-v1${url}"
    done
```

> **Note:** `curl -s <image-url>` alone won't save anything — `-s` only silences progress, the image bytes go to stdout (and modern curl refuses to dump binary to a terminal, exiting 23). Use `-O`, `-OJ`, or `-o <path>`.

---

### `GET /api/results/{task_id}/images/{page}/{filename}`

Downloads a single figure. `page` must match `page_<int>`; `filename` is restricted to `[A-Za-z0-9._-]+` and one of `.png .jpg .jpeg .webp`.

The path is resolved and confined to the task's `figures/` directory — symlink / `..` traversal attempts get a `403`.

**Errors**

- `400` — invalid page segment, filename, or extension.
- `403` — resolved path escapes the task's figures dir.
- `404` — task or image not found.
- `409` — task not yet `done`.

**Example**

```bash
curl -OJ http://134.191.217.242:8069/parse-pdf-v1/api/results/<task_id>/images/page_6/figure_20.png
```

---

## Saving with `curl`

| Endpoint | Saved filename (via `-OJ`) |
|---|---|
| `/markdown` | `<original_stem>.md` |
| `/tree` | `<original_stem>_output_tree.json` |
| `/toc` | `<original_stem>_toc.txt` |
| `/images/.../*.png` | `<figure>.png` (URL already ends in filename, `-O` works) |

All task artifact endpoints set `Content-Disposition`, so prefer `curl -OJ`. Plain `curl -O` on `/markdown`, `/tree`, or `/toc` saves files literally named `markdown`, `tree`, or `toc`.

---

## Error reference

| Status | Meaning |
|---|---|
| `400` | Bad input (empty field, wrong file type, malformed path segment). |
| `403` | Resolved path escapes the task's output directory. |
| `404` | Unknown task or unknown artifact. |
| `409` | Task not yet `done`. |
| `410` | Artifact recorded but missing on disk. |
| `413` | Upload exceeded the 200 MB cap. |

All errors are JSON: `{"detail": "..."}`.

---

## Kubernetes deployment

Manifests live in `manifests/` and are wired together with Kustomize.

### 1. Build and load the image onto your node(s)

```bash
cd input-handlers/pdf/parsers/docling/async

# Build the image directly into the k8s.io containerd namespace so Kubernetes
# can use it without a registry pull.
sudo nerdctl --namespace k8s.io build -t pdf-pipeline:latest .
```

`nerdctl` is a Docker-compatible CLI backed by containerd.  Building into the
`k8s.io` namespace means the image is immediately visible to the kubelet — no
`docker save / ctr import` dance required.

If you run a multi-node cluster push the image to a registry instead and
update the `image:` field in `manifests/deployment.yaml` accordingly, then
set `imagePullPolicy: Always`.

### 2. Set the VLM URL

Edit `manifests/configmap.yaml` and replace the placeholder value for
`VLM_URL` with the actual endpoint where your vLLM (or compatible) server is
reachable from inside the cluster:

```yaml
VLM_URL: "http://<node-ip-or-service>:8007/v1/chat/completions"
```

### 3. Deploy

```bash
kubectl apply -k manifests/
```

This creates the `pdf-pipeline` namespace, ConfigMap, two PVCs (outputs +
SQLite DB), the Deployment, and both Services (ClusterIP + NodePort).

### 4. Verify

```bash
# Watch the pod come up
kubectl -n pdf-pipeline get pods -w

# Check logs
kubectl -n pdf-pipeline logs -l app=pdf-pipeline -f
```

### 5. Access the API

From any node in the cluster the API is available on NodePort **30010**:

```bash
curl http://<node-ip>:30010/docs
```

From inside the cluster use the ClusterIP service:

```bash
curl http://pdf-pipeline.pdf-pipeline.svc.cluster.local:8010/docs
```

### Teardown

```bash
# Delete all resources (keeps the PVCs and their data)
kubectl delete -k manifests/

# Also delete persistent data
kubectl -n pdf-pipeline delete pvc pdf-pipeline-outputs pdf-pipeline-db
kubectl delete namespace pdf-pipeline
```
