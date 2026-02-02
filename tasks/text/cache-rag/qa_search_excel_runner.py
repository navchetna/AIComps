"""
Run QA search for each Question in Excel files and fill columns with API response.

Usage:
  python qa_search_excel_runner.py

Environment variables:
  QA_SEARCH_URL: full URL to /api/qa-search/ (default http://localhost:8000/api/qa-search/)
  TEST_CSV_FOLDER: folder containing Excel files (default Test_CSV)
  QA_SEARCH_OVERWRITE: "yes" to overwrite input files (default "no")
"""
from __future__ import annotations

import json
import os
import logging
from pathlib import Path
from typing import Any, Dict

import pandas as pd
import requests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def _stringify_value(value: Any) -> Any:
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return value


def _find_question_column(columns) -> str | None:
    preferred = os.getenv("QUESTION_COLUMN", "").strip()
    if preferred:
        for col in columns:
            if str(col).strip().lower() == preferred.lower():
                return col

    for col in columns:
        if str(col).strip().lower() == "question":
            return col

    for col in columns:
        col_name = str(col).strip().lower()
        if "question" in col_name:
            return col
    return None


def _call_search_api(url: str, query: str, timeout: int = 60) -> Dict[str, Any]:
    resp = requests.post(url, json={"query": query}, timeout=timeout)
    if resp.status_code != 200:
        raise RuntimeError(f"HTTP {resp.status_code}: {resp.text}")
    return resp.json()


def process_file(file_path: Path, api_url: str, overwrite: bool) -> Path:
    logger.info("Loading file: %s", file_path.name)
    df = pd.read_excel(file_path)
    question_col = _find_question_column(df.columns)
    if question_col is None:
        raise ValueError(f"Missing 'Question' column in {file_path.name}")

    # Ensure an error column exists
    if "error" not in df.columns:
        df["error"] = ""

    if overwrite:
        output_path = file_path
    else:
        output_path = file_path.with_name(f"{file_path.stem}_filled{file_path.suffix}")

    logger.info("Writing incremental output to: %s", output_path.name)
    total = len(df)

    for idx, row in df.iterrows():
        question = str(row.get(question_col, "")).strip()
        if not question:
            df.at[idx, "error"] = "Empty Question"
            df.to_excel(output_path, index=False)
            logger.warning("Row %s/%s: empty question", idx + 1, total)
            continue

        try:
            response = _call_search_api(api_url, question)
            for key, value in response.items():
                if key == question_col:
                    continue
                if key not in df.columns:
                    df[key] = ""
                df.at[idx, key] = _stringify_value(value)
            df.at[idx, "error"] = ""
            df.to_excel(output_path, index=False)
            logger.info("Row %s/%s processed", idx + 1, total)
        except Exception as exc:
            df.at[idx, "error"] = str(exc)
            df.to_excel(output_path, index=False)
            logger.error("Row %s/%s failed: %s", idx + 1, total, exc)

    return output_path


def main() -> None:
    api_url = os.getenv("QA_SEARCH_URL", "http://localhost:8000/api/qa-search/")
    base_dir = Path(__file__).resolve().parent
    folder_value = os.getenv("TEST_CSV_FOLDER", "Test_CSV")
    folder = Path(folder_value)
    if not folder.is_absolute():
        folder = base_dir / folder
    overwrite = os.getenv("QA_SEARCH_OVERWRITE", "no").strip().lower() == "yes"

    if not folder.exists():
        raise FileNotFoundError(f"Folder not found: {folder}")

    target_name = os.getenv("TARGET_EXCEL", "NMACC_test.xlsx").strip()

    excel_files = [
        *folder.glob("*.xlsx"),
        *folder.glob("*.xls"),
        *folder.glob("*.xlsm"),
    ]
    excel_files = [
        f for f in excel_files
        if "_filled" not in f.stem.lower()
    ]
    if target_name:
        excel_files = [f for f in excel_files if f.name.lower() == target_name.lower()]

    if not excel_files:
        raise FileNotFoundError(f"No Excel files found in {folder}")

    for file_path in excel_files:
        output_path = process_file(file_path, api_url, overwrite)
        print(f"Processed: {file_path.name} -> {output_path.name}")


if __name__ == "__main__":
    main()
