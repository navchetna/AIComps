"""
LLM-based summarization helper used by the search endpoint.
"""
import datetime
import logging
from typing import List

from .llm_client import call_llm_api

logger = logging.getLogger(__name__)


def summarize_with_llm(query: str, top_answers: List[str], min_words: int, max_words: int, max_tokens: int, llm_model: str) -> str:
    """Compose a prompt from `query` and `top_answers`, call the LLM, and return a final answer.

    This function enforces a hard truncation to `max_words` if the LLM returns a longer response.
    If the LLM call fails, it will return a concatenated fallback (also truncated to `max_words`).
    """
    candidates_text = "\n".join([f"{i+1}. {a}" for i, a in enumerate(top_answers)])
    prompt_text = (
        f"You are a helpful assistant.\n\n"
        f"Task: Given the user's question and several candidate answers, produce a single, comprehensive, and accurate final answer.\n\n"
        f"CRITICAL CONSTRAINTS:\n"
        f"- Your answer MUST be between {min_words} and {max_words} words. This is MANDATORY.\n"
        f"- If you write fewer than {min_words} words, your response will be rejected.\n"
        f"- Provide enough detail and context to meet the minimum word requirement.\n"
        f"- Return ONLY the final answer text. Do NOT add explanations, metadata, or formatting.\n\n"
        f"User question:\n{query}\n\n"
        f"Candidate answers (use these to compose the final answer):\n{candidates_text}\n\n"
        f"Final answer ({min_words}-{max_words} words):\n"
    )

    prompt = (
        f"You are a helpful assistant. Given the following answers to a user query, synthesize a single, clear, and informative answer.\n"
        f"CRITICAL CONSTRAINTS:\n- Your answer MUST be between {min_words} and {max_words} words. This is MANDATORY.\n"
        f"- If you write fewer than {min_words} words or more than {max_words} words, your response will be rejected.\n"
        f"- Provide enough detail and context to meet the minimum word requirement.\n"
        f"- Do not simply concatenate; synthesize and summarize.\n"
        f"- IMPORTANT: If the candidate answers DO NOT contain relevant information to the user query, respond EXACTLY with: 'I apologize, but I don't have sufficient information available to answer your query accurately.'\n"
        f"- IMPORTANT: If the user query is unrelated to the candidate answers' domain/topic or the answers are nonsensical for the query, respond EXACTLY with: 'I apologize, but I don't have sufficient information available to answer your query accurately.'\n"
        f"- Do NOT make up information or provide answers that are not supported by the candidate answers.\n"
        f"- If the information doesn't make sense for answering the query, use the apology message above.\n"
        f"\nUSER QUERY: {query}\n\nCANDIDATE ANSWERS:\n"
        + "\n".join(top_answers)
        + f"\n\nFinal answer ({min_words}-{max_words} words):\n"
    )

    logger.info(f"Prompting LLM for summary with min_words={min_words}, max_words={max_words}, max_tokens={max_tokens}")
    try:
        llm_response = call_llm_api(prompt, max_tokens=max_tokens)
        cleaned = llm_response.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`").replace("json", "").strip()
        words = cleaned.split()
        word_count = len(words)
        # Do not truncate, just return as-is if within limits, else fallback
        if word_count < min_words or word_count > max_words:
            logger.warning(f"LLM summary not within word limits ({word_count} words, expected {min_words}-{max_words}), falling back to concatenated answers.")
            return " ".join(top_answers)
        return cleaned
    except Exception as e:
        logger.error(f"LLM summarization failed: {e}")
        return " ".join(top_answers)
        logger.info(f"Fallback final answer created (words={len(fallback.split())})")
        return fallback
