# cURL Examples for Knowledge Graph API

## 1. Ingest a Document

```bash
curl -X POST "http://localhost:6000/ingest" \
  -H "Content-Type: application/json" \
  -d '{
    "document_id": "python-guide-v1.0",
    "text": "This guide covers Python development best practices including API design, database integration, and testing strategies. It focuses on FastAPI framework for building modern web applications.",
    "document_type": "technical_guide",
    "version": "1.0"
  }'
```

**Response:**
```json
{
  "success": true,
  "message": "Document ingested successfully",
  "nodes_created": 8,
  "relationships_created": 12,
  "entities": {
    "entities": ["Python", "FastAPI", "API"],
    "categories": ["Development", "Web Development"],
    "tags": ["Backend", "Framework"]
  }
}
```

## 2. Query Documents

```bash
curl -X POST "http://localhost:6000/query" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Python API development with FastAPI",
    "max_documents": 5
  }'
```

**Response:**
```json
{
  "document_ids": ["python-guide-v1.0", "fastapi-tutorial-v2.1"],
  "metadata": {
    "matched_entities": ["Python", "FastAPI", "API"],
    "matched_categories": ["Development"],
    "matched_tags": ["Backend"],
    "reasoning": "Found documents with entities: Python, FastAPI, API",
    "total_matches": 2
  }
}
```

## 3. Ingest from JSON File (PDF Parser Output)

```bash
curl -X POST "http://localhost:6000/ingest_json" \
  -H "Content-Type: application/json" \
  -d @/user-ali/pdf-parser/AIComps/comps/pdf-parser/batch_processing/ALI-1768930865.1648583/ALI-1768930865.1648583_tr_121905v150200p.pdf/output/processing/output_tree.json
```

Or with a custom JSON structure:
```bash
curl -X POST "http://localhost:6000/ingest_json" \
  -H "Content-Type: application/json" \
  -d '{
    "root": {
      "content": [{
        "type": "text",
        "content": "# ETSI TR 121 905 V15.2.0 (2024-04)"
      }],
      "children": [{
        "1 Scope": {
          "content": [{
            "type": "text",
            "content": "The purpose of this report is to identify specialist technical terms..."
          }]
        },
        "2 References": {
          "content": [{
            "type": "text",
            "content": "The following documents contain provisions..."
          }]
        }
      }]
    }
  }'
```

**Response:**
```json
{
  "success": true,
  "message": "JSON document ingested successfully",
  "document_id": "extracted_root_1234567890",
  "nodes_created": 15,
  "relationships_created": 20,
  "extracted_content": {
    "scope": "The purpose of this report is to identify specialist technical terms...",
    "references": "The following documents contain provisions...",
    "sections": ["1 Scope", "2 References", "3 Terms and definitions"]
  },
  "entities": {
    "entities": ["ETSI", "technical terms", "3GPP"],
    "categories": ["Standards", "Terminology"],
    "tags": ["TR 121 905", "Vocabulary"]
  }
}
```

## 4. Health Check

```bash
curl -X GET "http://localhost:6000/health"
```

**Response:**
```json
{
  "status": "healthy"
}
```

## 5. Explore Graph (if implemented)

```bash
curl -X GET "http://localhost:6000/graph/explore?entity=Python&depth=2"
```

## Notes

- Replace `http://localhost:6000` with your actual server URL
- Make sure Neo4j and the API server are running
- Set `GROQ_API_KEY` environment variable before starting the server
- The `/ingest_json` endpoint automatically extracts text content from nested JSON structures
