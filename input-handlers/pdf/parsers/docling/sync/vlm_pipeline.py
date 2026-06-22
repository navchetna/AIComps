import argparse
import logging
import time
from pathlib import Path

from docling.datamodel.base_models import ConversionStatus, InputFormat
from docling.datamodel.pipeline_options import VlmPipelineOptions
from docling.datamodel.pipeline_options_vlm_model import ApiVlmOptions
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.pipeline.vlm_pipeline import VlmPipeline
from docling.datamodel.settings import settings

from tree_parser.treeparser import extract_toc, save_toc, process_pdf, TreeParser
from tree_parser.tree import Tree

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)
settings.perf.page_batch_size = 64 

def output_exists(file_dir: Path, filename: str) -> bool:
    """Check if the output directory already has processed results."""
    md = file_dir / f"{filename}.md"
    toc = file_dir / "toc.txt"
    return md.exists() and toc.exists()


def print_toc(toc: list[dict]) -> None:
    print("\n=== Table of Contents ===")
    for entry in toc:
        indent = "  " * (int(entry["level"]) - 1)
        page_info = f"  (p. {entry['page']})" if entry.get("page") else ""
        print(f"{indent}{entry['title']}{page_info}")


def convert_with_vlm(pdf_path: Path, output_path: Path) -> None:
    logger.info("Running VLM pipeline to generate markdown …")
    vlm_config = ApiVlmOptions(
        url="http://localhost:8000/v1/chat/completions",
        prompt="Convert this page to markdown.",
        response_format="markdown",
        params={
            "model": "lightonai/LightOnOCR-2-1B",
        },
        concurrency=64,
        timeout=600,
    )
    pipeline_options = VlmPipelineOptions(
        vlm_options=vlm_config,
        enable_remote_services=True,
    )
    doc_converter = DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(
                pipeline_cls=VlmPipeline,
                pipeline_options=pipeline_options,
            ),
        }
    )
    doc_converter.initialize_pipeline(InputFormat.PDF)
    conv_result = doc_converter.convert(pdf_path)
    assert conv_result.status == ConversionStatus.SUCCESS, f"VLM conversion failed: {conv_result.status}"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as fp:
        fp.write(conv_result.document.export_to_markdown())
    logger.info("Saved markdown to %s", output_path)


def main():
    parser = argparse.ArgumentParser(description="Extract table of contents from a PDF.")
    parser.add_argument("pdf", type=Path, help="Path to the input PDF file.")
    parser.add_argument("--user", required=True, type=str,
                        help="The user name or ID to determine the output directory.")
    parser.add_argument("-o", "--output-dir", type=Path, default=Path("outputs"),
                        help="Base output directory (default: outputs).")
    args = parser.parse_args()

    source = args.pdf
    output_dir = args.output_dir / args.user
    file_dir = output_dir / source.stem

    if output_exists(file_dir, source.stem):
        logger.info("Output already exists at %s — skipping.", file_dir)
        return

    start = time.perf_counter()

    toc, figures = process_pdf(source, file_dir, extract_images=True)
    print_toc(toc)
    save_toc(toc, file_dir / "toc.txt")
    toc_elapsed = time.perf_counter() - start
    print(f"\nTOC + figures done in {toc_elapsed:.2f}s — {len(toc)} TOC entries, {sum(len(v) for v in figures.values())} figures.")

    vlm_start = time.perf_counter()
    convert_with_vlm(source, file_dir / f"{source.stem}.md")
    vlm_elapsed = time.perf_counter() - vlm_start
    print(f"VLM markdown done in {vlm_elapsed:.2f}s.")

    tree_start = time.perf_counter()
    tree = Tree(str(source), user_param=args.user, output_dir=str(args.output_dir))
    tree_parser = TreeParser(user_param=args.user, output_dir=str(args.output_dir))
    tree_parser.populate_tree(tree, toc=toc)
    tree_parser.generate_output_text(tree)
    tree_parser.generate_output_json(tree)
    tree_elapsed = time.perf_counter() - tree_start
    print(f"Tree JSON done in {tree_elapsed:.2f}s.")

    print(f"Total elapsed: {time.perf_counter() - start:.2f}s")


if __name__ == "__main__":
    main()