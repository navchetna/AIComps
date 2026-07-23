import asyncio
import logging
import os
import re
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from server.models import TaskResponse, TaskStatus
from server.tasks import InvalidTransition, store
from server.worker import run_pipeline

logger = logging.getLogger(__name__)

executor = ThreadPoolExecutor(max_workers=4)
# All task artifacts are written here, relative to wherever the server runs.
# Uploads are streamed straight into the system temp dir and deleted after
# the worker has copied them into the task's output directory.
OUTPUT_ROOT = Path(os.getenv("OUTPUTS_ROOT", "outputs"))
MAX_UPLOAD_BYTES = 400 * 1024 * 1024  # 400 MB hard cap
ALLOWED_SUFFIXES = {".pdf"}

# Keep stems filesystem-safe but human-readable.
_SAFE_STEM_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _sanitize_stem(name: str) -> str:
    stem = Path(name).stem.strip()
    stem = _SAFE_STEM_RE.sub("_", stem).strip("._")
    return stem or "document"


@asynccontextmanager
async def lifespan(app: FastAPI):
    OUTPUT_ROOT.mkdir(exist_ok=True)
    # Any task left in PENDING/RUNNING from a prior process is orphaned —
    # the worker thread that owned it died with the old process. Mark them
    # FAILED so clients get a clear answer instead of a status that never
    # changes.
    store.recover_orphans()
    yield
    executor.shutdown(wait=False)
    store.close()


app = FastAPI(title="PDF Pipeline API", lifespan=lifespan)


def _safe_upload(file: UploadFile) -> Path:
    """Stream the upload into a unique temp file. Caps size, validates suffix.

    The returned path lives in the system temp dir and must be deleted by the
    caller once the worker has finished with it.
    """
    raw = Path(file.filename or "upload.pdf").name  # strip any directory parts
    suffix = Path(raw).suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {suffix!r}")

    fd, tmp_path = tempfile.mkstemp(suffix=suffix, prefix="pdfpipe-")
    dest = Path(tmp_path)
    written = 0
    try:
        with open(fd, "wb") as out:
            while chunk := file.file.read(1024 * 1024):
                written += len(chunk)
                if written > MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=413, detail="Upload exceeds size limit")
                out.write(chunk)
    except HTTPException:
        dest.unlink(missing_ok=True)
        raise
    except Exception:
        dest.unlink(missing_ok=True)
        raise

    if written == 0:
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="Empty upload")

    return dest


# Fields from the internal result dict that are safe to expose to clients.
# Internal-only keys (output_dir, *_path, total_pages, kept_pages, blank_pages,
# elapsed_s) are deliberately excluded.
_PUBLIC_RESULT_FIELDS = ("toc_entries", "figure_count")


def _public_result(result: dict | None) -> dict | None:
    if not result:
        return None
    return {k: result[k] for k in _PUBLIC_RESULT_FIELDS if k in result}


def _to_response(task) -> TaskResponse:
    elapsed = (task.result or {}).get("elapsed_s") if task.result else None
    return TaskResponse(
        task_id=task.id,
        status=task.status,
        result=_public_result(task.result),
        error=task.error,
        elapsed_s=elapsed,
        created_at=task.created_at,
        updated_at=task.updated_at,
        finished_at=task.finished_at,
    )


# ── Submit ─────────────────────────────────────────────────────────────────────

@app.post("/api/convert", response_model=TaskResponse, status_code=202)
async def submit_task(
    user: str = Form(...),
    file: UploadFile = File(...),
):
    if not user.strip():
        raise HTTPException(status_code=400, detail="user must be non-empty")

    dest = _safe_upload(file)
    original_stem = _sanitize_stem(file.filename or "document.pdf")

    task = store.create(
        user=user.strip(),
        pdf_path=str(dest),
        output_dir=str(OUTPUT_ROOT),
        original_name=original_stem,
    )

    loop = asyncio.get_running_loop()
    fut = loop.run_in_executor(executor, _run_and_update, task.id)
    fut.add_done_callback(_log_dispatch_failure)

    return _to_response(task)


def _log_dispatch_failure(fut) -> None:
    exc = fut.exception()
    if exc is not None:
        logger.exception("Worker dispatch crashed", exc_info=exc)


def _run_and_update(task_id: str) -> None:
    """Runs in a thread. Updates task store on completion or failure."""
    try:
        store.mark_running(task_id)
    except (KeyError, InvalidTransition) as exc:
        logger.error("Cannot start task %s: %s", task_id, exc)
        return

    task = store.get(task_id)
    if task is None:  # deleted between mark_running and now (defensive)
        return

    try:
        result = run_pipeline(task.pdf_path, task.user, task.output_dir, task.original_name)
    except Exception as exc:
        logger.exception("Task %s failed", task_id)
        try:
            store.mark_failed(task_id, f"{type(exc).__name__}: {exc}")
        except (KeyError, InvalidTransition) as terr:
            logger.error("Cannot mark task %s failed: %s", task_id, terr)
        return
    finally:
        # The worker has already copied the upload into the task's output
        # dir; remove the transient temp file so it doesn't leak.
        try:
            Path(task.pdf_path).unlink(missing_ok=True)
        except OSError as exc:
            logger.warning("Failed to remove temp upload %s: %s", task.pdf_path, exc)

    try:
        store.mark_done(task_id, result)
        logger.info("Task %s done: %s", task_id, result)
    except (KeyError, InvalidTransition, ValueError) as exc:
        logger.error("Cannot mark task %s done: %s", task_id, exc)
        store.mark_failed(task_id, f"post-pipeline state error: {exc}")


# ── Poll ───────────────────────────────────────────────────────────────────────

@app.get("/api/poll/{task_id}", response_model=TaskResponse)
async def get_task(task_id: str):
    task = store.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return _to_response(task)


# ── Artifact downloads ────────────────────────────────────────────────────────

_ARTIFACT_KEYS = {
    "markdown": "markdown_path",
    "tree":     "tree_path",
    "toc":      "toc_path",
}


def _task_output_dir(task_id: str) -> Path:
    """Return the task's output_dir, validated to be DONE."""
    task = store.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.status is not TaskStatus.DONE or not task.result:
        raise HTTPException(status_code=409, detail=f"Task not ready (status={task.status.value})")
    output_dir = task.result.get("output_dir")
    if not output_dir:
        raise HTTPException(status_code=410, detail="Task output_dir missing from result")
    return Path(output_dir).resolve()


def _resolve_artifact(task_id: str, kind: str) -> Path:
    base = _task_output_dir(task_id)
    task = store.get(task_id)
    key = _ARTIFACT_KEYS.get(kind)
    if key is None or key not in (task.result or {}):
        raise HTTPException(status_code=404, detail=f"Unknown artifact {kind!r}")

    raw = Path(task.result[key]).resolve()
    try:
        raw.relative_to(base)
    except ValueError:
        raise HTTPException(status_code=403, detail="Artifact outside task output dir")
    if not raw.is_file():
        raise HTTPException(status_code=410, detail="Artifact file missing on disk")
    return raw


def _download_stem(task_id: str) -> str:
    """Original sanitized PDF stem, used to name downloaded artifacts."""
    task = store.get(task_id)
    if task and task.original_name:
        return task.original_name
    return task_id


@app.get("/api/results/{task_id}/markdown")
async def get_markdown(task_id: str):
    path = _resolve_artifact(task_id, "markdown")
    filename = f"{_download_stem(task_id)}.md"
    return FileResponse(path, media_type="text/markdown; charset=utf-8", filename=filename)


@app.get("/api/results/{task_id}/tree")
async def get_tree(task_id: str):
    path = _resolve_artifact(task_id, "tree")
    filename = f"{_download_stem(task_id)}_output_tree.json"
    return FileResponse(path, media_type="application/json", filename=filename)


@app.get("/api/results/{task_id}/toc")
async def get_toc(task_id: str):
    path = _resolve_artifact(task_id, "toc")
    filename = f"{_download_stem(task_id)}_toc.txt"
    return FileResponse(path, media_type="text/plain; charset=utf-8", filename=filename)


# ── Images ────────────────────────────────────────────────────────────────────

_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
_IMAGE_MEDIA = {
    ".png":  "image/png",
    ".jpg":  "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}
_PAGE_DIR_RE  = re.compile(r"^page_(\d+)$")
_SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")


@app.get("/api/results/{task_id}/images")
async def list_images(task_id: str):
    base = _task_output_dir(task_id)
    figures_root = base / "figures"
    if not figures_root.is_dir():
        return {"task_id": task_id, "count": 0, "images": []}

    items: list[dict] = []
    for page_dir in sorted(figures_root.iterdir()):
        if not page_dir.is_dir():
            continue
        m = _PAGE_DIR_RE.match(page_dir.name)
        if not m:
            continue
        page_no = int(m.group(1))
        for img in sorted(page_dir.iterdir()):
            if img.suffix.lower() not in _IMAGE_SUFFIXES or not img.is_file():
                continue
            items.append({
                "page": page_no,
                "name": img.name,
                "size": img.stat().st_size,
                "url":  f"/api/results/{task_id}/images/{page_dir.name}/{img.name}",
            })

    items.sort(key=lambda x: (x["page"], x["name"]))
    return {"task_id": task_id, "count": len(items), "images": items}


@app.get("/api/results/{task_id}/images/{page}/{filename}")
async def get_image(task_id: str, page: str, filename: str):
    if not _PAGE_DIR_RE.match(page):
        raise HTTPException(status_code=400, detail="Invalid page segment")
    if not _SAFE_NAME_RE.match(filename):
        raise HTTPException(status_code=400, detail="Invalid filename")

    suffix = Path(filename).suffix.lower()
    media = _IMAGE_MEDIA.get(suffix)
    if media is None:
        raise HTTPException(status_code=400, detail=f"Unsupported image type: {suffix!r}")

    base = _task_output_dir(task_id)
    target = (base / "figures" / page / filename).resolve()
    try:
        target.relative_to(base / "figures")
    except ValueError:
        raise HTTPException(status_code=403, detail="Path escapes task figures dir")
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Image not found")

    return FileResponse(target, media_type=media, filename=filename)

