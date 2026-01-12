# Docker Compose Deployment for Dataprep Microservice

This directory contains Docker Compose configuration for deploying the Dataprep microservice with Qdrant vector database.

## Quick Start

### 1. Setup Environment Variables

Copy the example environment file and customize it:

```bash
cp .env.example .env
```

Edit `.env` file with your specific values:
- Set `HOME` to your home directory path
- Configure LLM service endpoints (host, port, model ID)
- Set proxy settings if needed
- Configure other optional parameters

### 2. Start Services

From this directory, run:

```bash
docker compose up -d
```

This will:
- Build the dataprep service image from the Dockerfile
- Pull and start the Qdrant vector database
- Start the dataprep service with all configured environment variables

### 3. Check Service Status

```bash
docker compose ps
```

View logs:
```bash
docker compose logs -f dataprep
docker compose logs -f qdrant
```

### 4. Access Services

- **Dataprep API**: `http://localhost:5000` (or your configured `DATAPREP_PORT`)
- **Qdrant Dashboard**: `http://localhost:6333/dashboard`

## Service Details

### Qdrant Vector Database
- **Ports**: 6333 (REST API), 6334 (gRPC)
- **Health check**: Automatic health monitoring
- **Image**: `qdrant/qdrant:latest`

### Dataprep Service
- **Port**: 5000 (configurable via `DATAPREP_PORT`)
- **Image**: Built from `tasks/text/dataprep/src/Dockerfile`
- **Volume**: `$HOME/pdf-results` mounted to `/home/user/pdf-results`
- **Dependencies**: Requires Qdrant to be healthy before starting

## Usage

### Ingest Documents

```bash
curl -X POST \
    -H "Content-Type: multipart/form-data" \
    -F "filename=your_document.pdf" \
    -F "qdrant_host=qdrant" \
    -F "qdrant_port=6333" \
    -F "user=your_username" \
    http://localhost:5000/v1/dataprep/ingest
```

With custom collection:
```bash
curl -X POST \
    -F "filename=your_document.pdf" \
    -F "qdrant_host=qdrant" \
    -F "qdrant_port=6333" \
    -F "user=your_username" \
    -F "collection_name=my_collection" \
    http://localhost:5000/v1/dataprep/ingest
```

### Health Check

```bash
curl http://localhost:5000/v1/health_check
```

## Stopping Services

```bash
docker compose down
```

To also remove volumes:
```bash
docker compose down -v
```

## Rebuilding Services

If you make changes to the code, rebuild the dataprep service:

```bash
docker compose build dataprep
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

### Access Dataprep Container
```bash
docker exec -it dataprep-qdrant-server bash
```

## Network Configuration

The services communicate over a dedicated bridge network (`dataprep-network`). When making API calls from within containers:
- Use `qdrant` as the hostname for Qdrant service
- Use `dataprep` as the hostname for Dataprep service

## Environment Variables Reference

| Variable | Default | Description |
|----------|---------|-------------|
| `COLLECTION_NAME` | `rag-qdrant` | Qdrant collection name |
| `DATAPREP_PORT` | `5000` | Dataprep service port |
| `LLM_SERVER_HOST_IP` | `localhost` | LLM service host |
| `LLM_SERVER_PORT` | `8000` | LLM service port |
| `LLM_MODEL_ID` | `llama-3.1-8b-instant` | LLM model identifier |
| `OUTPUT_DIR` | `/home/user/pdf-results` | Container path for parsed documents |
| `EMBED_MODEL` | `BAAI/bge-base-en-v1.5` | Embedding model |
| `TEI_EMBEDDING_ENDPOINT` | (empty) | Optional remote embedding endpoint |
| `HF_TOKEN` | (empty) | HuggingFace token (required if using TEI) |
