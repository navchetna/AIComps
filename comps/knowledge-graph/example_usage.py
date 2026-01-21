"""Example usage of the Knowledge Graph API"""
import requests
import json

# API base URL
BASE_URL = "http://localhost:6000"


def example_ingest():
    """Example: Ingest a document"""
    print("=== Example: Ingest Document ===")
    
    document = {
        "document_id": "python-fastapi-guide-v1.0",
        "text": """
        This guide covers building REST APIs with Python and FastAPI.
        
        FastAPI is a modern web framework for building APIs with Python 3.7+ based on standard Python type hints.
        It provides automatic API documentation, data validation using Pydantic, and async support.
        
        This document covers Docker deployment, API authentication, and database integration.
        Topics include RESTful design, testing strategies, and production deployment.
        Related technologies: SQLAlchemy, PostgreSQL, and Docker Compose.
        """,
        "document_type": "technical_guide"
    }
    
    response = requests.post(f"{BASE_URL}/ingest", json=document)
    print(f"Status: {response.status_code}")
    print(json.dumps(response.json(), indent=2))
    print()


def example_query():
    """Example: Query for documents"""
    print("=== Example: Query Documents ===")
    
    query = {
        "query": "documents about Python and FastAPI",
        "max_documents": 5
    }
    
    response = requests.post(f"{BASE_URL}/query", json=query)
    print(f"Status: {response.status_code}")
    print(json.dumps(response.json(), indent=2))
    print()


def example_explore():
    """Example: Explore the graph"""
    print("=== Example: Explore Graph ===")
    
    response = requests.get(f"{BASE_URL}/graph/explore?depth=2")
    print(f"Status: {response.status_code}")
    result = response.json()
    
    print(f"Graph Statistics: {result.get('statistics')}")
    print(f"Nodes: {len(result.get('subgraph', {}).get('nodes', []))}")
    print(f"Relationships: {len(result.get('subgraph', {}).get('relationships', []))}")
    print()


def example_health():
    """Example: Health check"""
    print("=== Example: Health Check ===")
    
    response = requests.get(f"{BASE_URL}/health")
    print(f"Status: {response.status_code}")
    print(json.dumps(response.json(), indent=2))
    print()


if __name__ == "__main__":
    try:
        # Check if API is running
        response = requests.get(f"{BASE_URL}/")
        print(f"API Status: {response.status_code}")
        print()
        
        # Run examples
        example_health()
        example_ingest()
        example_query()
        example_explore()
        
    except requests.exceptions.ConnectionError:
        print("Error: Cannot connect to API. Make sure the server is running.")
        print("Run: uvicorn app.main:app --reload")
