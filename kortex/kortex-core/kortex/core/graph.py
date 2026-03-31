"""
KORTEX LangGraph Definition

Creates the main orchestration graph with HARDCODED Python routing.
NO LLM decides control flow - all routing is deterministic Python logic.

Graph Flow:
    intent_classifier -> [fast_path|medium_path|full_path|error]
    
    fast_path -> memory -> response_formatter -> END
    medium_path -> planner -> [needs_rag|ready|clarify] -> ...
    full_path -> planner -> file_knowledge -> execution -> learning -> response_formatter -> END
"""

from langgraph.graph import StateGraph, END
from typing import Literal

from .state import KortexState, RoutingPath


# Import node functions (these are placeholders, will be implemented)
from .nodes.intent_classifier import intent_classifier_node
from .nodes.planner import planner_node
from .nodes.memory import memory_node
from .nodes.file_knowledge import file_knowledge_node
from .nodes.execution import execution_node
from .nodes.learning import learning_node
from .nodes.response_formatter import response_formatter_node


# ============= ROUTING FUNCTIONS (PYTHON, NOT LLM) =============

def route_after_classification(state: KortexState) -> str:
    """
    Python-based routing after intent classification.
    
    This is DETERMINISTIC - no LLM inference here.
    Routes based on the routing_path set by the classifier.
    """
    # Check for errors first
    if state.get("error"):
        return "error"
    
    path = state.get("routing_path")
    
    if path == RoutingPath.FAST:
        # Fast path: direct memory/lookup, no LLM needed
        return "fast_path"
    elif path == RoutingPath.MEDIUM:
        # Medium path: single LLM pass via planner
        return "medium_path"
    elif path == RoutingPath.FULL:
        # Full path: may need 2 LLM passes (plan + execute)
        return "full_path"
    else:
        # Default to medium if unknown
        return "medium_path"


def route_after_planning(state: KortexState) -> str:
    """
    Route based on task plan results.
    
    Decision tree (Python, not LLM):
    - No plan -> clarify
    - Low confidence (<0.40) -> clarify
    - Needs RAG -> file_knowledge first
    - Low confidence (<0.70) + API -> api handoff
    - Otherwise -> ready to execute
    """
    plan = state.get("task_plan")
    confidence = state.get("confidence", 0.0)
    
    # No plan generated - need clarification
    if not plan:
        return "clarify"
    
    # Very low confidence - ask user
    if confidence < 0.40:
        return "clarify"
    
    # Plan requires RAG lookup first
    if plan.get("requires_rag"):
        return "needs_rag"
    
    # Medium confidence with API call - use API handoff for safety
    if confidence < 0.70 and plan.get("requires_api"):
        return "low_confidence_api"
    
    # Good to execute
    return "ready"


def route_after_knowledge(state: KortexState) -> str:
    """
    Route after file/knowledge lookup.
    
    Decision tree (Python, not LLM):
    - Has RAG results + question intent -> answer directly
    - Has task plan -> execute it
    - Otherwise -> need replanning with new context
    """
    has_rag = bool(state.get("rag_results"))
    intent = state.get("intent_type", "")
    has_plan = bool(state.get("task_plan"))
    
    # Question answered by RAG
    if has_rag and intent in ("query", "question", "explain", "recall"):
        return "answer_ready"
    
    # Have a plan to execute
    if has_plan:
        return "execute"
    
    # Need to replan with the new knowledge context
    return "back_to_planner"


def route_after_execution(state: KortexState) -> str:
    """
    Route after task execution.
    
    Decision tree (Python, not LLM):
    - Has pending permissions -> wait for approval
    - More tasks to execute -> continue execution
    - All done -> learning
    """
    pending = state.get("permissions_pending", [])
    plan = state.get("task_plan")
    current_idx = state.get("current_task_index", 0)
    
    # Need user approval for something
    if pending:
        return "needs_permission"
    
    # Check if more tasks to execute
    if plan and plan.get("tasks"):
        if current_idx < len(plan["tasks"]) - 1:
            return "continue"
    
    # All done, go to learning
    return "done"


# ============= GRAPH BUILDER =============

def create_kortex_graph() -> StateGraph:
    """
    Create the main Kortex LangGraph with hardcoded Python routing.
    
    Graph structure enforces:
    - All routing is Python-based (deterministic)
    - Maximum 2 LLM passes per task
    - Clear separation of concerns between nodes
    
    Returns:
        Compiled LangGraph ready for execution
    """
    
    # Create graph with KortexState schema
    graph = StateGraph(KortexState)
    
    # ============= ADD NODES =============
    graph.add_node("intent_classifier", intent_classifier_node)
    graph.add_node("planner", planner_node)
    graph.add_node("memory", memory_node)
    graph.add_node("file_knowledge", file_knowledge_node)
    graph.add_node("execution", execution_node)
    graph.add_node("learning", learning_node)
    graph.add_node("response_formatter", response_formatter_node)
    
    # ============= SET ENTRY POINT =============
    # Always start with intent classification (Python-based, fast)
    graph.set_entry_point("intent_classifier")
    
    # ============= CONDITIONAL EDGES (PYTHON ROUTING) =============
    
    # After classification: route to appropriate path
    graph.add_conditional_edges(
        "intent_classifier",
        route_after_classification,
        {
            "fast_path": "memory",           # Direct lookup, no LLM
            "medium_path": "planner",        # Single LLM pass
            "full_path": "planner",          # May need 2 LLM passes
            "error": "response_formatter"    # Handle errors
        }
    )
    
    # After planning: execute, get knowledge, or clarify
    graph.add_conditional_edges(
        "planner",
        route_after_planning,
        {
            "needs_rag": "file_knowledge",       # Get context first
            "ready": "execution",                # Good to execute
            "clarify": "response_formatter",     # Ask user for more info
            "low_confidence_api": "execution"    # Will use API handoff
        }
    )
    
    # After file/knowledge: answer, execute, or replan
    graph.add_conditional_edges(
        "file_knowledge",
        route_after_knowledge,
        {
            "answer_ready": "response_formatter",  # RAG answered the question
            "execute": "execution",                # Execute with context
            "back_to_planner": "planner"           # Replan with new info
        }
    )
    
    # After execution: learn then respond
    graph.add_conditional_edges(
        "execution",
        route_after_execution,
        {
            "needs_permission": "response_formatter",  # Ask for approval
            "continue": "execution",                   # More tasks
            "done": "learning"                         # All done
        }
    )
    
    # ============= DIRECT EDGES =============
    
    # Learning always goes to response
    graph.add_edge("learning", "response_formatter")
    
    # Memory (fast path) goes directly to response
    graph.add_edge("memory", "response_formatter")
    
    # Response formatter is terminal
    graph.add_edge("response_formatter", END)
    
    # ============= COMPILE AND RETURN =============
    return graph.compile()


def create_debug_graph() -> StateGraph:
    """
    Create a debug version of the graph with tracing enabled.
    Useful for development and troubleshooting.
    """
    # For now, same as main graph
    # TODO: Add step-by-step logging, state snapshots
    return create_kortex_graph()
