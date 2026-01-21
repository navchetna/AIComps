# JSON Ingestion Endpoint Documentation

## Overview

The `/ingest_json` endpoint is designed to process structured JSON documents, such as those produced by PDF parsers like the output_tree.json format. It intelligently extracts text content from nested JSON structures and identifies important sections like Scope, References, Abstract, etc.

## Features

- **Recursive Text Extraction**: Automatically traverses nested JSON structures to extract all text content
- **Section Detection**: Identifies and extracts specific sections (Scope, References, Abstract, Introduction, Conclusion)
- **Metadata Extraction**: Automatically detects document version, date, document number, and title
- **LLM-Powered Entity Extraction**: Uses Groq LLM to extract entities, categories, and tags from the combined text
- **Flexible Input**: Accepts raw JSON or file paths

## Endpoint Details

### POST `/ingest_json`

Processes a JSON document by extracting text and metadata, then ingests into the knowledge graph.

**Request Body:**
```json
{
  "json_data": { ... },           // Required: The JSON structure to process
  "document_id": "doc-123",       // Optional: Custom document ID (auto-generated if not provided)
  "document_type": "technical_guide"  // Optional: Type of document (default: "structured_document")
}
```

**Response:**
```json
{
  "success": true,
  "message": "JSON document ingested successfully",
  "document_id": "json_doc_a1b2c3d4e5f6",
  "nodes_created": 15,
  "relationships_created": 20,
  "extracted_content": {
    "metadata": {
      "version": "15.2.0",
      "date": "2024-04",
      "doc_number": "TR 121 905",
      "title": "ETSI TR 121 905 V15.2.0"
    },
    "sections": {
      "scope": "The purpose of this report is to identify...",
      "references": "The following documents contain provisions..."
    },
    "text_length": 45230,
    "section_count": 2
  },
  "entities": {
    "entities": ["ETSI", "3GPP", "technical terms"],
    "categories": ["Standards", "Terminology"],
    "tags": ["TR 121 905", "Vocabulary"]
  }
}
```

### POST `/ingest_json_file`

Processes a JSON file from the filesystem.

**Query Parameters:**
- `file_path` (required): Path to the JSON file
- `document_id` (optional): Custom document ID
- `document_type` (optional): Type of document

**Example:**
```bash
POST http://localhost:6000/ingest_json_file?file_path=/path/to/output_tree.json&document_id=my-doc
```

## JSON Structure Examples

### Example 1: PDF Parser Output (output_tree.json)

```json
{
  "root": {
    "content": [
      {
        "type": "text",
        "content": "# ETSI TR 121 905 V15.2.0 (2024-04)\nDigital cellular telecommunications system..."
      }
    ],
    "children": [
      {
        "1 Scope": {
          "content": [
            {
              "type": "text",
              "content": "The purpose of this report is to identify specialist technical terms used within the 3GPP project..."
            }
          ],
          "children": []
        },
        "2 References": {
          "content": [
            {
              "type": "text",
              "content": "The following documents contain provisions which, through reference in this text..."
            }
          ],
          "children": []
        }
      }
    ]
  }
}
```

### Example 2: Simple Structured Document

```json
{
  "title": "Python Development Guide",
  "version": "2.0",
  "sections": {
    "introduction": {
      "content": "This guide covers Python best practices..."
    },
    "scope": {
      "content": "This document applies to Python 3.8+ development projects..."
    },
    "references": {
      "content": "PEP 8 - Style Guide for Python Code\nPEP 20 - The Zen of Python"
    }
  }
}
```

## How It Works

### 1. Text Extraction Process

The endpoint uses a recursive algorithm to extract text from JSON:

```python
def extract_text_from_json(data):
    # For dictionaries: look for 'content' key
    # For lists: process each item
    # For strings: add directly
    # Recursively process 'children' key
    # Returns combined text string
```

**Handles:**
- `content` arrays with `{"type": "text", "content": "..."}` structures
- Nested `children` arrays/objects
- Direct string values
- Mixed nested structures

### 2. Section Detection

The endpoint looks for keys containing specific keywords:
- **scope**: "scope", "1 scope", "section 1"
- **references**: "reference", "2 references", "bibliography"
- **abstract**: "abstract", "summary", "executive summary"
- **introduction**: "introduction", "intro", "overview"
- **conclusion**: "conclusion", "summary", "closing"

### 3. Metadata Extraction

Automatically detects:
- **Version numbers**: v1.2.3, V15.2.0
- **Dates**: (2024-04), 2024-04-15
- **Document IDs**: TR 121 905, TS 38.141
- **Titles**: First heading or bold text

### 4. Entity Extraction

Combines section text (prioritizing Scope, Abstract, References) and sends to Groq LLM for:
- Entity extraction (key concepts, technologies, standards)
- Category classification (Development, Standards, etc.)
- Tag generation (specific identifiers, keywords)

## cURL Examples

### 1. Basic JSON Ingestion

```bash
curl -X POST "http://localhost:6000/ingest_json" \
  -H "Content-Type: application/json" \
  -d '{
    "json_data": {
      "root": {
        "content": [
          {
            "type": "text",
            "content": "# Technical Specification TS 38.141 V16.0.0\nThis document defines NR base station conformance testing."
          }
        ],
        "children": [
          {
            "1 Scope": {
              "content": [
                {
                  "type": "text",
                  "content": "This specification establishes the minimum RF requirements for NR User Equipment."
                }
              ]
            },
            "2 References": {
              "content": [
                {
                  "type": "text",
                  "content": "3GPP TS 38.101: NR User Equipment radio transmission and reception"
                }
              ]
            }
          }
        ]
      }
    },
    "document_id": "ts-38-141-v16",
    "document_type": "3gpp_specification"
  }'
```

### 2. Ingest from File Path

```bash
curl -X POST "http://localhost:6000/ingest_json_file?file_path=/user-ali/pdf-parser/AIComps/comps/pdf-parser/batch_processing/ALI-1768930865.1648583/ALI-1768930865.1648583_tr_121905v150200p.pdf/output/processing/output_tree.json&document_id=tr-121-905&document_type=etsi_standard"
```

### 3. Ingest Simple Structured JSON

```bash
curl -X POST "http://localhost:6000/ingest_json" \
  -H "Content-Type: application/json" \
  -d '{
    "json_data": {
      "title": "API Design Principles",
      "version": "1.0",
      "date": "2024-01",
      "content": {
        "scope": "This document outlines REST API design best practices for microservices architecture.",
        "introduction": "Modern APIs should be RESTful, secure, and well-documented.",
        "references": "REST API Guidelines by Microsoft, Google API Design Guide"
      }
    },
    "document_type": "guideline"
  }'
```

### 4. Batch Ingestion Script

```bash
#!/bin/bash

# Ingest all output_tree.json files from PDF parser batch processing
for file in /user-ali/pdf-parser/AIComps/comps/pdf-parser/batch_processing/*/*/output/processing/output_tree.json; do
  echo "Processing: $file"
  
  # Extract document ID from path
  doc_id=$(basename $(dirname $(dirname $(dirname $file))))
  
  curl -X POST "http://localhost:6000/ingest_json_file" \
    -H "Content-Type: application/json" \
    -d "{
      \"file_path\": \"$file\",
      \"document_id\": \"$doc_id\",
      \"document_type\": \"pdf_parsed_document\"
    }" \
    -s | jq .
  
  echo "---"
done
```

## Python Usage Example

```python
import requests
import json

# Load JSON file
with open('/path/to/output_tree.json', 'r') as f:
    json_data = json.load(f)

# Send to API
response = requests.post(
    'http://localhost:6000/ingest_json',
    json={
        'json_data': json_data,
        'document_id': 'my-custom-id',
        'document_type': 'technical_document'
    }
)

result = response.json()
print(f"Success: {result['success']}")
print(f"Document ID: {result['document_id']}")
print(f"Nodes created: {result['nodes_created']}")
print(f"Extracted sections: {list(result['extracted_content']['sections'].keys())}")
```

## Error Handling

### Common Errors

1. **Invalid JSON Structure**
```json
{
  "detail": "Failed to ingest JSON document: 'content' key not found"
}
```
**Solution**: Ensure JSON has proper structure with `content` or direct text values.

2. **File Not Found**
```json
{
  "detail": "File not found: /path/to/file.json"
}
```
**Solution**: Verify file path is correct and accessible.

3. **LLM Extraction Failed**
The system will fall back to basic extraction if Groq LLM fails, using:
- Document type as category
- Metadata keys as tags
- No entities extracted

## Performance Considerations

- **Text Length Limit**: Input text is truncated to 4000 characters for LLM processing
- **Section Prioritization**: Scope (1000 chars) + Abstract (1000 chars) + References (500 chars)
- **Token Efficiency**: Only sends relevant sections to LLM, not entire document
- **Batch Processing**: Can handle multiple documents in sequence

## Integration with RAG Pipeline

The extracted document IDs can be used with the `/query` endpoint:

```bash
# 1. Ingest documents
curl -X POST "http://localhost:6000/ingest_json" -H "Content-Type: application/json" -d @doc1.json
curl -X POST "http://localhost:6000/ingest_json" -H "Content-Type: application/json" -d @doc2.json

# 2. Query for relevant documents
curl -X POST "http://localhost:6000/query" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "3GPP NR base station specifications",
    "max_documents": 5
  }'

# 3. Use returned document_ids in your RAG retrieval system
```

## Advanced Features

### Custom Section Detection

Modify `extract_sections()` in `ingest_json.py` to detect custom section names:

```python
def extract_sections(data: Dict[str, Any]) -> Dict[str, str]:
    sections = {}
    
    def search_sections(obj: Any):
        if isinstance(obj, dict):
            for key, value in obj.items():
                key_lower = key.lower()
                
                # Add custom section patterns
                if 'requirements' in key_lower:
                    sections['requirements'] = extract_text_from_json(value)
                elif 'architecture' in key_lower:
                    sections['architecture'] = extract_text_from_json(value)
                # ... existing patterns
```

### Metadata Enhancement

Add custom metadata extraction in `extract_document_metadata()`:

```python
# Extract author
author_match = re.search(r'Author[:\s]+(.+)$', root_content, re.MULTILINE)
if author_match:
    metadata['author'] = author_match.group(1).strip()

# Extract keywords
keywords_match = re.search(r'Keywords[:\s]+(.+)$', root_content, re.MULTILINE)
if keywords_match:
    metadata['keywords'] = keywords_match.group(1).strip()
```

## Troubleshooting

### Issue: No sections detected
**Cause**: Section names don't match expected patterns
**Solution**: Check JSON structure and add custom patterns to `extract_sections()`

### Issue: Incomplete text extraction
**Cause**: Non-standard JSON structure
**Solution**: Review JSON and modify `extract_text_from_json()` to handle specific format

### Issue: LLM entity extraction fails
**Cause**: API key not set or rate limiting
**Solution**: Check `GROQ_API_KEY` environment variable, system falls back to basic extraction

## See Also

- [CURL_EXAMPLES.md](./CURL_EXAMPLES.md) - All API endpoint examples
- [USAGE.md](./USAGE.md) - General usage guide
- [README.md](./README.md) - Framework overview
