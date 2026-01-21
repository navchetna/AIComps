"""Query endpoint for intelligent document retrieval"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Optional
from graph.client import Neo4jClient
from utils.entity_extractor import EntityExtractor

router = APIRouter()

# Initialize clients
neo4j_client = Neo4jClient()
entity_extractor = EntityExtractor()


class QueryRequest(BaseModel):
    """Request model for document query"""
    query: str
    max_documents: int = 5


class QueryResponse(BaseModel):
    """Response model for document query"""
    document_ids: List[str]
    metadata: Dict


@router.post("/query", response_model=QueryResponse)
async def query_documents(request: QueryRequest):
    """
    Query the knowledge graph for relevant documents
    
    Process:
    1. Extract entities from query using rule-based extraction
    2. Perform graph traversal to find relevant documents
    3. Get latest versions of documents
    4. Return document IDs with metadata
    """
    try:
        # Step 1: Extract entities from query
        entities = entity_extractor.extract_from_query(request.query)
        
        # Step 2: Find documents by different entity types
        document_set = set()
        matched_entities = {
            "base_station_types": [],
            "standards": [],
            "test_types": [],
            "entities": [],
            "categories": [],
            "tags": []
        }
        
        # Search by base station types (backward compatibility)
        for bs_type in entities.get("base_station_types", []):
            docs = neo4j_client.find_documents_by_base_station_type(bs_type, request.max_documents)
            for doc in docs:
                document_set.add(doc["document_id"])
                matched_entities["base_station_types"].append(bs_type)
        
        # Search by standards (backward compatibility)
        for standard in entities.get("standards", []):
            docs = neo4j_client.find_documents_by_standard(standard, request.max_documents)
            for doc in docs:
                document_set.add(doc["document_id"])
                matched_entities["standards"].append(standard)
        
        # Search by test types (backward compatibility)
        for test_type in entities.get("test_types", []):
            docs = neo4j_client.find_documents_by_test_type(test_type, request.max_documents)
            for doc in docs:
                document_set.add(doc["document_id"])
                matched_entities["test_types"].append(test_type)
        
        # Search by general entities
        for entity in entities.get("entities", []):
            docs = neo4j_client.find_documents_by_entity(entity, request.max_documents)
            for doc in docs:
                document_set.add(doc["document_id"])
                matched_entities["entities"].append(entity)
        
        # Search by categories
        for category in entities.get("categories", []):
            docs = neo4j_client.find_documents_by_category(category, request.max_documents)
            for doc in docs:
                document_set.add(doc["document_id"])
                matched_entities["categories"].append(category)
        
        # Search by tags
        for tag in entities.get("tags", []):
            docs = neo4j_client.find_documents_by_tag(tag, request.max_documents)
            for doc in docs:
                document_set.add(doc["document_id"])
                matched_entities["tags"].append(tag)
        
        # Convert to list and limit
        document_ids = list(document_set)[:request.max_documents]
        
        # Step 3: Get latest versions
        if document_ids:
            latest_document_ids = neo4j_client.get_latest_document_versions(document_ids)
        else:
            latest_document_ids = []
        
        # Step 4: Build metadata
        reasoning = []
        if matched_entities["entities"]:
            reasoning.append(
                f"Found documents related to {', '.join(set(matched_entities['entities']))}"
            )
        if matched_entities["categories"]:
            reasoning.append(
                f"Found documents in categories: {', '.join(set(matched_entities['categories']))}"
            )
        if matched_entities["tags"]:
            reasoning.append(
                f"Found documents tagged with {', '.join(set(matched_entities['tags']))}"
            )
        if matched_entities["base_station_types"]:
            reasoning.append(
                f"Found documents applicable to {', '.join(set(matched_entities['base_station_types']))}"
            )
        if matched_entities["standards"]:
            reasoning.append(
                f"Found documents referencing {', '.join(set(matched_entities['standards']))}"
            )
        if matched_entities["test_types"]:
            reasoning.append(
                f"Found documents covering {', '.join(set(matched_entities['test_types']))} tests"
            )
        
        if not reasoning:
            reasoning.append("No specific entities found in query. Returning general search results.")
        
        metadata = {
            "matched_entities": list(set(matched_entities["entities"])),
            "matched_categories": list(set(matched_entities["categories"])),
            "matched_tags": list(set(matched_entities["tags"])),
            "matched_base_station_types": list(set(matched_entities["base_station_types"])),
            "matched_standards": list(set(matched_entities["standards"])),
            "matched_test_types": list(set(matched_entities["test_types"])),
            "reasoning": "; ".join(reasoning),
            "total_found": len(latest_document_ids)
        }
        
        return QueryResponse(
            document_ids=latest_document_ids,
            metadata=metadata
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error querying documents: {str(e)}")


@router.get("/graph/explore")
async def explore_graph(depth: int = 2):
    """
    Explore the knowledge graph
    
    Returns a subgraph for visualization
    """
    try:
        subgraph = neo4j_client.get_subgraph(depth=depth)
        stats = neo4j_client.get_statistics()
        
        return {
            "subgraph": subgraph,
            "statistics": stats
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error exploring graph: {str(e)}")


@router.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        stats = neo4j_client.get_statistics()
        return {
            "status": "healthy",
            "neo4j_connected": True,
            "graph_stats": stats
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "neo4j_connected": False,
            "error": str(e)
        }
