"""
KORTEX Core - LangGraph Orchestration Layer

This module provides the main orchestration for KORTEX using LangGraph.
All routing decisions are hardcoded in Python - NO LLM decides control flow.
Maximum 2 LLM inference passes per task.

Architecture:
- 5 core nodes: Planner, Memory, File&Knowledge, Execution, Learning
- Python-based intent classification and routing
- Fast path (~50ms), Medium path (1-3s), Full path (5-15s)
"""

from .state import KortexState, RoutingPath
from .graph import create_kortex_graph
from .router import KortexRouter

__all__ = [
    "KortexState",
    "RoutingPath",
    "create_kortex_graph",
    "KortexRouter",
]
