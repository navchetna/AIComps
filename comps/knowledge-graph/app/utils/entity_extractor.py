"""LLM-based entity extraction from queries"""
import os
import json
from typing import Dict, List
from groq import Groq
from dotenv import load_dotenv

load_dotenv()


class EntityExtractor:
    """Extract entities from user queries using Groq LLM"""
    
    def __init__(self):
        self.api_key = os.getenv("GROQ_API_KEY")
        self.model = os.getenv("GROQ_MODEL", "mixtral-8x7b-32768")
        self.client = Groq(api_key=self.api_key)
        
        self.prompt_template = """You are an intelligent query analyzer for a knowledge graph system. Your task is to extract key entities, categories, tags, and other relevant information from user queries.

User Query: "{query}"

Analyze the query and extract:
1. **Entities**: Main subjects, topics, technologies, products, people, organizations, or concepts mentioned
2. **Categories**: Broader classification or domain areas (e.g., "Development", "Machine Learning", "Healthcare")
3. **Tags**: Descriptive keywords or labels that characterize the query (e.g., "API", "Tutorial", "Best Practices")
4. **Legacy fields** (if applicable): base_station_types, standards, test_types (for backward compatibility with telecom data)

Return ONLY a valid JSON object with this structure:
{{
  "entities": ["entity1", "entity2"],
  "categories": ["category1"],
  "tags": ["tag1", "tag2"],
  "base_station_types": [],
  "standards": [],
  "test_types": []
}}

Examples:

Query: "documents about Python and FastAPI for building REST APIs"
{{
  "entities": ["Python", "FastAPI", "REST APIs"],
  "categories": ["Web Development", "Backend"],
  "tags": ["Programming", "API Design"],
  "base_station_types": [],
  "standards": [],
  "test_types": []
}}

Query: "machine learning models for image classification using PyTorch"
{{
  "entities": ["PyTorch", "image classification"],
  "categories": ["Machine Learning", "Computer Vision"],
  "tags": ["Deep Learning", "Neural Networks"],
  "base_station_types": [],
  "standards": [],
  "test_types": []
}}

Query: "Docker deployment guide for microservices architecture"
{{
  "entities": ["Docker", "microservices"],
  "categories": ["DevOps", "Infrastructure"],
  "tags": ["Containerization", "Deployment"],
  "base_station_types": [],
  "standards": [],
  "test_types": []
}}

Query: "What tests apply to BS Type 1-C conformance?"
{{
  "entities": [],
  "categories": ["Testing", "Conformance"],
  "tags": ["RF Testing"],
  "base_station_types": ["Type-1-C"],
  "standards": [],
  "test_types": ["Conformance"]
}}

Now analyze the user query and return ONLY the JSON object, no other text."""
    
    def extract_from_query(self, query: str) -> Dict[str, List[str]]:
        """
        Extract entities from a user query using Groq LLM
        
        Args:
            query: User query string
            
        Returns:
            Dict with extracted entities, categories, tags, and legacy fields
        """
        try:
            # Format the prompt with the user query
            prompt = self.prompt_template.format(query=query)
            
            # Call Groq API
            chat_completion = self.client.chat.completions.create(
                messages=[
                    {
                        "role": "system",
                        "content": "You are a precise entity extraction system. Always return valid JSON only."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                model=self.model,
                temperature=0.1,
                max_tokens=1000,
            )
            
            # Parse response
            response_text = chat_completion.choices[0].message.content
            
            # Clean up response text
            response_text = response_text.strip()
            if response_text.startswith("```json"):
                response_text = response_text[7:]
            if response_text.startswith("```"):
                response_text = response_text[3:]
            if response_text.endswith("```"):
                response_text = response_text[:-3]
            
            entities = json.loads(response_text.strip())
            
            # Validate structure
            if not isinstance(entities, dict):
                raise ValueError("Response is not a dictionary")
            
            # Ensure all required keys exist
            default_structure = {
                "entities": [],
                "categories": [],
                "tags": [],
                "base_station_types": [],
                "standards": [],
                "test_types": []
            }
            
            for key in default_structure:
                if key not in entities:
                    entities[key] = []
                elif not isinstance(entities[key], list):
                    entities[key] = []
            
            return entities
            
        except json.JSONDecodeError as e:
            print(f"JSON decode error in EntityExtractor: {e}")
            print(f"Response text: {response_text}")
            # Return empty structure on error
            return {
                "entities": [],
                "categories": [],
                "tags": [],
                "base_station_types": [],
                "standards": [],
                "test_types": []
            }
        except Exception as e:
            print(f"Error extracting entities from query: {e}")
            # Return empty structure on error
            return {
                "entities": [],
                "categories": [],
                "tags": [],
                "base_station_types": [],
                "standards": [],
                "test_types": []
            }
