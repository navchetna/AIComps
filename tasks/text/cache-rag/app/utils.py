"""
Utility functions for the Q/A backend.
"""
import logging
import os
import re
import nltk
from nltk.corpus import stopwords

# Download NLTK stopwords if not already downloaded
try:
    nltk.data.find('corpora/stopwords')
except LookupError:
    nltk.download('stopwords', quiet=True)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def log_startup_info():
    """Log startup information."""
    logger.info("############################################################")
    logger.info("Q/A BACKEND SERVER STARTING UP")
    logger.info("############################################################")
    logger.info(f"PDF Folder: {os.getenv('PDF_FOLDER', 'pdfs')}")
    logger.info(f"Q/A Folder: {os.getenv('QA_FOLDER', 'base_qa')}")
    logger.info(f"LLM Base URL: {os.getenv('LLM_BASE_URL', 'http://localhost:8070')}")
    logger.info(f"Similarity Threshold: {os.getenv('SIMILARITY_THRESHOLD', '0.9')}")
    logger.info(f"Top N Results: {os.getenv('TOP_N_RESULTS', '5')}")
    logger.info("############################################################")

def create_semantic_question(question: str) -> str:
    """Create a semantic version of the question by removing stop words and keeping important words."""
    # Get English stop words
    stop_words = set(stopwords.words('english'))

    # Keep important question words that define context
    question_words = {'what', 'how', 'when', 'where', 'why', 'who', 'which', 'whose', 'whom'}
    stop_words = stop_words - question_words

    # Convert to lowercase and split into words
    words = re.findall(r'\b\w+\b', question.lower())

    # Filter out stop words and keep only alphanumeric words
    important_words = [word for word in words if word not in stop_words and len(word) > 1]

    # Join back into a string
    semantic_question = ' '.join(important_words)

    return semantic_question