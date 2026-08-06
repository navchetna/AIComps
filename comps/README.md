# Reusable Comps

This layer contains reusable, standalone utilities and microservices that can be composed into larger workflows.

## Contents

| Component | Description | Docs | Path |
| --- | --- | --- | --- |
| Knowledge Graph | FastAPI framework that ingests documents into a Neo4j knowledge graph (Groq LLM for entity extraction) for RAG retrieval | [README](knowledge-graph/README.md) | [knowledge-graph](knowledge-graph) |
| Vector Store | Qdrant instance manager API + cleanup job (Dockerfiles + Kubernetes manifests) | [README](vector-store/README.md) | [vector-store](vector-store) |

## Notes

Start with the linked docs above; each component is intended to run independently.
