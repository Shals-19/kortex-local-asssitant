import httpx
import os
import logging

from dotenv import load_dotenv
from pathlib import Path
load_dotenv(Path(__file__).parent.parent / ".env")

logger = logging.getLogger(__name__)

# Global client
ollama_client = None

async def init_ollama_client():
    """Initialize connection to local Ollama instance."""
    global ollama_client
    try:
        ollama_base_url = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        if not ollama_base_url.startswith("http"):
            ollama_base_url = f"http://{ollama_base_url}"
            
        ollama_client = httpx.AsyncClient(base_url=ollama_base_url, timeout=60.0)
        # Test connection
        response = await ollama_client.get("/api/tags")
        if response.status_code == 200:
            logger.info(f"Ollama client initialized successfully at {ollama_base_url}")
        else:
            logger.warning(f"Ollama not responding at {ollama_base_url}, AI features may be limited")
    except Exception as e:
        logger.warning(f"Could not connect to Ollama: {e}")
        ollama_client = None

async def close_ollama_client():
    """Close the global client."""
    global ollama_client
    if ollama_client:
        await ollama_client.aclose()
        ollama_client = None

def get_ollama_client():
    """Get the global client instance."""
    return ollama_client

async def get_best_model():
    """Returns the best available model, validated against what Ollama actually has."""
    configured = os.getenv("KORTEX_CHAT_MODEL")

    if not ollama_client:
        # No connection — return configured or a common default
        return configured or "qwen2.5:7b-instruct-q4_K_M"

    try:
        response = await ollama_client.get("/api/tags")
        available = [m["name"] for m in response.json().get("models", [])]

        if not available:
            logger.warning("Ollama reports no models installed")
            return configured or "qwen2.5:7b-instruct-q4_K_M"

        # If configured model is available (exact or tag match), use it
        if configured:
            # Exact match
            if configured in available:
                return configured
            # Partial match: "mistral" matches "mistral:latest"
            for model in available:
                if model.startswith(configured) or configured.startswith(model.split(":")[0]):
                    logger.info(f"Configured model '{configured}' not found, using close match '{model}'")
                    return model
            logger.warning(
                f"Configured model '{configured}' not found in Ollama. "
                f"Available: {available}. Falling back to '{available[0]}'."
            )

        return available[0]
    except Exception as e:
        logger.warning(f"Could not query Ollama models: {e}")
        return configured or "qwen2.5:7b-instruct-q4_K_M"