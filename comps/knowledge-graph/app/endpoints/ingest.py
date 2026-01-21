"""Ingest endpoint for document ingestion into the knowledge graph"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict, Optional
from graph.client import Neo4jClient
from llm.extractor import GroqExtractor
import logging

# Configure logging
logger = logging.getLogger(__name__)

router = APIRouter()

# Initialize clients
neo4j_client = Neo4jClient()
groq_extractor = GroqExtractor()


class IngestRequest(BaseModel):
    """Request model for document ingestion"""
    document_id: str
    text: str
    document_type: str = "document"
    version: Optional[str] = None


class IngestResponse(BaseModel):
    """Response model for document ingestion"""
    success: bool
    message: str
    nodes_created: int
    relationships_created: int
    entities: Dict


@router.post("/ingest", response_model=IngestResponse)
async def ingest_document(request: IngestRequest):
    """
    Ingest a document into the knowledge graph
    
    Process:
    1. Extract entities and relationships using Groq LLM
    2. Create nodes in Neo4j (Document, BaseStationType, Standard, TestType)
    3. Create relationships (APPLIES_TO, REFERENCES, COVERS_TEST)
    4. Return statistics
    """
    try:
        logger.info(f"[CHECKPOINT 1] Starting ingestion for document: {request.document_id}")
        
        # Extract version from document_id if not provided
        version = request.version
        print("Ingesting document:", request.document_id)
        print('-'*40)
        print(version)
        if not version:
            # Try to extract version from document_id (e.g., TS38.141-1_v15.2.0)
            import re
            version_match = re.search(r'v(\d+\.\d+\.\d+)', request.document_id)
            if version_match:
                version = version_match.group(1)
            else:
                version = "1.0.0"
        
        logger.info(f"[CHECKPOINT 2] Document version: {version}")
        
        # Step 1: Extract entities using Groq LLM
        logger.info(f"[CHECKPOINT 3] Calling Groq extractor for entity extraction")
        entities = groq_extractor.extract_entities(request.text)
        print("Extracted entities:", entities)
        logger.info(f"[CHECKPOINT 4] Entities extracted: {len(entities)} entity types")
        logger.info(f"[CHECKPOINT 4] Entities extracted: {len(entities)} entity types")
        
        # Initialize counters
        nodes_created = 0
        relationships_created = 0
        
        logger.info(f"[CHECKPOINT 5] Creating document node")
        # Step 2: Create Document node
        doc_node_id = neo4j_client.create_document_node(
            document_id=request.document_id,
            version=version,
            doc_type=request.document_type,
            text=request.text
        )
        nodes_created += 1
        print('Step 2 completed: Document node created.')
        print('-'*40)
        logger.info(f"[CHECKPOINT 6] Document node created successfully. Node ID: {doc_node_id}")
        
        
        # Step 3: Create BaseStationType nodes and relationships (backward compatibility)
        logger.info(f"[CHECKPOINT 7] Processing base_station_types: {len(entities.get('base_station_types', []))} items")
        for bs_type in entities.get("base_station_types", []):
            bs_node_id = neo4j_client.create_base_station_type_node(bs_type)
            nodes_created += 1
            
            neo4j_client.create_relationship(doc_node_id, bs_node_id, "APPLIES_TO")
            relationships_created += 1
        
        logger.info(f"[CHECKPOINT 8] Processing entities: {len(entities.get('entities', []))} items")
        # Step 3b: Create Entity nodes and relationships (new structure)
        for entity in entities.get("entities", []):
            logger.info(f"  Creating entity node: {entity}")
            entity_node_id = neo4j_client.create_entity_node(entity)
            nodes_created += 1
            
            logger.info(f"  Creating relationship: Document -> {entity}")
            neo4j_client.create_relationship(doc_node_id, entity_node_id, "RELATES_TO")
            relationships_created += 1
        
        logger.info(f"[CHECKPOINT 9] Processing standards: {len(entities.get('standards', []))} items")
        # Step 4: Create Standard/Category nodes and relationships
        for standard in entities.get("standards", []):
            std_node_id = neo4j_client.create_standard_node(standard)
            nodes_created += 1
            
            neo4j_client.create_relationship(doc_node_id, std_node_id, "REFERENCES")
            relationships_created += 1
        
        logger.info(f"[CHECKPOINT 10] Processing categories: {len(entities.get('categories', []))} items")
        for category in entities.get("categories", []):
            cat_node_id = neo4j_client.create_category_node(category)
            nodes_created += 1
            
            neo4j_client.create_relationship(doc_node_id, cat_node_id, "BELONGS_TO")
            relationships_created += 1
        
        logger.info(f"[CHECKPOINT 11] Processing test_types: {len(entities.get('test_types', []))} items")
        # Step 5: Create TestType/Tag nodes and relationships
        for test_type in entities.get("test_types", []):
            test_node_id = neo4j_client.create_test_type_node(test_type)
            nodes_created += 1
            
            neo4j_client.create_relationship(doc_node_id, test_node_id, "COVERS_TEST")
            relationships_created += 1
        
        logger.info(f"[CHECKPOINT 12] Processing tags: {len(entities.get('tags', []))} items")
        for tag in entities.get("tags", []):
            tag_node_id = neo4j_client.create_tag_node(tag)
            nodes_created += 1
            
            neo4j_client.create_relationship(doc_node_id, tag_node_id, "TAGGED_WITH")
            relationships_created += 1
        
        logger.info(f"[CHECKPOINT 13] Processing relationships: {len(entities.get('relationships', []))} items")
        # Step 6: Handle explicit relationships from LLM
        for rel in entities.get("relationships", []):
            rel_type = rel.get("type", "RELATES_TO")
            target = rel.get("target")
            
            logger.info(f"  Processing relationship: {rel_type} -> {target}")
            
            if not target:
                logger.warning(f"  Skipping relationship with no target: {rel}")
                continue
                
            # Handle different relationship types
            if rel_type == "APPLIES_TO":
                target_node_id = neo4j_client.create_base_station_type_node(target)
            elif rel_type == "REFERENCES":
                target_node_id = neo4j_client.create_standard_node(target)
            elif rel_type == "COVERS_TEST":
                target_node_id = neo4j_client.create_test_type_node(target)
            elif rel_type == "BELONGS_TO":
                target_node_id = neo4j_client.create_category_node(target)
            elif rel_type == "TAGGED_WITH":
                target_node_id = neo4j_client.create_tag_node(target)
            else:
                # Default to entity node for unknown types
                target_node_id = neo4j_client.create_entity_node(target)
            
            logger.info(f"  Creating relationship in Neo4j")
            neo4j_client.create_relationship(doc_node_id, target_node_id, rel_type)
            relationships_created += 1
        
        logger.info(f"[CHECKPOINT 14] Creating response object")
        logger.info(f"  Total nodes created: {nodes_created}")
        logger.info(f"  Total relationships created: {relationships_created}")
        logger.info(f"  Total nodes created: {nodes_created}")
        logger.info(f"  Total relationships created: {relationships_created}")
        
        return IngestResponse(
            success=True,
            message=f"Successfully ingested document {request.document_id}",
            nodes_created=nodes_created,
            relationships_created=relationships_created,
            entities=entities
        )
        
    except Exception as e:
        logger.error(f"[ERROR] Exception during ingestion: {str(e)}")
        logger.error(f"[ERROR] Exception type: {type(e).__name__}")
        import traceback
        logger.error(f"[ERROR] Traceback:\n{traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Error ingesting document: {str(e)}")
