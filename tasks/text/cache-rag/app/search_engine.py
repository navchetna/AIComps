"""
Search engine functions for finding similar questions.
"""
import time
import pandas as pd
import logging
from typing import Tuple

from .utils import create_semantic_question

logger = logging.getLogger(__name__)

# Global WordLlama instance
wl = None

def get_wordllama():
    """Get or initialize the WordLlama model."""
    global wl
    if wl is None:
        logger.info("Loading WordLlama model...")
        start_time = time.time()
        from wordllama import WordLlama
        wl = WordLlama.load()
        load_time = time.time() - start_time
        logger.info(f"WordLlama model loaded successfully in {load_time:.2f} seconds")
    return wl

def search_similar_questions(query: str, qa_data: pd.DataFrame, threshold: float = 0.9, top_n: int = 5) -> Tuple[bool, list]:
    """Search for questions similar to the query."""
    logger.info("############################################################")
    logger.info(f"SEARCHING FOR SIMILAR QUESTIONS")
    logger.info(f"Query: '{query}'")
    logger.info(f"Threshold: {threshold}, Top N: {top_n}")
    logger.info("############################################################")

    if qa_data.empty:
        logger.warning("No Q/A data available for search")
        return False, []

    # Use cached semantic_question column if available, otherwise preprocess
    if 'semantic_question' in qa_data.columns:
        search_questions = qa_data['semantic_question'].values
        logger.info(f"Searching through {len(search_questions)} semantic questions (cached)")
    else:
        search_questions = qa_data['question'].apply(create_semantic_question).values
        logger.info(f"Searching through {len(search_questions)} semantic questions (computed)")

    semantic_query = create_semantic_question(query)
    logger.info(f"Original query: '{query}'")
    logger.info(f"Semantic query: '{semantic_query}'")

    wl_instance = get_wordllama()
    start_time = time.time()
    # Vectorized similarity calculation
    similarities = [wl_instance.similarity(semantic_query, sq) for sq in search_questions]
    similarity_time = time.time() - start_time
    logger.info(f"Similarity calculations completed in {similarity_time:.3f} seconds")

    # Pair questions with similarity
    questions = qa_data['question'].values
    paired = list(zip(questions, similarities))

    # Filter by threshold first, then take top N
    filtered = [(q, sim) for q, sim in paired if sim >= threshold]
    logger.info(f"Found {len(filtered)} questions above threshold {threshold}")

    # Sort by similarity descending and take top N
    filtered.sort(key=lambda x: x[1], reverse=True)
    top_results = filtered[:top_n]

    logger.info(f"Returning top {len(top_results)} results (all above threshold {threshold})")

    results = []
    for i, (q, sim) in enumerate(top_results, 1):
        row = qa_data[qa_data['question'] == q].iloc[0]
        result = {
            "question": str(q),
            "answer": str(row['answer']),
            "similarity": float(sim),
            "count": int(row['count'])
        }
        results.append(result)
        logger.info(f"Result {i}: Similarity {sim:.3f} | Count: {row['count']} | Q: {q[:50]}...")

    found = len(results) > 0
    logger.info(f"Search completed. Found: {'YES' if found else 'NO'} | Results: {len(results)}")
    return found, results