"""
Kortex - Local Intelligence. Zero Overhead.
FastAPI daemon entry point.
"""

from fastapi import FastAPI, WebSocket, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import logging
import traceback

from kortex.storage.database import init_database, close_database
from kortex.api.routes import router
from kortex.api.file_routes import router as file_router
from kortex.api.personality_routes import router as personality_router
from kortex.api.convert_routes import router as convert_router
from kortex.api.voice_routes import router as voice_router
from kortex.api.ollama import init_ollama_client, close_ollama_client, get_ollama_client
from kortex.api.websocket import websocket_endpoint

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def cleanup():
    """Cleanup resources on shutdown."""
    await close_ollama_client()
    await close_database()
    logger.info("Kortex shutdown complete")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifespan - startup and shutdown."""
    logger.info("Starting Kortex daemon...")
    await init_database()
    await init_ollama_client()
    logger.info("Kortex daemon ready")
    yield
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


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    tb = traceback.format_exc()
    logger.error(f"Unhandled exception on {request.method} {request.url}:\n{tb}")
    return JSONResponse(
        status_code=500,
        content={"detail": str(exc), "traceback": tb}
    )


# CORS middleware for frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3420", "http://127.0.0.1:3420"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(router)
app.include_router(file_router)
app.include_router(personality_router)
app.include_router(convert_router)
app.include_router(voice_router)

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
    client = get_ollama_client()
    return {
        "status": "healthy",
        "ollama_connected": client is not None,
        "version": "0.1.0"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "kortex.main:app",
        host="127.0.0.1",
        port=8420,
        reload=True,
    )