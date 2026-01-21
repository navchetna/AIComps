# Knowledge Graph Framework

A FastAPI-based knowledge graph framework for document ingestion and intelligent retrieval using Neo4j, Groq LLM, and graph traversal.

## Quick Start

### Prerequisites
- Docker & Docker Compose (recommended)
- OR: Python 3.8+ and Neo4j Database
- Groq API Key

### Installation with Docker (Recommended)

```bash
# Clone/navigate to the directory
cd knowledge-graph

# Configure environment
cp .env.example .env
# Edit .env and set your GROQ_API_KEY

# Start all services
docker-compose up -d
```

The API will be available at `http://localhost:6000`
Neo4j Browser: `http://localhost:7474`

### Local Installation

```bash
# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your credentials

# Start the server (Neo4j must be running)
uvicorn app.main:app --reload
```

### Configuration

Edit `.env` file:
```env
NEO4J_URI=bolt://localhost:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your_password
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=mixtral-8x7b-32768
```

### Running the Server

```bash
uvicorn app.main:app --reload
```

The API will be available at `http://localhost:6000`

### API Documentation

Interactive API docs: `http://localhost:6000/docs`

## Project Structure

```
knowledge-graph/
├── app/
│   ├── main.py              # FastAPI application
│   ├── graph/
│   │   ├── client.py        # Neo4j connection & operations
│   │   └── queries.py       # Cypher queries
│   ├── llm/
│   │   └── extractor.py     # Groq LLM integration
│   ├── endpoints/
│   │   ├── ingest.py        # Document ingestion
│   │   └── query.py         # Document retrieval
│   └── utils/
│       └── entity_extractor.py # Rule-based extraction
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
├── example_usage.py
├── DOCKER.md
└── README.md
```

## API Endpoints

### POST `/ingest`
Ingest documents into the knowledge graph.

**Request:**
```json
{
  "document_id": "python-guide-v1.0",
  "text": "This guide covers Python development with FastAPI...",
  "document_type": "technical_guide"
}
```

**Response:**
```json
{
  "success": true,
  "message": "Successfully ingested document python-guide-v1.0",
  "nodes_created": 8,
  "relationships_created": 7,
  "entities": {...}
}
```

### POST `/query`
Query for relevant documents.

**Request:**
```json
{
  "query": "documents about Python and APIs",
  "max_documents": 5
}
```

**Response:**
```json
{
  "document_ids": ["python-guide-v1.0", "api-patterns-v2.0"],
  "metadata": {
    "matched_entities": ["Python", "APIs"],
    "matched_categories": ["Development"],
    "matched_tags": ["Backend"],
    "reasoning": "Found documents related to Python, APIs"
  }
}
```

### GET `/graph/explore`
Explore the knowledge graph structure.

### GET `/health`
Health check endpoint.

## Graph Schema

### Nodes
- `Document`: {id, version, type, text}
- `Entity`: {id, name} - General-purpose entities
- `Category`: {id, name} - Document categories
- `Tag`: {id, name} - Document tags

**Legacy Nodes (backward compatibility):**
- `BaseStationType`: {id, name}
- `Standard`: {id, name}
- `TestType`: {id, name}

### Relationships
- `RELATES_TO`: Document → Entity
- `BELONGS_TO`: Document → Category
- `TAGGED_WITH`: Document → Tag
- `VERSION_OF`: Document → Document (older version)

**Legacy Relationships:**
- `APPLIES_TO`: Document → BaseStationType
- `REFERENCES`: Document → Standard
- `COVERS_TEST`: Document → TestType

## Usage Examples

See `example_usage.py` for complete examples:

```bash
python example_usage.py
```

### Example: Ingest a Document

```python
import requests

document = {
    "document_id": "python-guide-v1.0",
    "text": "This guide covers Python development with FastAPI...",
    "document_type": "technical_guide"
}

response = requests.post("http://localhost:6000/ingest", json=document)
print(response.json())
```

### Example: Query Documents

```python
query = {
    "query": "documents about Python and APIs",
    "max_documents": 5
}

response = requests.post("http://localhost:6000/query", json=query)
print(response.json())
```

## Docker Usage

See [DOCKER.md](DOCKER.md) for detailed Docker deployment instructions.

```bash
# Start all services
docker-compose up -d

# View logs
docker-compose logs -f app

# Stop services
docker-compose down
```

## Features

- ✅ **LLM-Powered Entity Extraction**: Uses Groq LLM to extract entities and relationships
- ✅ **Graph-Based Storage**: Neo4j for efficient relationship traversal
- ✅ **Flexible Schema**: Supports both general-purpose and domain-specific entities
- ✅ **Intelligent Retrieval**: LLM-powered query parsing for accuracy
- ✅ **Version Management**: Automatic version tracking and resolution
- ✅ **Metadata-Rich Responses**: Includes reasoning for retrieved documents
- ✅ **Easy Integration**: RESTful API with FastAPI
- ✅ **Graph Exploration**: Visual exploration capabilities
- ✅ **Docker Ready**: Complete Docker Compose setup
- ✅ **Backward Compatible**: Supports legacy entity types

## Development

### Running Tests
```bash
pytest tests/
```

### Code Formatting
```bash
black app/
```

### Linting
```bash
flake8 app/
```

## License

MIT

## Support

For issues and questions, please open an issue on the project repository.
