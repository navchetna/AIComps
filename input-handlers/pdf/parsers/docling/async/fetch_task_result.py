"""Poll a PDF pipeline task and download its artifacts.

Usage:
    python fetch_task_result.py <task_id> [--base-url URL] [--out DIR]
                                          [--interval SECONDS] [--no-images]
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from email.message import Message
from pathlib import Path
from urllib.parse import urlsplit

import requests

DEFAULT_BASE_URL = "http://134.191.217.242:8069/parse-pdf-v1"
DEFAULT_INTERVAL = 2.0
TERMINAL_STATUSES = {"done", "failed"}

_FALLBACK_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _filename_from_response(resp: requests.Response, fallback: str) -> str:
    """Honor Content-Disposition; otherwise fall back to the URL tail."""
    cd = resp.headers.get("Content-Disposition")
    if cd:
        msg = Message()
        msg["content-disposition"] = cd
        name = msg.get_filename()
        if name:
            return Path(name).name  # strip any path components
    tail = Path(urlsplit(resp.url).path).name
    return tail or fallback


def _download(session: requests.Session, url: str, out_dir: Path,
              fallback: str) -> Path | None:
    try:
        with session.get(url, stream=True, timeout=120) as resp:
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            name = _filename_from_response(resp, fallback)
            dest = out_dir / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("wb") as f:
                for chunk in resp.iter_content(chunk_size=64 * 1024):
                    if chunk:
                        f.write(chunk)
            return dest
    except requests.RequestException as exc:
        print(f"  ! {url} failed: {exc}", file=sys.stderr)
        return None


def _poll(session: requests.Session, base_url: str, task_id: str,
          interval: float) -> dict:
    url = f"{base_url}/api/poll/{task_id}"
    last_status: str | None = None
    while True:
        resp = session.get(url, timeout=30)
        if resp.status_code == 404:
            sys.exit(f"Task {task_id} not found")
        resp.raise_for_status()
        body = resp.json()
        status = body.get("status")
        if status != last_status:
            print(f"[{task_id}] status={status}")
            last_status = status
        if status in TERMINAL_STATUSES:
            return body
        time.sleep(interval)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("task_id")
    ap.add_argument("--base-url", default=DEFAULT_BASE_URL)
    ap.add_argument("--out", default=".",
                    help="Directory to save artifacts (default: cwd)")
    ap.add_argument("--interval", type=float, default=DEFAULT_INTERVAL)
    ap.add_argument("--no-images", action="store_true",
                    help="Skip downloading extracted figures.")
    args = ap.parse_args()

    base_url = args.base_url.rstrip("/")
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    body = _poll(session, base_url, args.task_id, args.interval)

    if body["status"] == "failed":
        print(f"Task failed: {body.get('error')}", file=sys.stderr)
        return 1

    elapsed = body.get("elapsed_s")
    if elapsed is not None:
        print(f"  done in {elapsed:.2f}s")

    print(f"  saving to {out_dir}")
    for kind in ("markdown", "tree"):
        url = f"{base_url}/api/results/{args.task_id}/{kind}"
        saved = _download(session, url, out_dir, fallback=f"{args.task_id}.{kind}")
        if saved:
            print(f"    + {saved.name}")

    if args.no_images:
        return 0

    listing = session.get(f"{base_url}/api/results/{args.task_id}/images", timeout=30)
    if listing.status_code != 200:
        return 0
    images = listing.json().get("images", [])
    if not images:
        return 0

    figures_dir = out_dir / "figures"
    print(f"  fetching {len(images)} figure(s) → {figures_dir}")
    for img in images:
        url = f"{base_url}{img['url']}"
        page_dir = figures_dir / f"page_{img['page']}"
        saved = _download(session, url, page_dir, fallback=img["name"])
        if saved:
            print(f"    + {saved.relative_to(out_dir)}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
