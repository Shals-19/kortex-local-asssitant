"""
KORTEX Router

Main entry point for processing user interactions through the LangGraph.
Handles initialization, invocation, and result processing.
"""

import time
from typing import Optional, Any
import logging

from .graph import create_kortex_graph, create_debug_graph
from .state import KortexState, create_initial_state, RoutingPath

logger = logging.getLogger(__name__)


class KortexRouter:
    """
    Main router that handles all user interactions.
    
    This is the primary interface for KORTEX - it:
    1. Creates initial state from user input
    2. Runs the LangGraph orchestration
    3. Returns structured results
    
    Usage:
        router = KortexRouter()
        result = await router.process("bootstrap a FastAPI project")
    """
    
    def __init__(self, debug: bool = False):
        """
        Initialize the router with compiled graph.
        
        Args:
            debug: If True, use debug graph with extra logging
        """
        self.debug = debug
        self._graph = None  # Lazy initialization
        self._initialized = False
        
    @property
    def graph(self):
        """Lazy-load the graph on first use"""
        if self._graph is None:
            if self.debug:
                self._graph = create_debug_graph()
            else:
                self._graph = create_kortex_graph()
            self._initialized = True
        return self._graph
    
    async def process(
        self,
        user_input: str,
        project_id: Optional[str] = None,
        personality: str = "jarvis",
        timeout: Optional[float] = None
    ) -> dict:
        """
        Process user input through the graph.
        
        Args:
            user_input: The user's message/command
            project_id: Optional project context ID
            personality: Response personality preset (jarvis/alfred/friday)
            timeout: Optional timeout in seconds
            
        Returns:
            dict with:
                - response: Final response text
                - results: Execution results (if any)
                - llm_passes: Number of LLM calls made
                - routing_path: Which path was taken
                - duration_ms: Processing time
                - error: Error message (if failed)
        """
        start_time = time.time()
        
        # Create initial state
        initial_state = create_initial_state(
            user_input=user_input,
            project_id=project_id,
            personality=personality
        )
        
        try:
            # Run the graph
            if timeout:
                # TODO: Implement timeout handling
                final_state = await self.graph.ainvoke(initial_state)
            else:
                final_state = await self.graph.ainvoke(initial_state)
            
            duration_ms = (time.time() - start_time) * 1000
            
            return {
                "response": final_state.get("response", ""),
                "results": final_state.get("execution_results", []),
                "llm_passes": final_state.get("llm_passes", 0),
                "routing_path": final_state.get("routing_path", "").value if final_state.get("routing_path") else None,
                "intent_type": final_state.get("intent_type"),
                "confidence": final_state.get("confidence", 0.0),
                "duration_ms": round(duration_ms, 2),
                "trace_id": final_state.get("trace_id"),
                "error": final_state.get("error")
            }
            
        except Exception as e:
            logger.exception(f"Error processing input: {user_input[:50]}...")
            duration_ms = (time.time() - start_time) * 1000
            
            return {
                "response": f"I encountered an error: {str(e)}",
                "results": [],
                "llm_passes": 0,
                "routing_path": None,
                "intent_type": None,
                "confidence": 0.0,
                "duration_ms": round(duration_ms, 2),
                "trace_id": initial_state.get("trace_id"),
                "error": str(e)
            }
    
    def process_sync(
        self,
        user_input: str,
        project_id: Optional[str] = None,
        personality: str = "jarvis"
    ) -> dict:
        """
        Synchronous version of process for non-async contexts.
        
        Args:
            user_input: The user's message/command
            project_id: Optional project context ID
            personality: Response personality preset
            
        Returns:
            Same as process()
        """
        import asyncio
        
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        return loop.run_until_complete(
            self.process(user_input, project_id, personality)
        )
    
    async def stream(
        self,
        user_input: str,
        project_id: Optional[str] = None,
        personality: str = "jarvis"
    ):
        """
        Stream results as they're generated (for real-time UI).
        
        Yields state updates as each node completes.
        
        Args:
            user_input: The user's message/command
            project_id: Optional project context ID
            personality: Response personality preset
            
        Yields:
            dict with node name and current state
        """
        initial_state = create_initial_state(
            user_input=user_input,
            project_id=project_id,
            personality=personality
        )
        
        async for event in self.graph.astream(initial_state):
            # event is {node_name: state_update}
            for node_name, state in event.items():
                yield {
                    "node": node_name,
                    "state": state,
                    "timestamp": time.time()
                }
    
    def get_graph_visualization(self) -> str:
        """
        Get a Mermaid diagram of the graph structure.
        Useful for documentation and debugging.
        
        Returns:
            Mermaid diagram string
        """
        try:
            return self.graph.get_graph().draw_mermaid()
        except Exception:
            # Fallback to manual diagram
            return """
graph TD
    A[intent_classifier] -->|fast_path| B[memory]
    A -->|medium_path| C[planner]
    A -->|full_path| C
    A -->|error| G[response_formatter]
    
    B --> G
    
    C -->|needs_rag| D[file_knowledge]
    C -->|ready| E[execution]
    C -->|clarify| G
    C -->|low_confidence_api| E
    
    D -->|answer_ready| G
    D -->|execute| E
    D -->|back_to_planner| C
    
    E -->|needs_permission| G
    E -->|continue| E
    E -->|done| F[learning]
    
    F --> G
    G --> H[END]
"""


# Convenience function for quick usage
async def quick_process(user_input: str, project_id: str = None) -> str:
    """
    Quick helper to process input and return just the response.
    
    Args:
        user_input: The user's message
        project_id: Optional project context
        
    Returns:
        Response string
    """
    router = KortexRouter()
    result = await router.process(user_input, project_id)
    return result["response"]
