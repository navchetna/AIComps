# LLM service configuration for table description
export LLM_SERVER_HOST_IP=10.0.224.193
export LLM_SERVER_PORT=9000
export LLM_MODEL_ID=llama-3.1-8b-instant

# Qdrant vector database configuration
export QDRANT_HOST=10.0.224.193
export QDRANT_PORT=6333

# Embedding model configuration
export EMBED_MODEL=BAAI/bge-base-en-v1.5

# PDF Parser results directory
# Docker deployment - "user"
# Local deployment - "<your_username>"
export OUTPUT_DIR=/home/<your_username>/pdf-results