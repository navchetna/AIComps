import requests
import logging
import os
from .llm_client import call_llm_api

logger = logging.getLogger(__name__)

def run_rag_pipeline(query, min_words, max_words, llm_model, max_tokens):
    """
    Fallback RAG pipeline: retrieves context and calls LLM for answer.
    Returns dict: { 'llm_output': ..., 'docs': ... }
    """
    # Call retrieval API directly (already handles embedding conversion internally)
    retrieval_url = os.getenv("RETRIEVAL_API_URL", "http://localhost:7000/v1/retrieval")
    collection_name = os.getenv("RETRIEVAL_COLLECTION_NAME", "chat")
    top_k_chunk = int(os.getenv("TOP_K_CHUNK", 3))
    
    try:
        logger.info(f"Calling retrieval API: {retrieval_url} for query: {query}, collection: {collection_name}")
        resp = requests.post(retrieval_url, json={"text": query, "collection_name": collection_name}, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        # Retrieval API returns "retrieved_docs" - extract docs and limit to TOP_K_CHUNK
        all_docs = data.get("retrieved_docs", [])
        docs = all_docs[:top_k_chunk]  # Limit to top K chunks
        logger.info(f"Retrieved {len(all_docs)} docs from retrieval API, using top {len(docs)} for context.")
        
        if not docs:
            logger.warning(f"No documents retrieved for query: {query}")
            return {"llm_output": "I apologize, but I don't have sufficient information available to answer your query accurately.", "docs": []}
        
        # Build context from top K retrieved docs
        context = "\n\n".join([doc.get("text", "") for doc in docs])
        logger.info(f"Built context with {len(context)} characters from {len(docs)} documents.")
    except Exception as e:
        logger.error(f"Retrieval API failed: {e}")
        return {"llm_output": f"Retrieval error: {e}", "docs": []}
    
    # If context is empty, don't call LLM
    if not context or not context.strip():
        logger.warning(f"Empty context retrieved for query: {query}")
        return {"llm_output": "I apologize, but I don't have sufficient information available to answer your query accurately.", "docs": docs}

    # Build LLM prompt
    base_prompt = (
        "You are a helpful assistant. Use the following context to answer in a formatted way (proper spacing, line changes, bullets) with bold keywords.\n"
        f"CRITICAL CONSTRAINTS:\n- Your answer MUST be between {min_words} and {max_words} words. This is MANDATORY.\n"
        f"- If you write fewer than {min_words} words or more than {max_words} words, your response will be rejected.\n"
        f"- Provide enough detail and context to meet the minimum word requirement.\n"
        f"- IMPORTANT: If the context DOES NOT contain relevant information to answer the question, respond EXACTLY with: 'I apologize, but I don't have sufficient information available to answer your query accurately.'\n"
        f"- IMPORTANT: If the context is irrelevant, nonsensical, or unrelated to the question's domain/topic, respond EXACTLY with: 'I apologize, but I don't have sufficient information available to answer your query accurately.'\n"
        f"- Do NOT make up information or provide answers that are not supported by the given context.\n"
        f"- If the retrieved information doesn't make sense for the question asked, use the apology message above.\n"
    )
    full_prompt = f"CONTEXT: {context}\n\nQUESTION: {query}"

    prompt = f"{base_prompt}\n{full_prompt}\nFinal answer ({min_words}-{max_words} words):\n"

    try:
        logger.info(f"Calling LLM for RAG fallback, model={llm_model}, max_tokens={max_tokens}")
        llm_response = call_llm_api(prompt, max_tokens=max_tokens)
        cleaned = llm_response.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`").replace("json", "").strip()
        words = cleaned.split()
        word_count = len(words)
        
        # Log word count but don't reject - display whatever LLM generated
        logger.info(f"LLM RAG output word count: {word_count} (target: {min_words}-{max_words})")
        return {"llm_output": cleaned, "docs": docs}
    except Exception as e:
        logger.error(f"LLM call failed in RAG pipeline: {e}")
        return {"llm_output": f"LLM error: {e}", "docs": docs}