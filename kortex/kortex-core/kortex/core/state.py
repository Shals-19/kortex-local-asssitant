"""
KORTEX State Definition

Defines the core state that flows through the LangGraph orchestration.
All routing decisions are based on Python logic, not LLM inference.
"""

from typing import TypedDict, Optional, List, Any
from enum import Enum


class RoutingPath(str, Enum):
    """
    Routing paths based on task complexity.
    Python classifier decides which path, NOT the LLM.
    """
    FAST = "fast"       # ~50ms, known commands (switch project, list, etc.)
    MEDIUM = "medium"   # 1-3s, single-agent tasks (simple queries, quick actions)
    FULL = "full"       # 5-15s, multi-step agentic (bootstrap, complex workflows)


class IntentType(str, Enum):
    """Known intent types for Python-based routing"""
    SWITCH = "switch"           # Switch project context
    QUERY = "query"             # Ask about project/code
    CREATE = "create"           # Create file/component
    BOOTSTRAP = "bootstrap"     # Initialize new project
    EXECUTE = "execute"         # Run command
    REMEMBER = "remember"       # Store memory/note
    RECALL = "recall"           # Retrieve memory
    EXPLAIN = "explain"         # Explain code/concept
    UNKNOWN = "unknown"         # Needs LLM classification


class TaskPlan(TypedDict, total=False):
    """Structure for planned tasks from Outlines"""
    tasks: List[dict]           # List of task steps
    requires_rag: bool          # Needs file/knowledge lookup
    requires_api: bool          # Needs external API
    requires_permission: bool   # Needs user approval
    estimated_time_ms: int      # Estimated execution time
    tool_calls: List[str]       # Tools needed


class KortexState(TypedDict, total=False):
    """
    Main state object flowing through the LangGraph.
    
    Design principles:
    - Routing decisions are Python-based (routing_path, intent_type)
    - LLM passes are tracked to enforce max 2 per task
    - State is immutable-friendly for LangGraph
    """
    
    # ============= Input =============
    user_input: str                     # Raw user message
    project_id: Optional[str]           # Current project context (if any)
    
    # ============= Routing (Python classifier, NOT LLM) =============
    routing_path: Optional[RoutingPath] # fast/medium/full
    intent_type: str                    # 'switch', 'query', 'create', 'bootstrap', etc.
    intent_confidence: float            # Classifier confidence (0-1)
    
    # ============= Planner Output =============
    task_plan: Optional[TaskPlan]       # Structured plan from Outlines
    confidence: float                   # Planner confidence (0-1)
    requires_clarification: bool        # Need more info from user
    clarification_prompt: Optional[str] # What to ask the user
    
    # ============= Execution State =============
    current_task_index: int             # Which task step we're on
    execution_results: List[dict]       # Results from each task
    permissions_pending: List[dict]     # Actions awaiting approval
    tools_used: List[str]               # Track tool usage
    
    # ============= Memory =============
    project_context: Optional[dict]     # Loaded from SQLite
    rag_results: Optional[List[dict]]   # Retrieved documents/chunks
    memory_updates: List[dict]          # Things to persist
    
    # ============= Output =============
    response: Optional[str]             # Final response to user
    personality_preset: str             # jarvis/alfred/friday/etc.
    response_type: str                  # text/code/action/error
    
    # ============= Metadata =============
    llm_passes: int                     # Track to enforce max 2
    error: Optional[str]                # Error message if failed
    trace_id: Optional[str]             # For debugging/logging
    started_at: Optional[float]         # Timestamp
    completed_at: Optional[float]       # Timestamp


def create_initial_state(
    user_input: str,
    project_id: Optional[str] = None,
    personality: str = "jarvis"
) -> KortexState:
    """
    Factory function to create properly initialized state.
    
    Args:
        user_input: The user's message
        project_id: Optional project context
        personality: Response personality preset
        
    Returns:
        Initialized KortexState ready for graph processing
    """
    import time
    import uuid
    
    return KortexState(
        # Input
        user_input=user_input,
        project_id=project_id,
        
        # Routing (will be set by classifier)
        routing_path=None,
        intent_type=IntentType.UNKNOWN.value,
        intent_confidence=0.0,
        
        # Planner
        task_plan=None,
        confidence=0.0,
        requires_clarification=False,
        clarification_prompt=None,
        
        # Execution
        current_task_index=0,
        execution_results=[],
        permissions_pending=[],
        tools_used=[],
        
        # Memory
        project_context=None,
        rag_results=None,
        memory_updates=[],
        
        # Output
        response=None,
        personality_preset=personality,
        response_type="text",
        
        # Metadata
        llm_passes=0,
        error=None,
        trace_id=str(uuid.uuid4())[:8],
        started_at=time.time(),
        completed_at=None
    )
