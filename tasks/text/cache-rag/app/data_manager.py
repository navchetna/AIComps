"""
Data management functions for loading and saving Q/A data.
"""
import os
import pandas as pd
import logging
from typing import Tuple, Dict, Any

from .utils import create_semantic_question

logger = logging.getLogger(__name__)

def load_qa_data(qa_folder: str) -> pd.DataFrame:
    """Load Q/A data from CSV files in the specified folder."""
    logger.info(f"Loading Q/A data from folder: {qa_folder}")
    all_data = []
    csv_files = [f for f in os.listdir(qa_folder) if f.endswith('.csv')]

    if not csv_files:
        logger.warning("No CSV files found in Q/A folder")
        return pd.DataFrame(columns=['question', 'semantic_question', 'answer', 'count'])

    for file in csv_files:
        file_path = os.path.join(qa_folder, file)
        try:
            logger.info(f"Loading CSV file: {file}")
            df = pd.read_csv(file_path)
            all_data.append(df)
            logger.info(f"Loaded {len(df)} Q/A pairs from {file}")
        except PermissionError as e:
            logger.warning(f"Permission denied reading {file_path}: {str(e)}. Skipping file.")
            continue
        except Exception as e:
            logger.warning(f"Error reading {file_path}: {str(e)}. Skipping file.")
            continue

    if all_data:
        combined_df = pd.concat(all_data, ignore_index=True)
        logger.info(f"Total Q/A pairs loaded: {len(combined_df)} from {len(all_data)} files")
        return combined_df
    else:
        logger.warning("No CSV files could be loaded successfully")
        return pd.DataFrame(columns=['question', 'semantic_question', 'answer', 'count'])

def increment_count(qa_folder: str, question: str):
    """Increment the count for a specific question across all CSV files."""
    logger.info(f"Incrementing count for question: {question[:50]}...")

    for file in os.listdir(qa_folder):
        if file.endswith('.csv'):
            file_path = os.path.join(qa_folder, file)
            try:
                df = pd.read_csv(file_path)
                if question in df['question'].values:
                    df.loc[df['question'] == question, 'count'] += 1
                    new_count = df.loc[df['question'] == question, 'count'].iloc[0]
                    df.to_csv(file_path, index=False)
                    logger.info(f"Count incremented in {file}: {new_count - 1} -> {new_count}")
            except PermissionError as e:
                logger.warning(f"Permission denied updating {file_path}: {str(e)}. Skipping file.")
                continue
            except Exception as e:
                logger.warning(f"Error updating {file_path}: {str(e)}. Skipping file.")
                continue

def search_live_qa_cache(query: str, live_qa_folder: str) -> Tuple[bool, Dict[str, Any]]:
    """
    Check live_qa cache for a semantic_question match and return its final_summary.
    This is an exact match on the semantic form (not similarity search).
    """
    try:
        csv_path = os.path.join(live_qa_folder, "live_queries.csv")
        if not os.path.exists(csv_path):
            logger.info(f"live_qa cache file not found: {csv_path}")
            return False, {}

        df = pd.read_csv(csv_path)
        if df.empty:
            logger.info("live_qa cache file is empty")
            return False, {}

        # Normalize semantic query for exact match
        normalized_semantic_query = create_semantic_question(str(query)).strip().lower()

        # Find semantic question column (prefer 'semantic_question')
        columns_lower = {col.lower(): col for col in df.columns}
        semantic_col = columns_lower.get("semantic_question")
        if not semantic_col:
            logger.warning("live_qa cache file missing semantic_question column")
            return False, {}

        # Find summary column (prefer 'final_summary', fallback to 'final_summary' variants)
        summary_col = columns_lower.get("final_summary") or columns_lower.get("final_summary".lower())
        if not summary_col:
            # Handle possible 'Final_summary' or other casing
            for col in df.columns:
                if col.strip().lower() == "final_summary":
                    summary_col = col
                    break
        if not summary_col:
            logger.warning("live_qa cache file missing final_summary column")
            return False, {}

        # Normalize and match
        df["_normalized_semantic"] = df[semantic_col].astype(str).str.strip().str.lower()
        matched = df[df["_normalized_semantic"] == normalized_semantic_query]
        if matched.empty:
            return False, {}

        # Prefer latest by timestamp if available
        if "timestamp" in matched.columns:
            try:
                matched = matched.copy()
                matched["_ts"] = pd.to_datetime(matched["timestamp"], errors="coerce")
                matched = matched.sort_values(by="_ts", ascending=False)
            except Exception:
                pass

        row = matched.iloc[0]
        return True, {
            "final_summary": str(row.get(summary_col, "")),
            "timestamp": str(row.get("timestamp", ""))
        }
    except Exception as e:
        logger.error(f"Error searching live_qa cache: {e}")
        return False, {}