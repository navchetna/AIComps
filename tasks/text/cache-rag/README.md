# RAG with Cache

<img width="554" height="313" alt="image" src="https://github.com/user-attachments/assets/a619d8cb-37b8-40f5-8f74-e4320248dda9" />


## 1) Python setup
- Install Python 3.10+.
- (Recommended) Create and activate a virtual environment:
  - Windows PowerShell:
    - `python -m venv .venv`
    - `.\.venv\Scripts\Activate.ps1`
  - Linux/macOS (bash/zsh):
    - `python3 -m venv .venv`
    - `source .venv/bin/activate`

## 2) Environment variables (.env)
Create a `.env` file at the repo root with at least:

```
LLM_BASE_URL=http://localhost:8070
LLM_MODEL=meta-llama/Llama-3.1-8B-Instruct
RETRIEVAL_API_URL=http://localhost:7000/v1/retrieval
RETRIEVAL_COLLECTION_NAME=chat
TOP_K_CHUNK=3
PDF_FOLDER=pdfs
QA_FOLDER=base_qa
LIVE_QA_FOLDER=live_qa
LIVE_QA_RETENTION_HOURS=24
LIVE_QA_CACHING=yes
QUESTIONS_PER_PAGE=10
SIMILARITY_THRESHOLD=0.6
TOP_N_RESULTS=4
FINAL_ANSWER_LIMIT=3  
MAX_TOKENS_QUESTIONS_GENERATOR=1000
MAX_TOKENS_ANSWERS_GENERATOR=5000
MIN_QUESTION_GENERATOR_WORD_LENGTH=5
MIN_ANSWER_GENERATOR_WORD_LENGTH=10
MAX_QUESTION_GENERATOR_WORD_LENGTH=20
MAX_ANSWER_GENERATOR_WORD_LENGTH=30
SUMMARIZE_CACHE_USING_LLM=no
FINAL_ANSWER_MIN_WORD_LENGTH=10
FINAL_ANSWER_MAX_WORD_LENGTH=50
```

## 3) Install requirements
```
pip install -r requirements.txt
```
Linux/macOS note: if `pip` maps to Python 2, use:
```
python3 -m pip install -r requirements.txt
```

## 4) Run the app
```
uvicorn app.main:app --reload
```
Linux/macOS note: if `uvicorn` is not found, use:
```
python3 -m uvicorn app.main:app --reload
```
Open http://localhost:8000/docs for interactive API docs.

## 5) Folders
- `pdfs/`: place input PDFs here.
- `base_qa/`: generated Q/A CSVs (schema: `question`, `semantic_question`, `answer`, `count`).
- `live_qa/`: live query logs.

## 6) API overview
### POST /api/qa-generation/
Generates Q/A pairs from a PDF.
- **Body**: `{"pdf_name": "filename.pdf"}`
- **Flow**: read PDF → call LLM → save CSV under `base_qa/`.

### POST /api/qa-search/
Searches existing Q/A pairs using semantic similarity.
- **Body**: `{"query": "your question"}`
- **Behavior**: loads CSVs, finds similar questions, increments `count` for matches.
- **Optional**: if `SUMMARIZE_USING_LLM=yes`, the top answers are summarized by the LLM.

## 7) Quick test
1. Drop a PDF into `pdfs/`.
2. Call `/api/qa-generation/` with its filename.
3. Query `/api/qa-search/` with a natural-language question.

## 8) Notes
- The LLM service must be running at `LLM_BASE_URL` with `/v1/chat/completions` support.
- All LLM prompts expect JSON-only responses for robust parsing.




