"""
Live Q/A timestamp storage and cleanup.
Stores user queries and responses with timestamps, and cleans up old entries.
"""
import os
import pandas as pd
import datetime
import logging
from pathlib import Path

from .utils import create_semantic_question

logger = logging.getLogger(__name__)

def store_query_response(query, response_data, folder="live_qa"):
    """
    Store user query and response data to CSV with timestamp.
    Handles all response types consistently (cache hit, cache with LLM, RAG).
    
    Args:
        query: User's search query
        response_data: Dictionary containing response keys and values
        folder: Folder to store the CSV file
    """
    try:
        # Create folder if it doesn't exist
        Path(folder).mkdir(parents=True, exist_ok=True)
        
        # CSV file path
        csv_path = os.path.join(folder, "live_queries.csv")
        
        # Define all possible columns for consistency across response types
        row_data = {
            "timestamp": datetime.datetime.now().isoformat(),
            "query": query,
            "semantic_question": create_semantic_question(query),
            "user": response_data.get("user", ""),
            "cache_found": response_data.get("cache_found", ""),
            "summary_using_llm_for_cache": response_data.get("summary_using_llm_for_cache", ""),
            "llm_call_for_rag": response_data.get("llm_call_for_rag", ""),
            "final_summary": response_data.get("final_summary", ""),
            "response_time_seconds": response_data.get("response_time_seconds", ""),
            # Cache results (convert to string for CSV)
            "results": str(response_data.get("results", [])),
            # RAG docs (convert to string for CSV)
            "rag_docs": str(response_data.get("rag_docs", [])),
        }
        
        # Load existing CSV or create new DataFrame
        if os.path.exists(csv_path):
            df = pd.read_csv(csv_path)
        else:
            df = pd.DataFrame()
        
        # Append new row
        new_row = pd.DataFrame([row_data])
        df = pd.concat([df, new_row], ignore_index=True)
        
        # Save to CSV
        df.to_csv(csv_path, index=False)
        logger.info(f"Stored query to {csv_path}")
        
    except Exception as e:
        logger.error(f"Failed to store query/response to live_qa: {e}")


def cleanup_old_entries(folder="live_qa", retention_hours=24):
    """
    Delete entries older than retention_hours from the CSV.
    
    Args:
        folder: Folder containing the CSV file
        retention_hours: Number of hours to retain entries
    """
    try:
        csv_path = os.path.join(folder, "live_queries.csv")
        
        if not os.path.exists(csv_path):
            logger.info(f"No live_queries.csv found in {folder}, skipping cleanup.")
            return
        
        # Load CSV
        df = pd.read_csv(csv_path)
        
        if df.empty or "timestamp" not in df.columns:
            logger.info("CSV is empty or missing timestamp column, skipping cleanup.")
            return
        
        # Calculate threshold timestamp
        threshold_time = datetime.datetime.now() - datetime.timedelta(hours=retention_hours)
        
        # Convert timestamp column to datetime
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        
        # Filter: keep only entries newer than threshold
        original_count = len(df)
        df = df[df["timestamp"] >= threshold_time]
        deleted_count = original_count - len(df)
        
        if deleted_count > 0:
            # Save cleaned data
            df.to_csv(csv_path, index=False)
            logger.info(f"Cleaned up {deleted_count} old entries from {csv_path}")
        else:
            logger.info(f"No old entries to clean up from {csv_path}")
        
    except Exception as e:
        logger.error(f"Failed to cleanup old entries from live_qa: {e}")


def store_and_cleanup(query, response_data, folder="live_qa", retention_hours=24):
    """
    Convenience function to store query/response and cleanup old entries.
    
    Args:
        query: User's search query
        response_data: Dictionary containing response keys and values
        folder: Folder to store the CSV file
        retention_hours: Number of hours to retain entries
    """
    store_query_response(query, response_data, folder)
    cleanup_old_entries(folder, retention_hours)
