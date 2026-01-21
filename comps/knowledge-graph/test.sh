#!/bin/bash

# Test script for Knowledge Graph Framework

echo "==================================="
echo "Testing Knowledge Graph Framework"
echo "==================================="
echo ""

BASE_URL="http://localhost:6000"

# Test 1: Health Check
echo "Test 1: Health Check"
echo "-------------------"
curl -s "$BASE_URL/health" | python -m json.tool
echo ""
echo ""

# Test 2: Ingest Document
echo "Test 2: Ingest Document"
echo "-------------------"
curl -s -X POST "$BASE_URL/ingest" \
  -H "Content-Type: application/json" \
  -d '{
    "document_id": "test-doc-001",
    "text": "This is a test document about Python programming and web development with FastAPI. It covers API design, Docker deployment, and database integration with PostgreSQL.",
    "document_type": "test"
  }' | python -m json.tool
echo ""
echo ""

# Test 3: Query Documents
echo "Test 3: Query Documents"
echo "-------------------"
curl -s -X POST "$BASE_URL/query" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "documents about Python",
    "max_documents": 5
  }' | python -m json.tool
echo ""
echo ""

# Test 4: Explore Graph
echo "Test 4: Explore Graph"
echo "-------------------"
curl -s "$BASE_URL/graph/explore?depth=1" | python -m json.tool | head -30
echo "..."
echo ""
echo ""

echo "✅ All tests completed!"
echo ""
echo "Visit http://localhost:6000/docs for interactive API documentation"
