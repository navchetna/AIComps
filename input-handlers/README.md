# Input Handlers

This layer contains utilities that ingest raw inputs and produce structured outputs that downstream services can consume.

## Contents

| Component | Description | Usage |
| --- | --- | --- |
| PDF Parser (Docling) | Parse PDFs into structured output using Docling | [README](pdf/parsers/docling/README.md) |
| PDF Parser (Marker) | Parse PDFs into structured output using Marker | [README](pdf/parsers/marker/README.md) |
| PDF Viewer | Viewer app to visualize parsed PDF content | [README](pdf/viewer/README.md) |

## Quick start

Typical flow:

1. Use the **PDF Parser** to produce structured output.
2. Open the **PDF Viewer** to validate the extracted content.
