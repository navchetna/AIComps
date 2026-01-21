"""JSON ingest endpoint for processing structured JSON documents (e.g., from PDF parsers)"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict, Any, Optional, List
from graph.client import Neo4jClient
from llm.extractor import GroqExtractor
import hashlib
import json
import re
import logging

# Configure logging
logger = logging.getLogger(__name__)

router = APIRouter()

# Initialize clients
neo4j_client = Neo4jClient()
groq_extractor = GroqExtractor()


class JSONIngestRequest(BaseModel):
    """Request model for JSON document ingestion"""
    json_data: Dict[str, Any]
    document_id: Optional[str] = None
    document_type: str = "structured_document"


class JSONIngestResponse(BaseModel):
    """Response model for JSON document ingestion"""
    success: bool
    message: str
    document_id: str
    nodes_created: int
    relationships_created: int
    extracted_content: Dict[str, Any]
    entities: Dict


def extract_text_from_json(data: Any, section_name: str = "") -> str:
    """
    Recursively extract all text content from JSON structure.
    Handles nested dictionaries and lists.
    """
    text_parts = []
    
    if isinstance(data, dict):
        # Extract content if it exists
        if 'content' in data:
            content = data.get('content')
            if isinstance(content, list):
                for item in content:
                    if isinstance(item, dict) and item.get('type') == 'text':
                        text_parts.append(item.get('content', ''))
                    elif isinstance(item, str):
                        text_parts.append(item)
            elif isinstance(content, str):
                text_parts.append(content)
        
        # Recursively process children
        if 'children' in data:
            children = data.get('children')
            if isinstance(children, list):
                for child in children:
                    text_parts.append(extract_text_from_json(child))
            elif isinstance(children, dict):
                text_parts.append(extract_text_from_json(children))
        
        # Process other dictionary keys
        for key, value in data.items():
            if key not in ['content', 'children', 'type']:
                if isinstance(value, dict):
                    # This might be a section like "1 Scope", "2 References"
                    text_parts.append(extract_text_from_json(value, section_name=key))
                elif isinstance(value, list):
                    for item in value:
                        text_parts.append(extract_text_from_json(item))
    
    elif isinstance(data, list):
        for item in data:
            text_parts.append(extract_text_from_json(item))
    
    elif isinstance(data, str):
        text_parts.append(data)
    
    return ' '.join(filter(None, text_parts))


def extract_sections(data: Dict[str, Any]) -> Dict[str, str]:
    """
    Extract Scope and References sections from PDF parser JSON structure.
    Expected structure: root -> children -> [{"1 Scope": {...}}, {"2 References": {...}}]
    Each section has: {"content": [{"type": "text", "content": "actual text"}]}
    """
    sections = {}
    
    # Navigate to root -> children
    if 'root' in data and 'children' in data['root']:
        children = data['root']['children']
        
        if isinstance(children, list):
            for child in children:
                if isinstance(child, dict):
                    for key, value in child.items():
                        key_lower = key.lower()
                        
                        # Match patterns like "1 Scope", "2 References", etc.
                        if 'scope' in key_lower and 'scope' not in sections:
                            # Extract content array -> text items
                            if isinstance(value, dict) and 'content' in value:
                                text_parts = []
                                for content_item in value['content']:
                                    if isinstance(content_item, dict) and content_item.get('type') == 'text':
                                        text_parts.append(content_item.get('content', ''))
                                sections['scope'] = ' '.join(text_parts)
                                logger.info(f"[EXTRACT] Found Scope section: {len(sections['scope'])} chars")
                        
                        elif 'reference' in key_lower and 'references' not in sections:
                            # Extract content array -> text items
                            if isinstance(value, dict) and 'content' in value:
                                text_parts = []
                                for content_item in value['content']:
                                    if isinstance(content_item, dict) and content_item.get('type') == 'text':
                                        text_parts.append(content_item.get('content', ''))
                                sections['references'] = ' '.join(text_parts)
                                logger.info(f"[EXTRACT] Found References section: {len(sections['references'])} chars")
    
    return sections


def extract_document_metadata(data: Dict[str, Any]) -> Dict[str, str]:
    """
    Extract document metadata from JSON (title, version, date, etc.)
    """
    metadata = {}
    
    # Extract from root content if it exists
    root_content = ""
    if 'root' in data and 'content' in data['root']:
        content_list = data['root']['content']
        if isinstance(content_list, list) and len(content_list) > 0:
            first_content = content_list[0]
            if isinstance(first_content, dict):
                root_content = first_content.get('content', '')
    
    # Try to extract version number
    version_match = re.search(r'[vV](\d+\.\d+\.\d+)', root_content)
    if version_match:
        metadata['version'] = version_match.group(1)
    
    # Try to extract date
    date_match = re.search(r'\((\d{4}-\d{2})\)', root_content)
    if date_match:
        metadata['date'] = date_match.group(1)
    
    # Try to extract document ID/number (e.g., TR 121 905, TS 38.141)
    doc_id_match = re.search(r'(TR|TS)\s+(\d+[\.\s]\d+)', root_content)
    if doc_id_match:
        metadata['doc_number'] = f"{doc_id_match.group(1)} {doc_id_match.group(2)}"
    
    # Extract title (usually first heading or bold text)
    title_match = re.search(r'^#\s+(.+)$', root_content, re.MULTILINE)
    if title_match:
        metadata['title'] = title_match.group(1).strip()
    
    return metadata


@router.post("/ingest_json", response_model=JSONIngestResponse)
async def ingest_json_document(request: Dict[str, Any]):
    """
    Ingest a JSON document (e.g., from PDF parser output_tree.json) into the knowledge graph.
    
    Process:
    1. Extract all text content from nested JSON structure
    2. Extract specific sections (Scope, References, etc.) if present
    3. Extract metadata (version, date, document ID)
    4. Use Groq LLM to extract entities and relationships from combined text
    5. Create nodes in Neo4j
    6. Return statistics and extracted information
    
    Example JSON structure (from PDF parser):
    {
      "root": {
        "content": [{"type": "text", "content": "Document title and header"}],
        "children": [
          {
            "1 Scope": {
              "content": [{"type": "text", "content": "Scope text..."}]
            },
            "2 References": {
              "content": [{"type": "text", "content": "References text..."}]
            }
          }
        ]
      }
    }
    """
    try:
        logger.info(f"[JSON CHECKPOINT 1] Starting JSON ingestion")
        
        # Handle both wrapped and direct JSON formats
        if "json_data" in request:
            # Wrapped format
            json_data = request["json_data"]
            document_id = request.get("document_id")
            document_type = request.get("document_type", "structured_document")
            logger.info(f"[JSON CHECKPOINT 1.1] Using wrapped JSON format")
        else:
            # Direct format (raw PDF parser output)
            json_data = request
            document_id = None
            document_type = "structured_document"
            logger.info(f"[JSON CHECKPOINT 1.1] Using direct JSON format")
        
        # Generate document ID if not provided
        if document_id:
            logger.info(f"[JSON CHECKPOINT 2] Using provided document_id: {document_id}")
        else:
            # Create hash-based ID from JSON content
            json_str = json.dumps(json_data, sort_keys=True)
            hash_id = hashlib.md5(json_str.encode()).hexdigest()[:12]
            document_id = f"json_doc_{hash_id}"
            logger.info(f"[JSON CHECKPOINT 2] Generated document_id: {document_id}")
        
        # Extract document metadata
        logger.info(f"[JSON CHECKPOINT 3] Extracting document metadata")
        metadata = extract_document_metadata(json_data)
        logger.info(f"[JSON CHECKPOINT 3.1] Metadata extracted: {metadata}")
        
        # Extract specific sections
        logger.info(f"[JSON CHECKPOINT 4] Extracting sections")
        sections = extract_sections(json_data)
        logger.info(f"[JSON CHECKPOINT 4.1] Sections found: {list(sections.keys())}")
        for section_name, section_content in sections.items():
            content_preview = section_content[:100] if isinstance(section_content, str) else str(type(section_content))
            logger.info(f"[JSON CHECKPOINT 4.2] Section '{section_name}' type: {type(section_content).__name__}, preview: {content_preview}")
        
        # Extract all text content
        logger.info(f"[JSON CHECKPOINT 5] Extracting full text content")
        full_text = extract_text_from_json(json_data)
        logger.info(f"[JSON CHECKPOINT 5.1] Full text extracted: {len(full_text)} characters")
        
        # Combine text for entity extraction (prioritize sections if available)
        logger.info(f"[JSON CHECKPOINT 6] Combining text for extraction")
        text_for_extraction = ""
        if sections:
            # Prioritize important sections
            if 'scope' in sections:
                text_for_extraction += f"Scope: {sections['scope'][:1000]} "
                logger.info(f"[JSON CHECKPOINT 6.1] Added scope section: {len(sections['scope'])} chars")
            if 'abstract' in sections:
                text_for_extraction += f"Abstract: {sections['abstract'][:1000]} "
                logger.info(f"[JSON CHECKPOINT 6.2] Added abstract section: {len(sections['abstract'])} chars")
            if 'references' in sections:
                text_for_extraction += f"References: {sections['references'][:500]} "
                logger.info(f"[JSON CHECKPOINT 6.3] Added references section: {len(sections['references'])} chars")
        
        # Add beginning of full text if not enough from sections
        if len(text_for_extraction) < 1000:
            text_for_extraction += full_text[:2000]
            logger.info(f"[JSON CHECKPOINT 6.4] Added full text prefix")
        
        # Truncate to avoid token limits
        text_for_extraction = text_for_extraction[:4000]
        logger.info(f"[JSON CHECKPOINT 6.5] Final extraction text length: {len(text_for_extraction)} characters")
        
        # Extract entities using Groq LLM
        logger.info(f"[JSON CHECKPOINT 7] Calling Groq LLM for entity extraction")
        try:
            extraction_result = groq_extractor.extract_entities(text_for_extraction)
            logger.info(f"[JSON CHECKPOINT 7.1] LLM extraction successful")
            logger.info(f"[JSON CHECKPOINT 7.2] Extracted entities: {extraction_result.get('entities', [])}")
        except Exception as e:
            # Fallback to basic extraction if LLM fails
            logger.error(f"[JSON CHECKPOINT 7.3] LLM extraction failed: {str(e)}")
            print(f"LLM extraction failed, using fallback: {str(e)}")
            extraction_result = {
                'entities': [],
                'categories': [document_type],
                'tags': list(metadata.keys()),
                'base_station_types': [],
                'standards': [],
                'test_types': []
            }
            logger.info(f"[JSON CHECKPOINT 7.4] Using fallback extraction result")
        
        # Enhance extraction with metadata
        logger.info(f"[JSON CHECKPOINT 8] Enhancing extraction with metadata")
        if metadata.get('doc_number'):
            extraction_result['entities'].append(metadata['doc_number'])
            logger.info(f"[JSON CHECKPOINT 8.1] Added doc_number to entities: {metadata['doc_number']}")
        
        # Create version string for Neo4j
        version = metadata.get('version', '1.0')
        logger.info(f"[JSON CHECKPOINT 9] Using version: {version}")
        
        # Create document node in Neo4j
        logger.info(f"[JSON CHECKPOINT 10] Creating document node in Neo4j")
        combined_text = full_text[:5000] if len(full_text) > 5000 else full_text
        doc_node_id = neo4j_client.create_document_node(
            document_id=document_id,
            version=version,
            doc_type=document_type,
            text=combined_text
        )
        logger.info(f"[JSON CHECKPOINT 10.1] Document node created: {doc_node_id}")
        
        nodes_created = 1  # Document node
        relationships_created = 0
        
        # Create entity nodes and relationships
        logger.info(f"[JSON CHECKPOINT 11] Processing entities: {len(extraction_result.get('entities', []))} items")
        for entity in extraction_result.get('entities', []):
            logger.info(f"  Creating entity node: {entity}")
            entity_node_id = neo4j_client.create_entity_node(entity)
            neo4j_client.create_relationship(doc_node_id, entity_node_id, "DEFINES")
            nodes_created += 1
            relationships_created += 1
        logger.info(f"[JSON CHECKPOINT 11.1] Entities processed")
        
        # Create category nodes and relationships
        logger.info(f"[JSON CHECKPOINT 12] Processing categories: {len(extraction_result.get('categories', []))} items")
        for category in extraction_result.get('categories', []):
            logger.info(f"  Creating category node: {category}")
            category_node_id = neo4j_client.create_category_node(category)
            neo4j_client.create_relationship(doc_node_id, category_node_id, "BELONGS_TO")
            nodes_created += 1
            relationships_created += 1
        logger.info(f"[JSON CHECKPOINT 12.1] Categories processed")
        
        # Create tag nodes and relationships
        logger.info(f"[JSON CHECKPOINT 13] Processing tags: {len(extraction_result.get('tags', []))} items")
        for tag in extraction_result.get('tags', []):
            logger.info(f"  Creating tag node: {tag}")
            tag_node_id = neo4j_client.create_tag_node(tag)
            neo4j_client.create_relationship(doc_node_id, tag_node_id, "TAGGED_WITH")
            nodes_created += 1
            relationships_created += 1
        logger.info(f"[JSON CHECKPOINT 13.1] Tags processed")
        
        # Create referenced document nodes and relationships
        logger.info(f"[JSON CHECKPOINT 13.5] Processing referenced documents: {len(extraction_result.get('referenced_documents', []))} items")
        for ref_doc in extraction_result.get('referenced_documents', []):
            logger.info(f"  Creating referenced document node: {ref_doc}")
            # Create as a Document node (placeholder until the actual document is ingested)
            ref_node_id = neo4j_client.create_entity_node(ref_doc)
            neo4j_client.create_relationship(doc_node_id, ref_node_id, "REFERENCES")
            nodes_created += 1
            relationships_created += 1
        logger.info(f"[JSON CHECKPOINT 13.6] Referenced documents processed")
        
        # Prepare extracted content for response
        logger.info(f"[JSON CHECKPOINT 14] Preparing response")
        
        # Only include scope and references sections in response
        filtered_sections = {}
        if 'scope' in sections:
            filtered_sections['scope'] = sections['scope']
            logger.info(f"[JSON CHECKPOINT 14.1] Including scope section: {len(sections['scope'])} chars")
        if 'references' in sections:
            filtered_sections['references'] = sections['references']
            logger.info(f"[JSON CHECKPOINT 14.2] Including references section: {len(sections['references'])} chars")
        
        extracted_content = {
            'scope': filtered_sections.get('scope', ''),
            'references': filtered_sections.get('references', ''),
            'scope_summary': extraction_result.get('scope_summary', ''),
            'referenced_documents': extraction_result.get('referenced_documents', []),
            'metadata': metadata,
            'text_length': len(full_text),
            'section_count': len(filtered_sections)
        }
        
        logger.info(f"[JSON CHECKPOINT 15] JSON ingestion complete")
        logger.info(f"  Total nodes created: {nodes_created}")
        logger.info(f"  Total relationships created: {relationships_created}")
        
        return JSONIngestResponse(
            success=True,
            message="JSON document ingested successfully",
            document_id=document_id,
            nodes_created=nodes_created,
            relationships_created=relationships_created,
            extracted_content=extracted_content,
            entities=extraction_result
        )
        
    except Exception as e:
        logger.error(f"[JSON ERROR] Exception during JSON ingestion: {str(e)}")
        logger.error(f"[JSON ERROR] Exception type: {type(e).__name__}")
        import traceback
        logger.error(f"[JSON ERROR] Traceback:\n{traceback.format_exc()}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to ingest JSON document: {str(e)}"
        )


@router.post("/ingest_json_file", response_model=JSONIngestResponse)
async def ingest_json_file_path(
    file_path: str,
    document_id: Optional[str] = None,
    document_type: str = "structured_document"
):
    """
    Ingest a JSON file from filesystem path.
    
    Example:
    POST /ingest_json_file?file_path=/path/to/output_tree.json
    """
    try:
        logger.info(f"[JSON FILE CHECKPOINT 1] Ingesting JSON file: {file_path}")
        import os
        
        if not os.path.exists(file_path):
            logger.error(f"[JSON FILE ERROR] File not found: {file_path}")
            raise HTTPException(status_code=404, detail=f"File not found: {file_path}")
        
        logger.info(f"[JSON FILE CHECKPOINT 2] Reading file from disk")
        with open(file_path, 'r', encoding='utf-8') as f:
            json_data = json.load(f)
        
        logger.info(f"[JSON FILE CHECKPOINT 3] File loaded successfully, size: {len(json.dumps(json_data))} bytes")
        
        # Use filename as document_id if not provided
        if not document_id:
            filename = os.path.basename(file_path)
            document_id = os.path.splitext(filename)[0]
            logger.info(f"[JSON FILE CHECKPOINT 4] Generated document_id from filename: {document_id}")
        else:
            logger.info(f"[JSON FILE CHECKPOINT 4] Using provided document_id: {document_id}")
        
        # Create request and process
        logger.info(f"[JSON FILE CHECKPOINT 5] Processing JSON content")
        request = JSONIngestRequest(
            json_data=json_data,
            document_id=document_id,
            document_type=document_type
        )
        
        return await ingest_json_document(request)
        
    except json.JSONDecodeError as e:
        logger.error(f"[JSON FILE ERROR] Invalid JSON: {str(e)}")
        raise HTTPException(
            status_code=400,
            detail=f"Invalid JSON file: {str(e)}"
        )
    except Exception as e:
        logger.error(f"[JSON FILE ERROR] Exception: {str(e)}")
        import traceback
        logger.error(f"[JSON FILE ERROR] Traceback:\n{traceback.format_exc()}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to ingest JSON file: {str(e)}"
        )
