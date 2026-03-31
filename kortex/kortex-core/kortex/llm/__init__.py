"""
KORTEX LLM Module - Ollama/SLM Integration

Provides:
- OllamaClient: Async client for Ollama API
- ModelLifecycleManager: 60-second inactivity timeout management
- ConstrainedDecoder: Outlines-based structured JSON generation
- Pydantic schemas for constrained decoding
"""

from .ollama_client import OllamaClient
from .lifecycle import ModelLifecycleManager
from .outlines_decoder import ConstrainedDecoder
from .schemas import (
    RoutingPath,
    TaskStep,
    TaskPlan,
    RAGAnswer,
    ReflectionSummary,
)

__all__ = [
    "OllamaClient",
    "ModelLifecycleManager",
    "ConstrainedDecoder",
    "RoutingPath",
    "TaskStep",
    "TaskPlan",
    "RAGAnswer",
    "ReflectionSummary",
]
