"""
LLM API client for communicating with external LLM services.
"""
import requests
import os
import logging

logger = logging.getLogger(__name__)

def call_llm_api(prompt: str, max_tokens: int = 1000) -> str:
    """Call the LLM API with a prompt and return the response."""
    base_url = os.getenv("LLM_BASE_URL", "http://localhost:8070")
    model = os.getenv("LLM_MODEL", "meta-llama/Llama-3.1-8B-Instruct")

    url = f"{base_url}/v1/chat/completions"
    headers = {
        "Content-Type": "application/json"
    }

    data = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": prompt
            }
        ],
        "max_tokens": max_tokens,
        "temperature": 0.7
    }

    logger.info(f"Calling LLM API at {url} with model {model}")
    logger.info(f"Prompt length: {len(prompt)} characters, Max tokens: {max_tokens}")

    try:
        response = requests.post(url, headers=headers, json=data, timeout=300)
        response.raise_for_status()

        result = response.json()
        content = result["choices"][0]["message"]["content"]

        logger.info(f"LLM API call successful in {response.elapsed.total_seconds():.2f} seconds. Response length: {len(content)} characters")
        return content

    except requests.exceptions.RequestException as e:
        logger.error(f"LLM API call failed: {str(e)}")
        raise
    except (KeyError, IndexError) as e:
        logger.error(f"Unexpected LLM API response format: {str(e)}")
        raise