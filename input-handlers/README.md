# Input Handlers

This layer contains utilities that ingest raw inputs and produce structured outputs that downstream services can consume.

## Contents

| Component | Description | Usage |
| --- | --- | --- |
| PDF Pipeline API (Docling, async) | Asynchronous PDF → Markdown/Tree/Figures service backed by a VLM; submit a PDF, poll a `task_id`, download artifacts | [README](pdf/parsers/docling/async/README.md) |
| PDF Parser (Docling, sync) | Synchronous Docling VLM pipeline for one-off PDF parsing | [README](pdf/parsers/docling/sync/README.md) |
| PDF Parser (Marker) | Parse PDFs into structured output using Marker | [README](pdf/parsers/marker/README.md) |
| DocFlow (PDF Viewer) | Document management system to browse parsed content, with authentication, role/group-based access control, admin panel, and dark mode | [README](pdf/viewer/README.md) |

## Quick start

Typical flow:

1. Use the **PDF Parser** to produce structured output.
2. Open the **PDF Viewer** to validate the extracted content.
