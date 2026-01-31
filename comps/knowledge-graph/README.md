## **Knowledge Graph Framework**

### **Overview**
A FastAPI-based framework that ingests documents into a Neo4j knowledge graph, using Groq LLM for entity extraction, and enables intelligent document retrieval for RAG pipelines.

![Neo4j Aura DB Screenshot](./assets/kg_example2.png)
*Screenshot of Neo4j Aura DB*

### **Core Architecture**
```
FastAPI Server → Neo4j Graph DB → Groq LLM API → Qdrant Vector Store (external)
```

### **Endpoints**

#### **1. POST `/ingest`**
**Input:**
```json
{
  "document_id": "python-guide-v1.0",
  "text": "This guide covers Python development...",
  "document_type": "technical_guide"
}
```

**Process:**
1. Calls Groq LLM with prompt template to extract entities/relationships
2. Creates/updates nodes in Neo4j:
   - `Document` node with version info
   - `Entity`, `Category`, `Tag` nodes
   - Relationships: `RELATES_TO`, `BELONGS_TO`, `TAGGED_WITH`, `VERSION_OF`
3. Returns created node/relationship counts

#### **2. POST `/query`**
**Input:**
```json
{
  "query": "documents about Python and APIs",
  "max_documents": 5
}
```

**Process:**
1. Rule-based entity extraction from query
2. Graph traversal to find relevant document IDs
3. Returns:
```json
{
  "document_ids": ["python-guide-v1.0", "api-patterns-v2.0"],
  "metadata": {
    "matched_entities": ["Python", "APIs"],
    "matched_categories": ["Development"],
    "matched_tags": ["Backend"],
    "reasoning": "Found 2 documents related to Python, APIs"
  }
}
```

#### **3. GET `/graph/explore`**
Visual exploration endpoint (returns subgraph for UI display)

### **Graph Schema**
```cypher
// Nodes
(:Document {id: string, version: string, type: string})
(:Entity {id: string, name: string})
(:Category {id: string, name: string})
(:Tag {id: string, name: string})

// Legacy nodes (backward compatibility)
(:BaseStationType {id: string, name: string})
(:Standard {id: string, name: string})
(:TestType {id: string, name: string})

// Relationships
(:Document)-[:RELATES_TO]->(:Entity)
(:Document)-[:BELONGS_TO]->(:Category)
(:Document)-[:TAGGED_WITH]->(:Tag)
(:Document)-[:VERSION_OF]->(:Document)

// Legacy relationships (backward compatibility)
(:Document)-[:APPLIES_TO]->(:BaseStationType)
(:Document)-[:REFERENCES]->(:Standard)
(:Document)-[:COVERS_TEST]->(:TestType)
```

### **LLM Prompt Template**
```text
Extract entities and relationships from the document text.

Text: {document_text}

Return JSON with:
{
  "entities": ["Entity1", "Entity2", "Entity3"],
  "categories": ["Category A", "Category B"],
  "tags": ["Tag1", "Tag2"],
  "relationships": [
    {"source": "Document", "target": "Entity1", "type": "RELATES_TO"},
    {"source": "Document", "target": "Category A", "type": "BELONGS_TO"}
  ]
}

Example output for reference:
{
  "entities": ["Python", "FastAPI", "Docker"],
  "categories": ["Backend Development", "Containerization"],
  "tags": ["API", "Web Framework"],
  "relationships": [
    {"source": "Document", "target": "Python", "type": "USES"},
    {"source": "Document", "target": "Backend Development", "type": "BELONGS_TO"}
  ]
}
```

### **Project Structure**
```
knowledge-graph/
├── app/
│   ├── main.py              # FastAPI app
│   ├── graph/
│   │   ├── client.py        # Neo4j connection
│   │   └── queries.py       # Cypher queries
│   ├── llm/
│   │   └── extractor.py     # Groq LLM integration
│   ├── endpoints/
│   │   ├── ingest.py        # /ingest endpoint (single text)
│   │   ├── ingest_json.py   # /ingest_json endpoint (JSON data)
│   │   ├── ingest_file.py   # /ingest_file endpoint (consolidated .txt)
│   │   └── query.py         # /query endpoint
│   └── utils/
│       └── entity_extractor.py # Rule-based extraction
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

### **Environment Variables**
```env
NEO4J_URI=bolt://localhost:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=password
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=mixtral-8x7b-32768  # or llama3-70b-8192
```

### **Installation & Usage**

#### **Docker (Recommended)**
```bash
# Set up environment
cp .env.example .env
# Edit .env with your GROQ_API_KEY

# Start services
docker-compose up -d

# Access API
# http://localhost:6000/docs
```

#### **Local Development**
```bash
# Install dependencies
pip install -r requirements.txt

# Start Neo4j (separately)
# Then run the app
uvicorn app.main:app --reload
```

### **API Usage Examples**

#### **1. Ingest Plain Text Document**
Extract entities from plain text using LLM:

```bash
curl -X POST "http://localhost:6000/ingest" \
  -H "Content-Type: application/json" \
  -d '{
    "document_id": "python-guide-v1.0",
    "text": "This guide covers Python development with FastAPI framework for building REST APIs. It includes best practices for authentication, database integration with PostgreSQL, and deployment using Docker containers.",
    "document_type": "technical_guide"
  }'
```

**Response:**
```json
{
  "success": true,
  "message": "Document ingested successfully",
  "document_id": "python-guide-v1.0",
  "nodes_created": 8,
  "relationships_created": 7
}
```

#### **2. Ingest Structured JSON Document**
Process JSON documents (e.g., from PDF parsers):

```bash
curl -X POST "http://localhost:6000/ingest_json" \
  -H "Content-Type: application/json" \
  -d '{
    "document_id": "api-spec-2024",
    "document_type": "specification",
    "json_data": {
      "title": "REST API Specification",
      "sections": [
        {
          "heading": "Authentication",
          "content": "API uses OAuth 2.0 for authentication with JWT tokens."
        },
        {
          "heading": "Endpoints",
          "content": "Available endpoints include /users, /products, and /orders."
        }
      ],
      "metadata": {
        "author": "Tech Team",
        "date": "2024-01-15"
      }
    }
  }'
```

**Response:**
```json
{
  "success": true,
  "message": "JSON document ingested successfully",
  "document_id": "api-spec-2024",
  "nodes_created": 6,
  "relationships_created": 5,
  "extracted_content": {
    "full_text": "REST API Specification...",
    "sections": ["Authentication", "Endpoints"]
  },
  "entities": {
    "entities": ["OAuth 2.0", "JWT", "REST API"],
    "categories": ["API", "Security"],
    "tags": ["authentication", "endpoints"]
  }
}
```

#### **3. Ingest JSON from File**
Upload and process JSON files:

```bash
curl -X POST "http://localhost:6000/ingest_json_file" \
  -H "Content-Type: multipart/form-data" \
  -F "file=@document.json" \
  -F "document_type=technical_document"
```

#### **4. Ingest Consolidated Summary File**
Upload a `.txt` file containing summaries of multiple documents. The LLM will extract document IDs, entities, and relationships for all documents in the file:

```bash
curl -X POST "http://localhost:6000/ingest_file" \
  -F "file=@consolidated_summary.txt"
```

**Use Case:**
This endpoint is designed for bulk ingestion when you have pre-processed multiple documents and consolidated their summaries (including document IDs, base station types, standards, references, etc.) into a single `.txt` file.

**Example Input File Format:**
```text
CONFORMANCE TESTING DOCUMENTS
==============================

Document 1: ETSI TS 136 141
   Title: "Evolved Universal Terrestrial Radio Access (E-UTRA); Base Station (BS) conformance testing"
   Applies to Base Station Types: Macro Cell Base Station, Metropolitan Base Station
   Current Version: v17.5.0 (2023-04)
   Document Type: Technical Specification
   Status: Published

Document 2: ETSI TS 138 141-1
   Title: "5G; NR; Base Station (BS) conformance testing Part 1: Conducted conformance testing"
   Applies to Base Station Types: Massive MIMO Base Station, Small Cell Base Station
   Current Version: v18.2.0 (2024-07)
   References: ETSI TR 121 905, ETSI TS 138 300
   ...
```

**Response:**
```json
{
  "success": true,
  "message": "Successfully ingested 20 documents from consolidated_summary.txt",
  "documents_processed": 20,
  "total_nodes_created": 150,
  "total_relationships_created": 200,
  "documents": [
    {
      "document_id": "ETSI_TS_136_141",
      "title": "Evolved Universal Terrestrial Radio Access (E-UTRA); Base Station (BS) conformance testing",
      "nodes_created": 8,
      "relationships_created": 12
    },
    {
      "document_id": "ETSI_TS_138_141-1",
      "title": "5G; NR; Base Station (BS) conformance testing Part 1",
      "nodes_created": 7,
      "relationships_created": 10
    }
  ]
}
```

**Process:**
1. Reads the uploaded `.txt` file
2. Uses a specialized LLM prompt to extract all documents with their:
   - Document IDs and titles
   - Document types and versions
   - Base station types they apply to
   - References to other documents
   - Entities, categories, and tags
3. Creates nodes for all base station types first
4. Creates document nodes with extracted metadata
5. Creates relationships (APPLIES_TO, REFERENCES, DEFINES, BELONGS_TO, TAGGED_WITH)
6. Returns per-document and aggregate statistics
```

**Response:**
```json
{
  "success": true,
  "message": "File processed successfully",
  "document_id": "document-20240115-abc123",
  "nodes_created": 12,
  "relationships_created": 10
}
```

#### **4. Query Documents**
Search for relevant documents using natural language:

```bash
curl -X POST "http://localhost:6000/query" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "documents about Python and APIs",
    "max_documents": 5
  }'
```

**Response:**
```json
{
  "document_ids": [
    "python-guide-v1.0",
    "api-spec-2024",
    "rest-api-tutorial-v2.0"
  ],
  "metadata": {
    "matched_entities": ["Python", "REST API", "FastAPI"],
    "matched_categories": ["Backend Development", "API"],
    "matched_tags": ["authentication", "web framework"],
    "reasoning": "Found 3 documents related to Python, REST API, FastAPI. Matched categories: Backend Development, API. Matched tags: authentication, web framework.",
    "total_matches": 3
  }
}
```

#### **5. Query with Specific Filters**
Search using domain-specific terminology:

```bash
curl -X POST "http://localhost:6000/query" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "5G NR base station specifications for testing",
    "max_documents": 10
  }'
```

**Response:**
```json
{
  "document_ids": [
    "5g-spec-v3.0",
    "base-station-guide-v2.1"
  ],
  "metadata": {
    "matched_entities": ["5G NR", "base station"],
    "matched_categories": ["Wireless", "Testing"],
    "matched_tags": ["specifications"],
    "reasoning": "Found 2 documents related to 5G NR, base station. Matched categories: Wireless, Testing.",
    "total_matches": 2
  }
}
```

#### **6. Health Check**
Verify service status:

```bash
curl -X GET "http://localhost:6000/health"
```

**Response:**
```json
{
  "status": "healthy",
  "neo4j": "connected",
  "groq": "configured"
}
```

#### **7. Explore Graph Structure**
Get subgraph for visualization:

```bash
curl -X GET "http://localhost:6000/graph/explore?limit=50"
```

**Response:**
```json
{
  "nodes": [
    {
      "id": "python-guide-v1.0",
      "label": "Document",
      "properties": {
        "type": "technical_guide",
        "version": "v1.0"
      }
    },
    {
      "id": "python",
      "label": "Entity",
      "properties": {
        "name": "Python"
      }
    }
  ],
  "relationships": [
    {
      "source": "python-guide-v1.0",
      "target": "python",
      "type": "RELATES_TO"
    }
  ]
}
```

#### **8. Batch Ingestion**
Process multiple documents:

```bash
# Create a script for batch processing
for file in documents/*.json; do
  curl -X POST "http://localhost:6000/ingest_json_file" \
    -F "file=@$file" \
    -F "document_type=technical_document"
  echo "Processed $file"
  sleep 1
done
```

### **Key Features**
- **LLM-Powered Extraction**: Automatic entity/relationship extraction using Groq
- **Flexible Schema**: Supports both general-purpose and domain-specific entities
- **Document Versioning**: Automatic `VERSION_OF` relationship creation
- **Latest Version Resolution**: Query endpoint always returns latest document versions
- **Rule-based Query Parsing**: No LLM in query path for reliability
- **Metadata-rich Responses**: Includes reasoning for retrieved documents
- **Docker Ready**: Full Docker Compose setup included
- **Backward Compatible**: Supports legacy entity types for existing data


---
