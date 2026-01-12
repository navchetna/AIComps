# Docker Compose Deployment for Retriever Microservice

This directory contains Docker Compose configuration for deploying the Retriever microservice with Qdrant vector database.

## Quick Start

### 1. Setup Environment Variables

Copy the example environment file and customize it:

```bash
cp .env.example .env
```

Edit `.env` file with your specific values:
- Set `INDEX_NAME` for your Qdrant collection (default: `rag-qdrant`)
- Configure embedding dimension (default: `768`)
- Set proxy settings if needed
- Configure optional TEI embedding endpoint
- Set retriever port (default: `7000`)

### 2. Start Services

From this directory, run:

```bash
docker compose up -d
```

This will:
- Build the retriever service image from the Dockerfile
- Pull and start the Qdrant vector database
- Start the retriever service with all configured environment variables

### 3. Check Service Status

```bash
docker compose ps
```

View logs:
```bash
docker compose logs -f retriever
docker compose logs -f qdrant
```

### 4. Access Services

- **Retriever API**: `http://localhost:7000` (or your configured `RETRIEVER_PORT`)
- **Qdrant Dashboard**: `http://localhost:6333/dashboard`

## Service Details

### Qdrant Vector Database
- **Ports**: 6333 (REST API), 6334 (gRPC)
- **Health check**: Automatic health monitoring
- **Image**: `qdrant/qdrant:latest`

### Retriever Service
- **Port**: 7000 (configurable via `RETRIEVER_PORT`)
- **Image**: Built from `tasks/text/retrievers/src/Dockerfile`
- **Dependencies**: Requires Qdrant to be healthy before starting
- **IPC Mode**: Host (for better performance)

## Usage

### Health Check

```bash
curl -X GET http://localhost:7000/v1/health_check \
  -H 'Content-Type: application/json'
```

### Retrieve Documents

Generate a mock embedding and retrieve documents:

```bash
export your_embedding=$(python -c "import random; embedding = [random.uniform(-1, 1) for _ in range(768)]; print(embedding)")

curl -X POST http://localhost:7000/v1/retrieval \
  -H 'Content-Type: application/json' \
  -d '{
    "text": "Can LLMs generate ideas?",
    "embedding": '"${your_embedding}"',
    "qdrant_host": "qdrant",
    "qdrant_port": 6333
  }' | jq
```

### Retrieve from Specific Collection

```bash
export your_embedding=$(python -c "import random; embedding = [random.uniform(-1, 1) for _ in range(768)]; print(embedding)")

curl -X POST http://localhost:7000/v1/retrieval \
  -H 'Content-Type: application/json' \
  -d '{
    "text": "Can LLMs generate ideas?",
    "embedding": '"${your_embedding}"',
    "collection_name": "your-custom-collection",
    "qdrant_host": "qdrant",
    "qdrant_port": 6333
  }' | jq
```

### Retrieve with Custom Parameters

```bash
export your_embedding=$(python -c "import random; embedding = [random.uniform(-1, 1) for _ in range(768)]; print(embedding)")

curl -X POST http://localhost:7000/v1/retrieval \
  -H 'Content-Type: application/json' \
  -d '{
    "text": "Can LLMs generate ideas?",
    "embedding": '"${your_embedding}"',
    "collection_name": "your-collection",
    "qdrant_host": "qdrant",
    "qdrant_port": 6333,
    "search_type": "similarity",
    "k": 10
  }' | jq
```

> **Note:** When making requests from outside Docker, use `localhost` for `qdrant_host`. When making requests from within Docker containers, use `qdrant` as the hostname.

> **Note:** If you have configured `TEI_EMBEDDING_ENDPOINT`, the `embedding` parameter becomes optional, and the service will generate embeddings automatically from the input text.

## Stopping Services

```bash
docker compose down
```

To also remove volumes:
```bash
docker compose down -v
```

## Rebuilding Services

If you make changes to the code, rebuild the retriever service:

```bash
docker compose build retriever
docker compose up -d
```

## Troubleshooting

### Check Logs
```bash
docker compose logs -f
```

### Verify Qdrant Connection
```bash
docker exec -it qdrant-vectordb wget -O- http://localhost:6333/health
```

### Access Retriever Container
```bash
docker exec -it retriever-qdrant-server bash
```

### Test Retriever Health
```bash
docker exec -it retriever-qdrant-server curl http://localhost:7000/v1/health_check
```

## Network Configuration

The services communicate over a dedicated bridge network (`retriever-network`). When making API calls:
- **From host machine**: Use `localhost` for both services
- **Between containers**: Use service names (`qdrant`, `retriever`)
- **From external services**: Use appropriate hostname/IP

## Environment Variables Reference

| Variable | Default | Description |
|----------|---------|-------------|
| `INDEX_NAME` | `rag-qdrant` | Qdrant collection name |
| `EMBED_DIMENSION` | `768` | Embedding vector dimension |
| `RETRIEVER_PORT` | `7000` | Retriever service port |
| `EMBED_MODEL` | `BAAI/bge-base-en-v1.5` | Embedding model |
| `TEI_EMBEDDING_ENDPOINT` | (empty) | Optional remote embedding endpoint |
| `HF_TOKEN` | (empty) | HuggingFace token (optional) |
| `http_proxy` | (empty) | HTTP proxy settings |
| `https_proxy` | (empty) | HTTPS proxy settings |
| `no_proxy` | `localhost,127.0.0.1` | No proxy hosts |

## Integration with Dataprep

If you're using the Dataprep service to ingest documents, ensure both services use the same:
- Qdrant instance (or configure network connectivity)
- Collection name (`INDEX_NAME` / `COLLECTION_NAME`)
- Embedding dimension

Example workflow:
1. Start Qdrant and Dataprep services
2. Ingest documents using Dataprep
3. Start Retriever service (or ensure it's running)
4. Query documents using Retriever

## Advanced Configuration

### Using External Qdrant Instance

If you have an external Qdrant instance, you can remove the `qdrant` service from compose.yaml and configure the retriever to connect to it by passing the host/port in API requests.

### Custom Port Mapping

To run on a different port:
```bash
export RETRIEVER_PORT=8080
docker compose up -d
```

The service will be available at `http://localhost:8080`
