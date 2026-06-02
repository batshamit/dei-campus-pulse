"""Main FastAPI application entry point.

Bootstraps routers, adds CORS policies, and runs startup database checks.
"""

from __future__ import annotations
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.src.config.config import settings
from backend.src.api.auth import router as auth_router
from backend.src.api.chat import router as chat_router
from backend.src.api.documents import router as documents_router
from backend.src.models.database import Base, engine
from backend.src.ingestion.qdrant_uploader import QdrantUploader

# Setup Logging
logging.basicConfig(
    level=logging.INFO if settings.log_level == "INFO" else logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("backend.main")

# Initialize FastAPI Application
app = FastAPI(
    title="DEI Campus Pulse RAG API Gateway",
    description="Multi-tenant localized Retrieval-Augmented Generation API optimized for Dayalbagh Educational Institute.",
    version="1.0.0"
)

# Configure CORS Middleware
# Essential for connecting React/Next.js frontend applications
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In production, restrict this to the frontend domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

# Register Endpoints and Routers
app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(documents_router)


@app.on_event("startup")
def on_startup():
    """Startup operations to ensure relational database and vector DB are bootstrapped."""
    logger.info("Initializing DEI RAG Gateway Startup Checks...")
    
    # 1. Bootstraps SQLite tables
    try:
        logger.info("Verifying relational database tables...")
        Base.metadata.create_all(bind=engine)
        logger.info("Relational database verified successfully.")
    except Exception as db_err:
        logger.error(f"Relational database bootstrapping failed: {db_err}")

    # 2. Bootstraps Qdrant collections
    try:
        logger.info("Verifying Qdrant vector collections...")
        uploader = QdrantUploader()
        uploader.ensure_collections()
        logger.info("Qdrant vector collections verified successfully.")
    except Exception as qd_err:
        logger.error(f"Qdrant vector collections bootstrapping failed: {qd_err}")


@app.get("/health", tags=["System Status"])
def health_check():
    """Simple status check verifying the backend API is online."""
    return {
        "status": "online",
        "app": "DEI Campus Pulse RAG Gateway",
        "environment": settings.env,
        "ports": {
            "postgres": settings.postgres_port,
            "qdrant": 6333,
            "embeddings": 8081,
            "reranker": 8082,
            "public_llm": 8800,
            "academic_llm": 8801
        }
    }


if __name__ == "__main__":
    import uvicorn
    logger.info("Starting local dev server via uvicorn...")
    uvicorn.run("backend.src.main:app", host="0.0.0.0", port=8000, reload=True)
