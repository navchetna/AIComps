import logging
import os
import shutil
import tempfile
import time
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageStat

from docling.datamodel.base_models import ConversionStatus, InputFormat
from docling.datamodel.pipeline_options import VlmPipelineOptions
from docling.datamodel.pipeline_options_vlm_model import ApiVlmOptions, ResponseFormat
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.pipeline.vlm_pipeline import VlmPipeline
from docling.datamodel.settings import settings

from tree_parser.treeparser import save_toc, process_pdf, TreeParser
from tree_parser.tree import Tree

logger = logging.getLogger(__name__)

VLM_URL = os.environ.get("VLM_URL", "http://localhost:8007/v1/chat/completions")
# Set when VLM_URL points at the LiteLLM gateway rather than the model's Service
# directly — the gateway requires a bearer key to route/log the request.
VLM_API_KEY = os.environ.get("VLM_API_KEY", "")
MIN_MARKDOWN_BYTES = 32  # heuristic: empty/whitespace-only output is a failure

# Blank-page detection.
BLANK_DETECT_SCALE = 1.0   # 72 dpi is plenty for blankness
BLANK_MEAN_MIN     = 245   # near-white background
BLANK_STDDEV_MAX   = 8     # very low variance => no real content

settings.perf.page_batch_size = 64 


class PipelineError(RuntimeError):
    """Raised when any step of the pipeline fails or produces invalid output."""


def _build_converter() -> DocumentConverter:
    # Every concurrent page request competes for the same fixed 48-core budget on the
    # single CPU-only LightOnOCR instance (see tender-eval's install/helm/lighton-ocr/) —
    # throughput per request drops under contention rather than scaling, so completion time
    # per page grows with how many pages are in flight at once. Originally ran this at
    # concurrency=64 with only a 180s timeout, and every page missed it outright (11+
    # concurrent "Read timed out" errors per document, PipelineError: VLM produced
    # empty/too-small markdown on every attempt, even though single-request generation at
    # ~50 tok/s only needs ~164s for the full max_tokens=8192 budget) — widened the timeout
    # (180->3600->7200s) so contended-but-still-progressing requests finish instead of
    # aborting. Separately, once VLM_URL was pointed at the LiteLLM gateway instead of the
    # model's Service directly (see VLM_API_KEY above), a concurrency=64 burst of these
    # large image-payload requests OOMKilled the gateway pod itself — it's sized for small
    # text-only chat completions, not base64-encoded page images at this concurrency.
    # Lowered to concurrency=16 to keep the gateway's memory footprint from that burst
    # inbounds; multi-page documents still pipeline in parallel, just with less of it at
    # once.
    vlm_config = ApiVlmOptions(
        url=VLM_URL,
        headers={"Authorization": f"Bearer {VLM_API_KEY}"} if VLM_API_KEY else {},
        params=dict(model="lightonai/LightOnOCR-2-1B", max_tokens=8192),
        prompt="",
        timeout=7200,
        scale=2.77,
        temperature=0.0,
        concurrency=16,
        response_format=ResponseFormat.MARKDOWN,
    )
    pipeline_options = VlmPipelineOptions(
        vlm_options=vlm_config,
        enable_remote_services=True
    )
    
    pipeline_options.generate_page_images = True
    pipeline_options.images_scale = 2.7

    return DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(
                pipeline_cls=VlmPipeline,
                pipeline_options=pipeline_options,
            )
        }
    )


def _atomic_write_text(path: Path, text: str) -> None:
    """Write text to `path` atomically: write to a sibling tmp file then rename."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)  # atomic on POSIX
    except Exception:
        Path(tmp).unlink(missing_ok=True)
        raise


def _is_blank(img: Image.Image) -> bool:
    """User-specified heuristic: near-white mean and very low variance."""
    gray = img.convert("L")
    stat = ImageStat.Stat(gray)
    return stat.mean[0] > BLANK_MEAN_MIN and stat.stddev[0] < BLANK_STDDEV_MAX


def _filter_blank_pages(src: Path, dest: Path) -> dict:
    """
    Rasterize each page of `src` and drop blank ones. Write a new PDF to `dest`
    containing only the non-blank pages, in original order.

    Returns a dict with: total_pages, kept_pages, blank_pages (0-indexed list).
    Raises PipelineError if every page is blank.
    """
    try:
        doc = pdfium.PdfDocument(str(src))
    except Exception as exc:
        raise PipelineError(f"Could not open PDF for blank-page filtering: {exc}") from exc

    kept: list[int] = []
    blanks: list[int] = []
    try:
        for i in range(len(doc)):
            page = doc[i]
            try:
                pil_img = page.render(scale=BLANK_DETECT_SCALE).to_pil()
                if _is_blank(pil_img):
                    blanks.append(i)
                else:
                    kept.append(i)
            finally:
                page.close()

        total = len(doc)
        if not kept:
            raise PipelineError(
                f"All {total} pages classified as blank; aborting before VLM call"
            )

        if not blanks:
            # Nothing to do — just copy the original to keep one code path.
            shutil.copy2(src, dest)
        else:
            new_doc = pdfium.PdfDocument.new()
            try:
                # import_pages takes a list of 0-based indices in the source order
                new_doc.import_pages(doc, kept)
                with dest.open("wb") as fp:
                    new_doc.save(fp)
            finally:
                new_doc.close()
    finally:
        doc.close()

    return {
        "total_pages":  total,
        "kept_pages":   len(kept),
        "blank_pages":  blanks,
    }


def run_pipeline(
    pdf_path_str: str,
    user: str,
    output_dir_str: str,
    original_stem: str | None = None,
) -> dict:
    """
    Synchronous; called from a ThreadPoolExecutor.
    Stages all artifacts in a temp directory and only swaps them into the final
    location after every step succeeds. Raises PipelineError on any failure.

    Final layout: {output_dir}/{user}/{stem}/
        - {stem}.pdf       (copy of the source PDF)
        - {stem}.md
        - toc.txt
        - output.txt, output_tree.json
        - figures/...
    """
    source = Path(pdf_path_str)
    if not source.is_file():
        raise PipelineError(f"Input PDF missing: {source}")

    stem = original_stem or source.stem
    output_dir = Path(output_dir_str) / user
    final_dir  = output_dir / stem
    output_dir.mkdir(parents=True, exist_ok=True)

    start = time.perf_counter()

    # Stage in a sibling temp dir so a crash never corrupts a previous good run.
    staging = Path(tempfile.mkdtemp(prefix=f".{stem}.", dir=output_dir))
    try:
        md_path  = staging / f"{stem}.md"
        toc_path = staging / "toc.txt"
        pdf_copy = staging / f"{stem}.pdf"

        # ── 0. Copy the original PDF into the staging dir ────────────
        shutil.copy2(source, pdf_copy)
        if not pdf_copy.is_file() or pdf_copy.stat().st_size == 0:
            raise PipelineError("Failed to copy source PDF into output dir")

        # ── 1. TOC + figures ─────────────────────────────────────────
        toc, figures = process_pdf(source, staging, extract_images=True)
        save_toc(toc, toc_path)
        if not toc_path.is_file():
            raise PipelineError("TOC file was not produced")
        figure_count = sum(len(v) for v in figures.values())
        logger.info("TOC done: %d entries, %d figures", len(toc), figure_count)

        # ── 2. Blank-page pre-filter ─────────────────────────────────
        # Rasterize once, drop near-white pages, hand only the survivors to the
        # VLM. The original PDF (pdf_copy) is preserved untouched.
        filtered_pdf = staging / f".{stem}.filtered.pdf"
        blank_info = _filter_blank_pages(source, filtered_pdf)
        logger.info(
            "Blank filter: %d/%d pages kept (blanks: %s)",
            blank_info["kept_pages"], blank_info["total_pages"],
            blank_info["blank_pages"] or "none",
        )

        # ── 3. VLM → Markdown ────────────────────────────────────────
        converter   = _build_converter()
        conv_result = converter.convert(filtered_pdf)
        if conv_result.status != ConversionStatus.SUCCESS:
            raise PipelineError(f"VLM conversion failed: {conv_result.status}")

        markdown = conv_result.document.export_to_markdown()
        if not markdown or len(markdown.strip()) < MIN_MARKDOWN_BYTES:
            raise PipelineError(
                f"VLM produced empty/too-small markdown ({len(markdown)} chars)"
            )
        _atomic_write_text(md_path, markdown)
        logger.info("Markdown staged at %s (%d bytes)", md_path, md_path.stat().st_size)

        # The filtered PDF is an internal artifact; do not promote it.
        filtered_pdf.unlink(missing_ok=True)

        # ── 4. Promote staging to final dir ──────────────────────────
        # TreeParser expects {output_dir}/{user}/{stem}/{stem}.md to already
        # exist on disk, so we promote before invoking it.
        if final_dir.exists():
            shutil.rmtree(final_dir)
        os.replace(staging, final_dir)
        staging = None  # promoted; do not clean up

        try:
            tree        = Tree(str(final_dir / f"{stem}.pdf"),
                               user_param=user, output_dir=output_dir_str)
            tree_parser = TreeParser(user_param=user, output_dir=output_dir_str)
            tree_parser.populate_tree(tree, toc=toc)
            tree_parser.generate_output_text(tree)
            tree_parser.generate_output_json(tree)
        except Exception as exc:
            shutil.rmtree(final_dir, ignore_errors=True)
            raise PipelineError(f"Tree generation failed: {exc}") from exc

        elapsed = time.perf_counter() - start
        return {
            "toc_entries":   len(toc),
            "figure_count":  figure_count,
            "total_pages":   blank_info["total_pages"],
            "kept_pages":    blank_info["kept_pages"],
            "blank_pages":   blank_info["blank_pages"],
            "output_dir":    str(final_dir),
            "pdf_path":      str(final_dir / f"{stem}.pdf"),
            "markdown_path": str(final_dir / f"{stem}.md"),
            "tree_path":     str(final_dir / "output_tree.json"),
            "toc_path":      str(final_dir / "toc.txt"),
            "elapsed_s":     round(elapsed, 2),
        }
    finally:
        if staging is not None:
            shutil.rmtree(staging, ignore_errors=True)
