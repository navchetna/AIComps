"""Groq LLM integration for entity extraction"""
import os
import json
from typing import Dict, List
from groq import Groq
from dotenv import load_dotenv

load_dotenv()


class GroqExtractor:
    """LLM-based entity and relationship extractor using Groq"""
    
    def __init__(self):
        self.api_key = os.getenv("GROQ_API_KEY")
        self.model = os.getenv("GROQ_MODEL", "mixtral-8x7b-32768")
        self.client = Groq(api_key=self.api_key)
        
        self.prompt_template = """Analyze the document and extract structured information.

Document Text: {document_text}

INSTRUCTIONS:
1. **Scope**: Identify what this document is about - its purpose, domain, and coverage. Extract key technical concepts, standards, specifications, or topics defined in the scope.

2. **References**: Identify any referenced documents, standards, specifications, or external sources mentioned. These indicate relationships with other documents.

3. **Entities**: Extract specific technical terms, technologies, standards, specifications, or domain-specific concepts.

4. **Categories**: Classify the document into broad categories (e.g., "Technical Specification", "Standard", "Protocol Documentation").

5. **Tags**: Extract keywords that describe the document's content.

Return ONLY valid JSON in this exact format:
{{
  "scope_summary": "Brief description of what this document covers",
  "entities": ["Entity1", "Entity2", "Entity3"],
  "categories": ["Category1", "Category2"],
  "tags": ["Tag1", "Tag2", "Tag3"],
  "referenced_documents": ["Referenced Doc 1", "Referenced Doc 2"],
  "relationships": [
    {{"source": "Document", "target": "Entity1", "type": "DEFINES"}},
    {{"source": "Document", "target": "Referenced Doc 1", "type": "REFERENCES"}}
  ]
}}

Example for a telecom standard:
{{
  "scope_summary": "Base Station RF testing requirements for 5G NR frequency range 1",
  "entities": ["5G NR", "Base Station", "RF Testing", "FR1", "MIMO"],
  "categories": ["Technical Specification", "Telecommunications", "Testing Requirements"],
  "tags": ["5G", "RF", "Testing", "Conformance"],
  "referenced_documents": ["TS 38.104", "TS 38.101-1", "ITU-R SM.329"],
  "relationships": [
    {{"source": "Document", "target": "5G NR", "type": "DEFINES"}},
    {{"source": "Document", "target": "TS 38.104", "type": "REFERENCES"}},
    {{"source": "Document", "target": "Technical Specification", "type": "BELONGS_TO"}}
  ]
}}

Only return valid JSON, no other text."""
    
    def extract_entities(self, document_text: str) -> Dict[str, List]:
        """
        Extract entities and relationships from document text using Groq LLM
        
        Args:
            document_text: The text to extract entities from
            
        Returns:
            Dict containing base_station_types, standards, test_types, and relationships
        """
        try:
            # Format the prompt
            prompt = self.prompt_template.format(document_text=document_text[:4000])  # Limit text size
            
            # Call Groq API
            chat_completion = self.client.chat.completions.create(
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert in telecom specifications. Extract structured information and return only valid JSON."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                model=self.model,
                temperature=0.1,
                max_tokens=2000,
            )
            
            # Parse response
            response_text = chat_completion.choices[0].message.content
            
            # Extract JSON from response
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
            
            # Ensure all required keys exist with backward compatibility
            if "entities" not in entities:
                entities["entities"] = entities.get("base_station_types", [])
            if "categories" not in entities:
                entities["categories"] = entities.get("standards", [])
            if "tags" not in entities:
                entities["tags"] = entities.get("test_types", [])
            if "relationships" not in entities:
                entities["relationships"] = []
            
            return entities
            
        except json.JSONDecodeError as e:
            print(f"JSON decode error: {e}")
            print(f"Response text: {response_text}")
            # Return empty structure on error
            return {
                "entities": [],
                "categories": [],
                "tags": [],
                "relationships": []
            }
        except Exception as e:
            print(f"Error extracting entities: {e}")
            return {
                "entities": [],
                "categories": [],
                "tags": [],
                "relationships": []
            }
