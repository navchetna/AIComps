# Q/A Generation + Search Backend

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
LLM_MODEL=your-model-name
MAX_TOKENS_QUESTIONS=512
MAX_TOKENS_ANSWERS=512
MIN_QUESTION_WORD_LENGTH=5
MIN_ANSWER_WORD_LENGTH=5

# Optional: LLM-based summarization for search results
SUMMARIZE_USING_LLM=no
FINAL_ANSWER_MIN_LIMIT=30
FINAL_ANSWER_MAX_LIMIT=120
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
