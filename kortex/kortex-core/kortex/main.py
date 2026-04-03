"""
Kortex - Local Intelligence. Zero Overhead.
FastAPI daemon entry point.
"""

from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging

from kortex.storage.database import init_database, close_database
from kortex.api.routes import router
from kortex.api.file_routes import router as file_router
from kortex.api.personality_routes import router as personality_router
from kortex.api.websocket import websocket_endpoint

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Ollama client instance
ollama_client = None


async def init_ollama_client():
    """Initialize connection to local Ollama instance."""
    global ollama_client
    try:
        import httpx
        import os
        
        ollama_base_url = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        if not ollama_base_url.startswith("http"):
            # Handle cases where OLLAMA_HOST might be just "0.0.0.0" or "localhost"
            ollama_base_url = f"http://{ollama_base_url}"
            
        ollama_client = httpx.AsyncClient(base_url=ollama_base_url)
        # Test connection
        response = await ollama_client.get("/api/tags")
        if response.status_code == 200:
            logger.info(f"Ollama client initialized successfully at {ollama_base_url}")
        else:
            logger.warning(f"Ollama not responding at {ollama_base_url}, AI features may be limited")
    except Exception as e:
        logger.warning(f"Could not connect to Ollama: {e}")
        ollama_client = None


async def cleanup():
    """Cleanup resources on shutdown."""
    global ollama_client
    if ollama_client:
        await ollama_client.aclose()
    await close_database()
    logger.info("Kortex shutdown complete")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifespan - startup and shutdown."""
    # Startup
    logger.info("Starting Kortex daemon...")
    await init_database()
    await init_ollama_client()
    logger.info("Kortex daemon ready")
    yield
    # Shutdown
    logger.info("Shutting down Kortex daemon...")
    await cleanup()


app = FastAPI(
    title="Kortex",
    description="Local Intelligence. Zero Overhead.",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS middleware for frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3420"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(router)
app.include_router(file_router)
app.include_router(personality_router)

# WebSocket endpoint
app.add_api_websocket_route("/ws/events", websocket_endpoint)


@app.get("/")
async def root():
    """Root endpoint - basic info."""
    return {
        "name": "Kortex",
        "tagline": "Local Intelligence. Zero Overhead.",
        "version": "0.1.0",
        "docs": "/docs",
    }


@app.get("/health")
async def health():
    """Health check endpoint for Docker healthcheck."""
    global ollama_client
    return {
        "status": "healthy",
        "ollama_connected": ollama_client is not None,
        "version": "0.1.0"
    }


def get_ollama_client():
    """Get the global Ollama client instance."""
    return ollama_client


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "kortex.main:app",
        host="127.0.0.1",
        port=3421,
        reload=True,
    )
