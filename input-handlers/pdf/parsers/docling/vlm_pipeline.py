import logging
import time
from pathlib import Path

from docling.datamodel.base_models import ConversionStatus, InputFormat
from docling.datamodel.pipeline_options import (
    VlmPipelineOptions,
)
from docling.datamodel.pipeline_options_vlm_model import ApiVlmOptions
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.pipeline.vlm_pipeline import VlmPipeline

# Change this to a local path or another URL if desired.
# Note: using the default URL requires network access; if offline, provide a
# local file path (e.g., Path("/path/to/file.pdf")).
_log = logging.getLogger(__name__)


def main():
    source = Path("/user-ervin/ervin/pdfs-dir/intel-xeon-6-product-brief.pdf")

    vlm_config = ApiVlmOptions(
        url="http://localhost:8000/v1/chat/completions",
        prompt="Convert this page to markdown.",
        response_format="markdown",
        params={
            "model": "lightonai/LightOnOCR-2-1B",
            # "max_tokens": 4096,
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
    start_time = time.perf_counter()
    doc_converter.initialize_pipeline(InputFormat.PDF)

    conv_result = doc_converter.convert(source)
    assert conv_result.status == ConversionStatus.SUCCESS
    end_time = time.perf_counter()
    print(f"Pipeline completed in {end_time-start_time:.2f} seconds.")
    
    filename = source.stem
    output_dir = Path("outputs/vlm")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    output_path = output_dir / f"{filename}.md"
    with output_path.open("w", encoding="utf-8") as fp:
        fp.write(conv_result.document.export_to_markdown())
    
    print(f"Saved markdown to {output_path}")


if __name__ == "__main__":
    main()