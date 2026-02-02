"""
Main FastAPI application for Q/A backend.
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from dotenv import dotenv_values, load_dotenv
import os
import pandas as pd
import datetime
import logging

from .utils import log_startup_info
from .pdf_processor import extract_text_from_pdf, get_pdf_pages
from .qa_generator import generate_questions_from_text, generate_qa_pairs
from .llm_client import call_llm_api
from .data_manager import load_qa_data, increment_count, search_live_qa_cache
from .search_engine import search_similar_questions
from .summarizer import summarize_with_llm
from .live_qa_stamp import store_and_cleanup

load_dotenv()

# In-memory cache for Q/A data and file mtimes
import threading
qa_data_cache = None
qa_data_cache_mtime = None
qa_data_cache_lock = threading.Lock()
qa_folder_last = None

def get_cached_qa_data(qa_folder):
    """Load Q/A data from disk only if files have changed, else use cache."""
    global qa_data_cache, qa_data_cache_mtime, qa_data_cache_lock, qa_folder_last
    with qa_data_cache_lock:
        # If folder changed, clear cache
        if qa_folder != qa_folder_last:
            qa_data_cache = None
            qa_data_cache_mtime = None
            qa_folder_last = qa_folder
        # Get latest mtime of all files in folder
        try:
            files = [os.path.join(qa_folder, f) for f in os.listdir(qa_folder) if f.endswith('.csv')]
            if not files:
                qa_data_cache = []
                qa_data_cache_mtime = None
                return []
            latest_mtime = max(os.path.getmtime(f) for f in files)
        except Exception as e:
            logger.error(f"Error checking Q/A folder mtimes: {e}")
            return load_qa_data(qa_folder)
        # If cache is valid, return it
        if qa_data_cache is not None and qa_data_cache_mtime == latest_mtime:
            return qa_data_cache
        # Else reload
        qa_data_cache = load_qa_data(qa_folder)
        qa_data_cache_mtime = latest_mtime
        return qa_data_cache

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Q/A Backend", version="1.0.0")

# Resolve folders relative to repo root so app works from any CWD
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

def resolve_path(path_value: str) -> str:
    if not path_value:
        return REPO_ROOT
    if os.path.isabs(path_value):
        return os.path.normpath(path_value)
    return os.path.normpath(os.path.join(REPO_ROOT, path_value))

def normalize_yes_no(value, default="no"):
    if value is None:
        return default
    if isinstance(value, str):
        return value.strip().strip('"').strip("'").lower()
    return str(value).strip().strip('"').strip("'").lower()

class PDFRequest(BaseModel):
    pdf_name: str

class SearchRequest(BaseModel):
    query: str

@app.post("/api/qa-generation/")
async def generate_qa_from_pdf(request: PDFRequest):
    start_time = datetime.datetime.now()
    """Generate Q/A pairs from PDF file in the configured folder."""
    logger.info("############################################################")
    logger.info("STARTING Q/A GENERATION REQUEST")
    logger.info("############################################################")
    logger.info(f"PDF Name: {request.pdf_name}")

    if not request.pdf_name.endswith('.pdf'):
        logger.error(f"Invalid file type: {request.pdf_name}")
        logger.warning(f"User tried to upload non-PDF file: {request.pdf_name}")
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")

    pdf_folder = resolve_path(os.getenv("PDF_FOLDER", "pdfs"))
    qa_folder = resolve_path(os.getenv("QA_FOLDER", "base_qa"))
    questions_per_page = int(os.getenv("QUESTIONS_PER_PAGE", 5))

    logger.info(f"PDF Folder: {pdf_folder}")
    logger.info(f"Q/A Folder: {qa_folder}")
    logger.info(f"Questions per page: {questions_per_page}")

    # Check if PDF exists
    pdf_path = os.path.join(pdf_folder, request.pdf_name)
    if not os.path.exists(pdf_path):
        logger.error(f"PDF file not found: {pdf_path}")
        logger.warning(f"PDF file missing: {pdf_path}")
        raise HTTPException(status_code=404, detail=f"PDF file '{request.pdf_name}' not found in {pdf_folder}")

    logger.info("PDF file found, starting processing...")

    # Extract text
    try:
        text = extract_text_from_pdf(pdf_path)
        num_pages = get_pdf_pages(pdf_path)
        logger.info(f"PDF Analysis: {num_pages} pages, {len(text)} characters")
    except Exception as e:
        logger.error(f"Error extracting text/pages from PDF: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to process PDF: {e}")

    # Generate questions
    total_questions = num_pages * questions_per_page
    logger.info(f"Will generate {total_questions} questions ({questions_per_page} per page)")

    try:
        questions = generate_questions_from_text(text, total_questions)
    except Exception as e:
        logger.error(f"Error generating questions: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to generate questions: {e}")

    # Generate Q/A pairs
    try:
        qa_pairs = generate_qa_pairs(text, questions)
    except Exception as e:
        logger.error(f"Error generating Q/A pairs: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to generate Q/A pairs: {e}")

    # Save to CSV
    df = pd.DataFrame(qa_pairs)
    csv_filename = f"{os.path.splitext(request.pdf_name)[0]}_qa.csv"
    csv_path = os.path.join(qa_folder, csv_filename)

    try:
        df.to_csv(csv_path, index=False)
        logger.info(f"CSV saved successfully to: {csv_path}")
    except PermissionError as e:
        logger.error(f"Permission denied when saving CSV to {csv_path}: {str(e)}")
        # Try with a timestamp suffix to avoid conflicts
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        csv_filename_backup = f"{os.path.splitext(request.pdf_name)[0]}_qa_{timestamp}.csv"
        csv_path_backup = os.path.join(qa_folder, csv_filename_backup)
        try:
            df.to_csv(csv_path_backup, index=False)
            logger.info(f"CSV saved with timestamp suffix to: {csv_path_backup}")
        except Exception as e2:
            logger.error(f"Failed to save CSV even with timestamp: {str(e2)}")
            raise HTTPException(status_code=500, detail=f"Failed to save Q/A data: {str(e2)}")
    except Exception as e:
        logger.error(f"Error saving CSV to {csv_path}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to save Q/A data: {str(e)}")

    logger.info("############################################################")
    logger.info("Q/A GENERATION COMPLETED SUCCESSFULLY")
    logger.info(f"Saved to: {csv_path}")
    logger.info(f"Generated: {len(qa_pairs)} Q/A pairs")
    logger.info("############################################################")

    elapsed = (datetime.datetime.now() - start_time).total_seconds()
    return {
        "message": "Q/A generation completed successfully",
        "pdf_name": request.pdf_name,
        "qa_pairs_generated": len(qa_pairs),
        "csv_file": csv_filename,
        "response_time_seconds": round(elapsed, 3)
    }

@app.post("/api/qa-search/")
def search_qa(request: SearchRequest):
    start_time = datetime.datetime.now()
    """Search for Q/A pairs similar to the query."""
    logger.info("############################################################")
    logger.info("STARTING Q/A SEARCH REQUEST")
    logger.info("############################################################")
    logger.info(f"Search Query: '{request.query}'")


    qa_folder = resolve_path(os.getenv("QA_FOLDER", "base_qa"))
    threshold = float(os.getenv("SIMILARITY_THRESHOLD", 0.9))
    top_n = int(os.getenv("TOP_N_RESULTS", 5))
    final_answer_limit = int(os.getenv("FINAL_ANSWER_LIMIT", 3))
    summarize_cache_using_llm = normalize_yes_no(os.getenv("SUMMARIZE_CACHE_USING_LLM", "no"))
    live_qa_caching = normalize_yes_no(os.getenv("LIVE_QA_CACHING", "no"))
    final_answer_min_words = int(os.getenv("FINAL_ANSWER_MIN_WORD_LENGTH", 20))
    final_answer_max_words = int(os.getenv("FINAL_ANSWER_MAX_WORD_LENGTH", 60))
    # Calculate max_tokens based on word limit: ~1.3 tokens per word as a rule of thumb
    summarize_max_tokens = int(final_answer_max_words * 1.5)
    llm_model = os.getenv("LLM_MODEL", "")

    logger.info(f"Q/A Folder: {qa_folder}")
    logger.info(f"Similarity Threshold: {threshold}")
    logger.info(f"Top N Results: {top_n}")
    logger.info(f"Summarize using LLM: {summarize_cache_using_llm} | final_answer_min={final_answer_min_words} words | final_answer_max={final_answer_max_words} words")
    logger.info(f"Live Q/A caching enabled: {live_qa_caching}")

    try:
        qa_data = get_cached_qa_data(qa_folder)
    except Exception as e:
        logger.error(f"Error loading Q/A data from {qa_folder}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to load Q/A data: {e}")
    try:
        found, results = search_similar_questions(request.query, qa_data, threshold, top_n)
    except Exception as e:
        logger.error(f"Error in search_similar_questions: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to search Q/A data: {e}")

    response = {
        "user": "jio-chat",
        "cache_found": "yes" if found else "no",
        "summary_using_llm_for_cache": "no",
        "llm_call_for_rag": "no",
        "results": results if found else []
    }

    if found:
        logger.info("############################################################")
        logger.info("CACHE HIT - SOURCE: BASE_QA")
        logger.info("CACHE HIT - INCREMENTING COUNTS")
        logger.info("############################################################")
        # Batch increment counts: update CSV files directly
        questions_to_increment = [result["question"] for result in results]
        try:
            csv_files = [os.path.join(qa_folder, f) for f in os.listdir(qa_folder) if f.endswith('.csv')]
            for csv_file in csv_files:
                try:
                    df = pd.read_csv(csv_file)
                    # Find matching questions and increment their counts
                    mask = df["question"].isin(questions_to_increment)
                    if mask.any():
                        df.loc[mask, "count"] = df.loc[mask, "count"] + 1
                        df.to_csv(csv_file, index=False)
                        logger.info(f"Updated counts in {csv_file}")
                except Exception as e:
                    logger.warning(f"Failed to batch update counts in {csv_file}: {e}")
        except Exception as e:
            logger.warning(f"Batch increment counts failed: {e}")
        logger.info(f"Incremented counts for {len(results)} results")

        # Generate final summary from top N answers by similarity.
        # Behavior depends on SUMMARIZE_CACHE_USING_LLM: when 'no' concatenate answers,
        # when 'yes' call the LLM to produce a summary within word limits.
        if results:
            sorted_results = sorted(results, key=lambda x: x.get("similarity", 0), reverse=True)
            top_answers = [r["answer"] for r in sorted_results[:final_answer_limit] if "answer" in r]

            if summarize_cache_using_llm != "yes":
                # Concatenate answers
                response["final_summary"] = " ".join(top_answers)
                response["summary_using_llm_for_cache"] = "no"
                fa_len = len(response["final_summary"].split())
                logger.info(f"Produced final_summary by concatenation (words={fa_len}). Top answers used: {len(top_answers)}")
            else:
                try:
                    summarized = summarize_with_llm(
                        query=request.query,
                        top_answers=top_answers,
                        min_words=final_answer_min_words,
                        max_words=final_answer_max_words,
                        max_tokens=summarize_max_tokens,
                        llm_model=llm_model,
                    )
                    response["final_summary"] = summarized
                    response["summary_using_llm_for_cache"] = "yes"
                except Exception as e:
                    logger.error(f"LLM summarization failed: {e}")
                    response["final_summary"] = f"LLM summarization error: {e}"
                    response["summary_using_llm_for_cache"] = "no"
    else:
        # Base cache miss. If enabled, check live_qa cache next.
        live_cache_used = False
        if live_qa_caching == "yes":
            live_qa_folder = resolve_path(os.getenv("LIVE_QA_FOLDER", "live_qa"))
            try:
                live_found, live_data = search_live_qa_cache(request.query, live_qa_folder)
            except Exception as e:
                logger.error(f"Live Q/A cache lookup failed: {e}")
                live_found, live_data = False, {}

            if live_found:
                logger.info("############################################################")
                logger.info("CACHE HIT - SOURCE: LIVE_QA")
                logger.info("############################################################")
                response["cache_found"] = "yes"
                response["results"] = []
                response["final_summary"] = live_data.get("final_summary", "")
                response["cache_source"] = "live_qa"
                response["live_cache_timestamp"] = live_data.get("timestamp", "")
                live_cache_used = True

        if not live_cache_used:
            logger.info("############################################################")
            logger.info("CACHE MISS - NO SIMILAR QUESTIONS FOUND")
            logger.info("############################################################")
            # Fallback: run RAG pipeline (retrieval + LLM)
            try:
                from .rag_pipeline import run_rag_pipeline
                rag_result = run_rag_pipeline(
                    query=request.query,
                    min_words=final_answer_min_words,
                    max_words=final_answer_max_words,
                    llm_model=llm_model,
                    max_tokens=summarize_max_tokens,
                )
                response["final_summary"] = rag_result.get("llm_output", "")
                response["rag_docs"] = rag_result.get("docs", [])
                response["llm_call_for_rag"] = "yes"
            except Exception as e:
                logger.error(f"RAG fallback pipeline failed: {e}")
                response["final_summary"] = f"RAG pipeline error: {e}"
                response["rag_docs"] = []
                response["llm_call_for_rag"] = "no"

    logger.info(f"Response: cache_found={response['cache_found']}, results_count={len(response['results'])}")
    logger.info("############################################################")
    logger.info("SEARCH REQUEST COMPLETED")
    logger.info("############################################################")

    elapsed = (datetime.datetime.now() - start_time).total_seconds()
    response["response_time_seconds"] = round(elapsed, 3)
    
    # Store query and response in live_qa folder with timestamp (non-blocking)
    try:
        live_qa_folder = resolve_path(os.getenv("LIVE_QA_FOLDER", "live_qa"))
        retention_hours = int(os.getenv("LIVE_QA_RETENTION_HOURS", 24))
        store_and_cleanup(request.query, response, live_qa_folder, retention_hours)
    except Exception as e:
        logger.error(f"Failed to store/cleanup live_qa data: {e}")
    
    return response

@app.get("/")
def read_root():
    logger.info("Root endpoint accessed")
    return {"message": "Q/A Backend API"}


@app.get("/debug/config")
def debug_config():
    """Return runtime summarization and LLM config for debugging."""
    # Reload the repository .env for accurate live debugging (development convenience)
    try:
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
        repo_env_path = os.path.join(repo_root, '.env')
        env_vals = dotenv_values(repo_env_path)
        for k, v in env_vals.items():
            if v is not None:
                os.environ[k] = v
    except Exception:
        pass

    summarize_cache_using_llm = normalize_yes_no(os.getenv("SUMMARIZE_CACHE_USING_LLM", "no"))

    # Also return the contents of the .env file located at the repo root (if available) to help troubleshoot which .env is being read.
    repo_env_path = None
    env_file_contents = None
    try:
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
        repo_env_path = os.path.join(repo_root, '.env')
        if os.path.exists(repo_env_path):
            with open(repo_env_path, 'r', encoding='utf-8', errors='replace') as fh:
                env_file_contents = fh.read()
    except Exception:
        env_file_contents = None

    return {
        "SUMMARIZE_CACHE_USING_LLM": summarize_cache_using_llm,
        "LLM_BASE_URL": os.getenv("LLM_BASE_URL"),
        "LLM_MODEL": os.getenv("LLM_MODEL"),
        "FINAL_ANSWER_MIN_WORD_LENGTH": int(os.getenv("FINAL_ANSWER_MIN_WORD_LENGTH", 20)),
        "FINAL_ANSWER_MAX_WORD_LENGTH": int(os.getenv("FINAL_ANSWER_MAX_WORD_LENGTH", 60)),
        "FINAL_ANSWER_LIMIT": int(os.getenv("FINAL_ANSWER_LIMIT", 3)),
        "repo_env_path": repo_env_path,
        "repo_env_contents": env_file_contents,
    }

# Log startup info when module is imported
# log_startup_info()