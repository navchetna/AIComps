"""Ingest File endpoint for bulk document ingestion from a consolidated .txt file"""
from fastapi import APIRouter, HTTPException, UploadFile, File
from pydantic import BaseModel
from typing import Dict, List, Optional
from graph.client import Neo4jClient
from llm.extractor import GroqExtractor
import logging
import json
import os
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

# Configure logging
logger = logging.getLogger(__name__)

router = APIRouter()

# Initialize clients
neo4j_client = Neo4jClient()


class IngestFileResponse(BaseModel):
    """Response model for file ingestion"""
    success: bool
    message: str
    documents_processed: int
    total_nodes_created: int
    total_relationships_created: int
    documents: List[Dict]


class FileExtractor:
    """Specialized extractor for consolidated summary files"""
    
    def __init__(self):
        self.api_key = os.getenv("GROQ_API_KEY")
        self.model = os.getenv("GROQ_MODEL", "mixtral-8x7b-32768")
        self.client = Groq(api_key=self.api_key)
        
        self.prompt_template = """You are an expert knowledge graph extractor. Analyze this consolidated documentation file that contains information about multiple documents, base station types, standards, and their relationships.

DOCUMENT CONTENT:
{document_text}

INSTRUCTIONS:
This file contains structured information about multiple documents, base station types, conformance testing documents, and vocabulary documents. Your task is to extract ALL documents and their relationships for a knowledge graph.

For EACH document mentioned in the file, extract:
1. **document_id**: A unique identifier (e.g., "ETSI_TS_136_141", "ETSI_TS_138_141-1", "BS_Type_1_C")
2. **title**: The full title of the document
3. **document_type**: Type of document (e.g., "Technical Specification", "Technical Report", "Base Station Type")
4. **version**: Current version or N/A if not specified
5. **status**: Publication status (e.g., "Published", "Active")
6. **applies_to**: List of base station types or other categories this applies to (empty list if none)
7. **references**: List of other documents referenced (empty list if none)
8. **entities**: Technical entities, standards, or concepts (empty list if none)
9. **categories**: Categories the document belongs to (empty list if none)
10. **tags**: Keywords describing the document (empty list if none)

Return ONLY valid JSON, no markdown code blocks, no extra text before or after. Ensure all strings are properly escaped.

JSON Format (ensure valid JSON syntax):
{{
  "documents": [
    {{
      "document_id": "BS_Type_1_C",
      "title": "BS Type 1-C Wide Area Base Station",
      "document_type": "Base Station Type",
      "version": "N/A",
      "status": "Active",
      "applies_to": ["5G NR standalone", "NSA deployments"],
      "references": [],
      "entities": ["5G NR", "Macro Cell"],
      "categories": ["Base Station Types"],
      "tags": ["Wide Area", "High Power"]
    }}
  ],
  "base_station_types": [
    {{
      "name": "BS Type 1-C",
      "type_code": "BS_Type_1_C",
      "frequency_bands": ["FR1 (410 MHz - 7125 MHz)"],
      "output_power": "43 dBm per carrier",
      "coverage_range": "Wide Area"
    }}
  ],
  "global_relationships": [
    {{
      "source": "BS_Type_1_C",
      "target": "5G NR",
      "type": "USES"
    }}
  ]
}}

CRITICAL RULES:
- Return ONLY JSON, nothing else
- All strings must be properly quoted and escaped
- No trailing commas
- Empty arrays are [], not null
- Extract everything you find, even if minimal"""

    def _repair_truncated_json(self, json_str: str) -> Optional[str]:
        """
        Attempt to repair truncated JSON by closing open structures.
        
        This handles the case where the LLM response was cut off mid-generation
        due to max_tokens limit, leaving incomplete JSON.
        """
        try:
            # First, find where the JSON starts
            start_idx = json_str.find('{')
            if start_idx == -1:
                return None
            
            json_str = json_str[start_idx:]
            
            # Track open brackets and braces
            stack = []
            in_string = False
            escape_next = False
            last_valid_pos = 0
            
            for i, char in enumerate(json_str):
                if escape_next:
                    escape_next = False
                    continue
                    
                if char == '\\' and in_string:
                    escape_next = True
                    continue
                
                if char == '"' and not escape_next:
                    in_string = not in_string
                    continue
                
                if in_string:
                    continue
                
                if char == '{':
                    stack.append('}')
                    last_valid_pos = i
                elif char == '[':
                    stack.append(']')
                    last_valid_pos = i
                elif char == '}':
                    if stack and stack[-1] == '}':
                        stack.pop()
                        last_valid_pos = i
                elif char == ']':
                    if stack and stack[-1] == ']':
                        stack.pop()
                        last_valid_pos = i
            
            # If we're in a string, we need to close it and back up to a safe position
            if in_string:
                # Find the last complete object/array item
                # Look backwards for a complete structure
                search_pos = len(json_str) - 1
                
                # Find the last closing brace or bracket that's properly matched
                for i in range(len(json_str) - 1, -1, -1):
                    char = json_str[i]
                    if char in '}]' and not self._is_in_string(json_str, i):
                        # Try to parse up to this point
                        test_json = json_str[:i+1]
                        # Close any remaining open structures
                        remaining_stack = self._get_open_structures(test_json)
                        test_json += ''.join(reversed(remaining_stack))
                        try:
                            json.loads(test_json)
                            return test_json
                        except:
                            continue
                
                # If we can't find a good cutoff, try removing the incomplete last element
                # Look for the last comma before the truncation
                for i in range(len(json_str) - 1, max(0, len(json_str) - 500), -1):
                    if json_str[i] == ',' and not self._is_in_string(json_str, i):
                        # Try cutting here and closing structures
                        test_json = json_str[:i]
                        remaining_stack = self._get_open_structures(test_json)
                        test_json += ''.join(reversed(remaining_stack))
                        try:
                            json.loads(test_json)
                            return test_json
                        except:
                            continue
            
            # If the JSON is just missing closing brackets/braces
            if stack:
                repaired = json_str + ''.join(reversed(stack))
                return repaired
            
            return json_str
            
        except Exception as e:
            logger.error(f"Error in JSON repair: {e}")
            return None
    
    def _is_in_string(self, json_str: str, pos: int) -> bool:
        """Check if a position in the JSON is inside a string literal."""
        in_string = False
        escape_next = False
        for i in range(pos):
            if escape_next:
                escape_next = False
                continue
            if json_str[i] == '\\':
                escape_next = True
                continue
            if json_str[i] == '"':
                in_string = not in_string
        return in_string
    
    def _get_open_structures(self, json_str: str) -> List[str]:
        """Get list of unclosed brackets/braces."""
        stack = []
        in_string = False
        escape_next = False
        
        for char in json_str:
            if escape_next:
                escape_next = False
                continue
            if char == '\\' and in_string:
                escape_next = True
                continue
            if char == '"':
                in_string = not in_string
                continue
            if in_string:
                continue
            if char == '{':
                stack.append('}')
            elif char == '[':
                stack.append(']')
            elif char == '}' and stack and stack[-1] == '}':
                stack.pop()
            elif char == ']' and stack and stack[-1] == ']':
                stack.pop()
        
        return stack

    def extract_from_file(self, file_content: str) -> Dict:
        """
        Extract all documents, entities, and relationships from a consolidated file
        
        Args:
            file_content: The full text content of the uploaded file
            
        Returns:
            Dict containing documents, base_station_types, and global_relationships
        """
        try:
            # For very large files, we may need to chunk. For now, use a reasonable limit
            # The model context is 32k tokens, so we can handle larger texts
            content_limit = 30000  # Characters, roughly 7500 tokens
            prompt_content = file_content[:content_limit]
            
            if len(file_content) > content_limit:
                logger.warning(f"File content truncated from {len(file_content)} to {content_limit} characters")
            
            prompt = self.prompt_template.format(document_text=prompt_content)
            
            # Call Groq API
            chat_completion = self.client.chat.completions.create(
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert in extracting structured knowledge graph data from technical documentation. Extract all documents, entities, and relationships. Return ONLY valid JSON, no markdown formatting or extra text."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                model=self.model,
                temperature=0.1,
                max_tokens=16000,  # Increased to prevent truncation
            )
            
            # Parse response
            response_text = chat_completion.choices[0].message.content
            logger.debug(f"Raw LLM response length: {len(response_text)} characters")
            
            # Extract JSON from response - handle various markdown formats
            response_text = response_text.strip()
            if response_text.startswith("```json"):
                response_text = response_text[7:]
            elif response_text.startswith("```"):
                response_text = response_text[3:]
            
            if response_text.endswith("```"):
                response_text = response_text[:-3]
            
            response_text = response_text.strip()
            
            # Try to parse JSON
            try:
                extracted_data = json.loads(response_text)
            except json.JSONDecodeError as json_err:
                logger.warning(f"JSON decode error: {json_err}")
                logger.info("Attempting JSON repair...")
                
                # Try truncation repair - the JSON was likely cut off mid-generation
                repaired_json = self._repair_truncated_json(response_text)
                
                if repaired_json:
                    try:
                        extracted_data = json.loads(repaired_json)
                        logger.info(f"JSON truncation repair successful - recovered {len(repaired_json)} chars")
                    except json.JSONDecodeError as repair_err:
                        logger.error(f"Truncation repair failed: {repair_err}")
                        # Fall back to simple brace matching
                        first_brace = response_text.find('{')
                        last_brace = response_text.rfind('}')
                        
                        if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
                            response_text = response_text[first_brace:last_brace+1]
                            logger.info(f"Trying simple brace extraction: {len(response_text)} characters")
                            extracted_data = json.loads(response_text)
                        else:
                            raise
                else:
                    logger.error("Could not repair truncated JSON")
                    raise json_err
            
            # Validate structure
            if not isinstance(extracted_data, dict):
                raise ValueError("Response is not a dictionary")
            
            # Ensure required keys exist
            if "documents" not in extracted_data:
                extracted_data["documents"] = []
            if "base_station_types" not in extracted_data:
                extracted_data["base_station_types"] = []
            if "global_relationships" not in extracted_data:
                extracted_data["global_relationships"] = []
            
            logger.info(f"Successfully extracted: {len(extracted_data['documents'])} documents, {len(extracted_data['base_station_types'])} BS types")
            return extracted_data
            
        except json.JSONDecodeError as e:
            logger.error(f"Final JSON decode error: {e}")
            logger.error(f"Response text (first 1000 chars): {response_text[:1000]}")
            return {
                "documents": [],
                "base_station_types": [],
                "global_relationships": []
            }
        except Exception as e:
            logger.error(f"Error extracting from file: {e}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
            return {
                "documents": [],
                "base_station_types": [],
                "global_relationships": []
            }


# Initialize the file extractor
file_extractor = FileExtractor()


@router.post("/ingest_file", response_model=IngestFileResponse)
async def ingest_file(file: UploadFile = File(...)):
    """
    Ingest a consolidated .txt file containing summaries of multiple documents
    
    Process:
    1. Read the uploaded .txt file
    2. Use LLM to extract all documents, entities, and relationships
    3. Create nodes for each document and its related entities
    4. Create relationships between documents and entities
    5. Return statistics
    
    The file should contain structured information about documents, including:
    - Document IDs and titles
    - Document types and versions
    - Base station types and their properties
    - References between documents
    - Entities and categories
    """
    try:
        # Validate file type
        if not file.filename.endswith('.txt'):
            raise HTTPException(
                status_code=400, 
                detail="Only .txt files are accepted. Please upload a text file."
            )
        
        logger.info(f"[INGEST_FILE] Starting ingestion for file: {file.filename}")
        
        # Read file content
        content = await file.read()
        try:
            file_content = content.decode('utf-8')
        except UnicodeDecodeError:
            file_content = content.decode('latin-1')
        
        logger.info(f"[INGEST_FILE] File size: {len(file_content)} characters")
        
        # Step 1: Extract all documents and relationships using LLM
        logger.info("[INGEST_FILE] Extracting documents and relationships using LLM")
        extracted_data = file_extractor.extract_from_file(file_content)
        
        documents = extracted_data.get("documents", [])
        base_station_types = extracted_data.get("base_station_types", [])
        global_relationships = extracted_data.get("global_relationships", [])
        
        logger.info(f"[INGEST_FILE] Extracted {len(documents)} documents, {len(base_station_types)} base station types")
        
        # Initialize counters
        total_nodes_created = 0
        total_relationships_created = 0
        documents_processed = 0
        document_results = []
        
        # Keep track of created nodes for relationship linking
        document_node_ids = {}
        bs_type_node_ids = {}
        
        # Step 2: Create Base Station Type nodes first
        logger.info("[INGEST_FILE] Creating base station type nodes")
        for bs_type in base_station_types:
            bs_name = bs_type.get("name", "Unknown")
            bs_node_id = neo4j_client.create_base_station_type_node(bs_name)
            bs_type_node_ids[bs_name] = bs_node_id
            total_nodes_created += 1
            
            # If there are additional properties, we could update the node here
            # For now, we just track the node ID
        
        # Step 3: Create Document nodes and their related entities
        logger.info("[INGEST_FILE] Creating document nodes and relationships")
        for doc in documents:
            doc_id = doc.get("document_id", f"doc_{documents_processed}")
            doc_title = doc.get("title", "")
            doc_type = doc.get("document_type", "document")
            doc_version = doc.get("version", "1.0.0")
            
            logger.info(f"[INGEST_FILE] Processing document: {doc_id}")
            
            doc_nodes_created = 0
            doc_relationships_created = 0
            
            # Create document node
            doc_node_id = neo4j_client.create_document_node(
                document_id=doc_id,
                version=doc_version,
                doc_type=doc_type,
                text=doc_title  # Store title as the text
            )
            document_node_ids[doc_id] = doc_node_id
            doc_nodes_created += 1
            
            # Create relationships to base station types (APPLIES_TO)
            for bs_name in doc.get("applies_to", []):
                if bs_name in bs_type_node_ids:
                    bs_node_id = bs_type_node_ids[bs_name]
                else:
                    bs_node_id = neo4j_client.create_base_station_type_node(bs_name)
                    bs_type_node_ids[bs_name] = bs_node_id
                    doc_nodes_created += 1
                
                neo4j_client.create_relationship(doc_node_id, bs_node_id, "APPLIES_TO")
                doc_relationships_created += 1
            
            # Create entity nodes and relationships
            for entity in doc.get("entities", []):
                entity_node_id = neo4j_client.create_entity_node(entity)
                doc_nodes_created += 1
                neo4j_client.create_relationship(doc_node_id, entity_node_id, "DEFINES")
                doc_relationships_created += 1
            
            # Create category nodes and relationships
            for category in doc.get("categories", []):
                cat_node_id = neo4j_client.create_category_node(category)
                doc_nodes_created += 1
                neo4j_client.create_relationship(doc_node_id, cat_node_id, "BELONGS_TO")
                doc_relationships_created += 1
            
            # Create tag nodes and relationships
            for tag in doc.get("tags", []):
                tag_node_id = neo4j_client.create_tag_node(tag)
                doc_nodes_created += 1
                neo4j_client.create_relationship(doc_node_id, tag_node_id, "TAGGED_WITH")
                doc_relationships_created += 1
            
            # Track results for this document
            document_results.append({
                "document_id": doc_id,
                "title": doc_title,
                "nodes_created": doc_nodes_created,
                "relationships_created": doc_relationships_created
            })
            
            total_nodes_created += doc_nodes_created
            total_relationships_created += doc_relationships_created
            documents_processed += 1
        
        # Step 4: Create global relationships (REFERENCES between documents)
        logger.info("[INGEST_FILE] Creating global relationships between documents")
        for rel in global_relationships:
            source = rel.get("source")
            target = rel.get("target")
            rel_type = rel.get("type", "RELATES_TO")
            
            if not source or not target:
                continue
            
            # Get or create source node
            if source in document_node_ids:
                source_node_id = document_node_ids[source]
            else:
                # Source might be a document we haven't seen yet
                source_node_id = neo4j_client.create_document_node(
                    document_id=source,
                    version="1.0.0",
                    doc_type="document",
                    text=source
                )
                document_node_ids[source] = source_node_id
                total_nodes_created += 1
            
            # Get or create target node based on relationship type
            if target in document_node_ids:
                target_node_id = document_node_ids[target]
            elif target in bs_type_node_ids:
                target_node_id = bs_type_node_ids[target]
            elif rel_type == "REFERENCES":
                # Target is likely a document
                target_node_id = neo4j_client.create_document_node(
                    document_id=target,
                    version="1.0.0",
                    doc_type="document",
                    text=target
                )
                document_node_ids[target] = target_node_id
                total_nodes_created += 1
            elif rel_type == "APPLIES_TO":
                # Target is a base station type
                target_node_id = neo4j_client.create_base_station_type_node(target)
                bs_type_node_ids[target] = target_node_id
                total_nodes_created += 1
            else:
                # Default to entity node
                target_node_id = neo4j_client.create_entity_node(target)
                total_nodes_created += 1
            
            neo4j_client.create_relationship(source_node_id, target_node_id, rel_type)
            total_relationships_created += 1
        
        logger.info(f"[INGEST_FILE] Completed. Documents: {documents_processed}, Nodes: {total_nodes_created}, Relationships: {total_relationships_created}")
        
        return IngestFileResponse(
            success=True,
            message=f"Successfully ingested {documents_processed} documents from {file.filename}",
            documents_processed=documents_processed,
            total_nodes_created=total_nodes_created,
            total_relationships_created=total_relationships_created,
            documents=document_results
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[ERROR] Exception during file ingestion: {str(e)}")
        import traceback
        logger.error(f"[ERROR] Traceback:\n{traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Error ingesting file: {str(e)}")
