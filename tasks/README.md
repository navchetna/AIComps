# Tasks / Services

This layer contains runnable microservices for common document/text workflows (RAG-oriented building blocks). Most tasks include their own `deployment/` assets and a runnable implementation under `src/`.

## Contents

### Text

| Task | Description | Usage |
| --- | --- | --- |
| Dataprep | Prepares/cleans text for downstream workflows | [README](text/dataprep/src/README.md) |
| Retrievers | Fetches relevant context from a vector store | [README](text/retrievers/src/README.md) |
| Summarization | Summarizes long content into concise outputs | [README](text/summarization/src/README.md) |
| Tagging | Auto tag/label text content | [README](text/tagging/src/README.md) |

### Speech

| Task | Description | Usage |
| --- | --- | --- |
| ASR (Wav2vec2) | Converts speech to text | [README](speech/asr/Wav2vec2/README.md) |
| Translation (IndicTrans2) | Indic-focused translation | [README](speech/translation/IndicTrans2/README.md) |
| TTS (fastspeech2_HS) | Converts text to speech | [README](speech/text2speech/fastspeech2_HS/README.md) |
| TTS (Svara) | Svara TTS model served via vLLM | [README](speech/text2speech/svara/README.md) |

### Shared cores

Common foundations used by multiple services live under [cores](cores) (orchestration, protocol/types, storage adapters, telemetry, etc.).

## Quick start

Pick a task from the tables above and follow its README for run/config details.
