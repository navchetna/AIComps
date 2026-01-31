"""Main FastAPI application for Knowledge Graph Framework"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from endpoints.ingest import router as ingest_router
from endpoints.query import router as query_router
from endpoints.ingest_json import router as ingest_json_router
from endpoints.ingest_file import router as ingest_file_router
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="Knowledge Graph API",
    description="General-purpose knowledge graph framework for document ingestion and retrieval",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(ingest_router, tags=["Ingest"])
app.include_router(ingest_json_router, tags=["Ingest JSON"])
app.include_router(ingest_file_router, tags=["Ingest File"])
app.include_router(query_router, tags=["Query"])


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Knowledge Graph API",
        "version": "1.0.0",
        "endpoints": {
            "ingest": "/ingest",
            "ingest_json": "/ingest_json",
            "ingest_json_file": "/ingest_json_file",
            "ingest_file": "/ingest_file",
            "query": "/query",
            "explore": "/graph/explore",
            "health": "/health",
            "docs": "/docs"
        }
    }


@app.get("/status")
async def status():
    """Status endpoint"""
    return {
        "status": "running",
        "api_version": "1.0.0"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=6000)
