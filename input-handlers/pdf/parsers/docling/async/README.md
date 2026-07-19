# PDF Pipeline API

Asynchronous PDF → Markdown / Tree / Figures service backed by a VLM (LightOnOCR-2-1B served by vLLM).

Submit a PDF, receive a `task_id`, then poll for status and download artifacts when the task reaches `done`.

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
