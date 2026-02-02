"""
Question and Q/A generation functions.
"""
import json
import os
import logging
from typing import List
from dotenv import load_dotenv

from .llm_client import call_llm_api
from .utils import create_semantic_question

logger = logging.getLogger(__name__)
load_dotenv()


MIN_QUESTION_GENERATOR_WORD_LENGTH = int(os.getenv("MIN_QUESTION_GENERATOR_WORD_LENGTH", 5))
MIN_ANSWER_GENERATOR_WORD_LENGTH = int(os.getenv("MIN_ANSWER_GENERATOR_WORD_LENGTH", 10))
MAX_QUESTION_GENERATOR_WORD_LENGTH = int(os.getenv("MAX_QUESTION_GENERATOR_WORD_LENGTH", 20))
MAX_ANSWER_GENERATOR_WORD_LENGTH = int(os.getenv("MAX_ANSWER_GENERATOR_WORD_LENGTH", 30))



def generate_questions_from_text(text: str, num_questions: int) -> List[str]:
    """Generate questions from text using LLM."""
    max_tokens = int(os.getenv("MAX_TOKENS_QUESTIONS_GENERATOR", 500))

    prompt = f"""Based on the following text, generate {num_questions} diverse and comprehensive questions that would be interesting to ask about this content. with length of question to be kept in {MIN_QUESTION_GENERATOR_WORD_LENGTH} and {MAX_QUESTION_GENERATOR_WORD_LENGTH} word only

Text: {text}

IMPORTANT: Respond with ONLY a valid JSON array of strings. Do NOT include any markdown formatting, explanations, or additional text. Just the JSON array.

Example format:
["What is the main topic?", "How does this work?", "What are the key features?"]
"""

    logger.info(f"Question generation prompt created. Text length: {len(text)} characters")

    response = call_llm_api(prompt, max_tokens)
    logger.info(f"Raw LLM response: {response[:200]}...")

    try:
        questions = json.loads(response.strip())
        if isinstance(questions, list):
            final_questions = [str(q).strip() for q in questions[:num_questions]]
            logger.info(f"Successfully generated {len(final_questions)} questions via JSON parsing")
            return final_questions
        else:
            logger.warning("JSON response is not a list, using fallback")
    except Exception as e:
        logger.warning(f"JSON parsing failed: {str(e)}, using fallback")

    # Fallback: split by newlines
    return [q.strip() for q in response.split("\n") if q.strip()][:num_questions]


def generate_qa_pairs(text: str, questions: List[str]) -> List[dict]:
    """Generate Q/A pairs from text and questions using LLM."""
    logger.info("############################################################")
    logger.info(f"GENERATING {len(questions)} Q/A PAIRS IN ONE CALL")
    logger.info("############################################################")

    max_tokens = int(os.getenv("MAX_TOKENS_ANSWERS_GENERATOR", 2000))

    questions_text = "\n".join([f"{i+1}. {q}" for i, q in enumerate(questions)])
    prompt = f"""Based on the following text, provide user-friendly, conversational answers to all these questions . Each answer should be detailed, not too short or too to-the-point, and should be between {MIN_ANSWER_GENERATOR_WORD_LENGTH} and {MAX_ANSWER_GENERATOR_WORD_LENGTH} word (maximum 50 words). Make the answers easy to understand and helpful for a general audience.Also, ensure that answer are diverse but also batch of similary question should also be there , means multiple question with different approach of question but answers given by them is little cloase with some difference

Text: {text}

Questions:
{questions_text}

IMPORTANT: Respond with ONLY a valid JSON array of objects.
Each object must have "question" and "answer" fields.
Do NOT include any markdown formatting or extra text.

Example format:
[
    {{"question": "What is the main topic?", "answer": "The main topic is explained in a way that helps anyone understand the core idea, with enough detail to be clear and helpful."}},
    {{"question": "How does this work?", "answer": "This works by following a process that is easy to follow, and here is a step-by-step explanation to make it clear for you."}}
]
"""

    response = call_llm_api(prompt, max_tokens)
    logger.info(f"Raw LLM response length: {len(response)} characters")

    try:
        cleaned = response.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`").replace("json", "").strip()

        qa_data = json.loads(cleaned)

        if not isinstance(qa_data, list):
            raise ValueError("JSON root is not a list")

        qa_pairs = []
        for item in qa_data:
            if "question" in item and "answer" in item:
                question = item["question"].strip()
                qa_pairs.append({
                    "question": question,
                    "semantic_question": create_semantic_question(question),
                    "answer": item["answer"].strip(),
                    "count": 0
                })

        logger.info(f"Successfully generated {len(qa_pairs)} Q/A pairs")
        return qa_pairs

    except Exception as e:
        logger.warning(f"Single-call Q/A parsing failed: {e}")
        return generate_qa_pairs_individual(text, questions)


def generate_qa_pairs_individual(text: str, questions: List[str]) -> List[dict]:
    """Fallback function for individual Q/A generation."""
    logger.info("Using individual Q/A generation as fallback")

    max_tokens = int(os.getenv("MAX_TOKENS_ANSWERS_GENERATOR", 1000))
    qa_pairs = []

    for i, question in enumerate(questions, 1):
        logger.info(f"Processing Q/A pair {i}/{len(questions)}")

        prompt = f"""Based on the following text, provide a comprehensive, crisp,
and direct answer (20–40 words).

Text: {text}

Question: {question}

Respond with a valid JSON object containing only an "answer" field.
Example: {{"answer": "The answer is..."}}
"""

        response = call_llm_api(prompt, max_tokens)

        try:
            result = json.loads(response.strip())
            answer = result["answer"] if "answer" in result else response.strip()
        except Exception:
            logger.warning("JSON parsing failed, using raw response")
            answer = response.strip()

        qa_pairs.append({
            "question": question,
            "semantic_question": create_semantic_question(question),
            "answer": answer,
            "count": 0
        })

        logger.info(f"Q/A pair {i} completed")

    logger.info(f"Successfully generated {len(qa_pairs)} Q/A pairs")
    return qa_pairs
