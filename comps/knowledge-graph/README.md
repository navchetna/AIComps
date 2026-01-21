## **Knowledge Graph Framework**

### **Overview**
A FastAPI-based framework that ingests documents into a Neo4j knowledge graph, using Groq LLM for entity extraction, and enables intelligent document retrieval for RAG pipelines.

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
│   │   ├── ingest.py        # /ingest endpoint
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
Use py2neo for making things easier, wherever applicable.