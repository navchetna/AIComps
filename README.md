# AI Reusable Components

Production‑ready, modular AI components to accelerate document and text processing workflows. This monorepo organizes components by layers (input handling, model serving, tasks/services, reusable comps, and models) and provides containerized, API‑driven building blocks you can assemble into end‑to‑end applications.

## Requirements

- Docker (for containerized runs)
- Python 3.10+

## What's Inside

| Layer | Purpose | Notes | Usage |
| --- | --- | --- | --- |
| [Input Handlers](input-handlers/README.md) | Ingest and prepare inputs (PDFs) | PDF parsing services + DocFlow viewer | [README](input-handlers/README.md) |
| [Model Serving](model-serving/README.md) | LLM and model inference services | Serving engines: Groq, vLLM, Ollama | [README](model-serving/README.md) |
| [Tasks/Services](tasks/README.md) | Domain tasks (dataprep, retrievers, summarization, tagging, speech) | Each task has its own Dockerfile/requirements | [README](tasks/README.md) |
| [Models](models/README.md) | Embedding and reranking microservices | Multiple backend options: OVMS, TEI | [README](models/README.md) |
| [Comps](comps/README.md) | Reusable standalone utilities and microservices | Knowledge graph, vector store | [README](comps/README.md) |

Here's what each of the layers include, with links to the relevant READMEs.

---
## Installation

To use these components as a package in your projects, install AIComps in editable mode:

```bash
cd AIComps/
uv pip install -e .
```

After installation, you can navigate into any of the layers (input-handlers, model-serving, tasks, comps) and follow their respective READMEs for detailed usage instructions and setup.

---
## [Input Handlers](input-handlers/README.md)

| Component | Description | Usage |
| --- | --- | --- |
| PDF Pipeline API (Docling, async) | Asynchronous PDF → Markdown/Tree/Figures service backed by a VLM; submit a PDF, poll a `task_id`, download artifacts. Ships with Docker Compose and Kubernetes manifests | [README](input-handlers/pdf/parsers/docling/async/README.md) |
| PDF Parser (Docling, sync) | Synchronous Docling VLM pipeline for one-off PDF parsing | [README](input-handlers/pdf/parsers/docling/sync/README.md) |
| PDF Parser (Marker) | Parse PDFs into structured output using Marker | [README](input-handlers/pdf/parsers/marker/README.md) |
| DocFlow (PDF Viewer) | Document management system to browse parsed content, with authentication, role/group-based access control, admin panel, and dark mode. Production deployment via Docker + nginx under [install/](input-handlers/pdf/viewer/install) | [README](input-handlers/pdf/viewer/README.md) |

---

## [Model Serving](model-serving/README.md)

| Service | Description | Usage |
| --- | --- | --- |
| Groq | Lightweight HTTP service for LLM inference via Groq | [README](model-serving/groq/README.md) |
| vLLM | A **high-throughput** framework designed for LLM inference and serving | [README](model-serving/vLLM/README.md) |
| Ollama | Open-source platform designed to run large language models **locally** | [README](model-serving/ollama/README.md) |

---

## [Tasks / Services](tasks/README.md)

These are microservices for common RAG/text workflows. Each subfolder contains `Dockerfile`, `requirements`, and a runnable entrypoint in `src/`.

### - Text

| Task | Description | Usage |
| --- | --- | --- |
| Dataprep | Prepares/cleans text for downstream RAG | [README](tasks/text/dataprep/src/README.md) |
| Retrievers | Retriever microservice to fetch context from the vector DB | [README](tasks/text/retrievers/src/README.md) |
| Summarization | Summarize long content into concise outputs | [README](tasks/text/summarization/src/README.md) |
| Tagging | Auto tag/label text content | [README](tasks/text/tagging/src/README.md) |


### - Speech

| Task | Description | Usage |
| --- | --- | --- |
| ASR (Audio-Speech-Recognition) | Convert speech to text | [README](tasks/speech/asr/Wav2vec2/README.md) |
| Translation | For Indic translations | [README](tasks/speech/translation/IndicTrans2/README.md) |
| TTS (FastSpeech2) | Convert text to speech | [README](tasks/speech/text2speech/fastspeech2_HS/README.md) |
| TTS (Svara) | Svara TTS model served via vLLM | [README](tasks/speech/text2speech/svara/README.md) |

### - Images

| Task | Description | Usage |
| --- | --- | --- |
| Scene Description | Use vision models to describe content from images | - |

### - Video

| Task | Description | Usage |
| --- | --- | --- |
| Coming Soon | - | - |

<!-- Additional foundations for services live under [tasks/cores](tasks/cores):

| Subsystem | Path | Purpose |
| --- | --- | --- |
| Orchestration (Mega) | [tasks/cores/mega](tasks/cores/mega) | Service orchestration, configs, CLI, and HTTP helpers |
| Protocol & Data | [tasks/cores/proto](tasks/cores/proto) | Shared API protocol utilities and docarray helpers |
| MCP Client | [tasks/cores/mcp](tasks/cores/mcp) | Model Context Protocol client + tooling | -->
<!-- | Storage Adapters | [tasks/cores/storages](tasks/cores/storages) | Adapters for Redis, MongoDB, ArangoDB, etc. | -->


---

## [Comps](comps/README.md)

Reusable, standalone utilities and microservices that can be composed into larger workflows.

| Component | Description | Usage |
| --- | --- | --- |
| Knowledge Graph | FastAPI framework that ingests documents into a Neo4j knowledge graph (Groq LLM for entity extraction) for RAG retrieval | [README](comps/knowledge-graph/README.md) |
| Vector Store | Qdrant instance manager API + cleanup job, with Dockerfiles and Kubernetes manifests | [README](comps/vector-store/README.md) |

---

## [Models](models/README.md)

Microservices for semantic search and RAG workflows, providing embedding generation and document reranking capabilities.

| Service | Description | Usage |
| --- | --- | --- |
| Embeddings | Convert text into vector embeddings using OVMS or TEI backends | [README](models/embeddings/README.md) |
| Rerankings | Reorder retrieved documents by semantic relevance to a query | [README](models/rerankings/README.md) |

---
