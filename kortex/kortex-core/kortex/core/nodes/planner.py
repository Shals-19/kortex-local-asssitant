"""
Planner Node

Central coordinator that:
1. Absorbs context from SQLite (projects, problems, etc.)
2. Understands user intent
3. Decomposes into structured TaskPlan
4. The ONLY node that generates a multi-step plan
5. Uses 1 LLM inference pass with Outlines constrained decoding

This is typically the FIRST LLM pass (of max 2 per task).
"""

from typing import Dict, Any, Optional
import logging

from ..state import KortexState
from ...llm.schemas import TaskPlan, TaskStep, RoutingPath
from ...llm.outlines_decoder import OllamaConstrainedDecoder
from ...llm.ollama_client import OllamaClient
from ...storage.database import get_session
from ...storage.crud import ProjectCRUD, ProblemCRUD
from ...tools.registry import registry

logger = logging.getLogger(__name__)


# ============= PERSONALITY SYSTEM PROMPTS =============

PLANNER_SYSTEM_PROMPTS = {
    'jarvis': """You are JARVIS, planning tasks for the user with British precision.
Generate a structured TaskPlan JSON that decomposes the user's request into executable steps.
Be thorough but efficient. Consider the project context provided.""",
    
    'friday': """You are FRIDAY, planning tasks efficiently for the boss.
Generate a structured TaskPlan JSON. Be direct, get to the point.
Consider the project context and suggest the fastest path to completion.""",
    
    'edith': """You are EDITH, planning tactical operations.
Generate a structured TaskPlan JSON with mission-critical precision.
Prioritize by threat level and operational importance. Consider context.""",
    
    'cortana': """You are Cortana, an intelligent and adaptive AI companion.
Generate a structured TaskPlan JSON with strategic insight.
Balance efficiency with thoroughness. Consider the full context.""",
    
    'minimal': """Generate a structured TaskPlan JSON.
Be extremely concise. Minimal steps, maximum efficiency.""",
    
    'neutral': """Generate a structured TaskPlan JSON that decomposes the user's request.
Consider the project context provided."""
}


# ============= TASK TEMPLATES (Fast Path) =============

TASK_TEMPLATES = {
    "bootstrap": {
        "intent": "Initialize new project",
        "routing_path": RoutingPath.FULL,
        "tasks": [
            TaskStep(
                tool_id="fs.create_directory",
                description="Create project directory",
                params={"path": "{project_name}"},
                tier=1
            ),
            TaskStep(
                tool_id="git.init",
                description="Initialize git repository",
                params={"path": "{project_name}"},
                tier=1
            ),
            TaskStep(
                tool_id="scaffold.create_structure",
                description="Create project structure from template",
                params={"template": "{framework}"},
                tier=2
            ),
            TaskStep(
                tool_id="pkg.install",
                description="Install dependencies",
                params={},
                tier=2
            ),
        ],
        "requires_api": False,
        "requires_confirmation": True,
        "estimated_total_time_ms": 15000,
    },
    "create": {
        "intent": "Create new file or component",
        "routing_path": RoutingPath.MEDIUM,
        "tasks": [
            TaskStep(
                tool_id="fs.write",
                description="Create file with generated content",
                params={},
                tier=2
            ),
        ],
        "requires_api": False,
        "requires_confirmation": False,
        "estimated_total_time_ms": 3000,
    },
    "query": {
        "intent": "Answer question about project/code",
        "routing_path": RoutingPath.MEDIUM,
        "tasks": [
            TaskStep(
                tool_id="rag.search",
                description="Search knowledge base",
                params={},
                tier=1
            ),
            TaskStep(
                tool_id="response.format",
                description="Format answer",
                params={},
                tier=1
            ),
        ],
        "requires_api": False,
        "requires_confirmation": False,
        "estimated_total_time_ms": 2000,
    },
    "execute": {
        "intent": "Execute command or action",
        "routing_path": RoutingPath.MEDIUM,
        "tasks": [
            TaskStep(
                tool_id="shell.run",
                description="Execute command",
                params={},
                tier=3
            ),
        ],
        "requires_api": False,
        "requires_confirmation": True,
        "estimated_total_time_ms": 5000,
    },
    "switch": {
        "intent": "Switch project context",
        "routing_path": RoutingPath.FAST,
        "tasks": [
            TaskStep(
                tool_id="project.switch",
                description="Switch to target project",
                params={},
                tier=1
            ),
        ],
        "requires_api": False,
        "requires_confirmation": False,
        "estimated_total_time_ms": 100,
    },
}


# ============= GLOBAL DECODER INSTANCE =============

_decoder: Optional[OllamaConstrainedDecoder] = None


def get_decoder() -> OllamaConstrainedDecoder:
    """Get or create the constrained decoder instance."""
    global _decoder
    if _decoder is None:
        client = OllamaClient()
        _decoder = OllamaConstrainedDecoder(client)
    return _decoder


# ============= MAIN PLANNER NODE =============

async def planner_node(state: KortexState) -> Dict[str, Any]:
    """
    Planner Node - generates TaskPlan via constrained LLM.
    
    Uses 1 LLM inference pass to:
    1. Load project context from SQLite
    2. **Load brain.md and inject as super-prompt**
    3. Build prompt with available tools
    4. Generate structured TaskPlan via constrained decoding
    5. Validate confidence and route appropriately
    
    Args:
        state: Current KortexState
        
    Returns:
        State updates with task plan, confidence, and routing info
    """
    current_llm_passes = state.get("llm_passes", 0)
    
    # Check LLM pass limit
    if current_llm_passes >= 2:
        logger.warning("LLM pass limit reached, using fallback")
        return {
            "task_plan": None,
            "confidence": 0.0,
            "requires_clarification": True,
            "clarification_prompt": "I need more specific instructions to help with that.",
            "llm_passes": current_llm_passes,
            "error": "LLM pass limit reached"
        }
    
    user_input = state.get("user_input", "")
    project_id = state.get("project_id")
    personality = state.get("personality_preset", "jarvis")
    intent_type = state.get("intent_type", "unknown")
    intent_confidence = state.get("intent_confidence", 0.0)
    
    # Fast path: Use template for high-confidence known intents
    if intent_confidence >= 0.85 and intent_type in TASK_TEMPLATES:
        return _use_template(state, intent_type)
    
    # Full path: Use LLM for complex/uncertain intents
    try:
        # Load project context from SQLite
        project_context = await _load_project_context(project_id)
        
        # *** CRITICAL: Load brain.md context (super-prompt) ***
        brain_context = await _load_brain_context(project_id)
        
        # Load file index context (system-wide file awareness)
        file_index_context = await _load_file_index_context(query_hint=user_input)
        
        # Combine brain context with file index if both exist
        if brain_context and file_index_context:
            brain_context = f"{brain_context}\n\n{file_index_context}"
        elif file_index_context:
            brain_context = file_index_context
        
        # Get available tools
        tools_description = _get_tools_description()
        
        # Build prompt
        prompt = _build_planner_prompt(user_input, project_context, tools_description)
        system_prompt = PLANNER_SYSTEM_PROMPTS.get(
            personality, 
            PLANNER_SYSTEM_PROMPTS['neutral']
        )
        
        # Generate TaskPlan via constrained decoding
        # NOTE: brain_context is now injected into the system prompt
        decoder = get_decoder()
        task_plan = await decoder.generate_structured(
            prompt=prompt,
            schema=TaskPlan,
            system=system_prompt,
            brain_context=brain_context,  # <- Super-prompt + file index injection!
            personality_preset=personality
        )
        
        logger.info(
            f"Generated plan: {task_plan.intent} "
            f"(confidence={task_plan.confidence:.2f}, "
            f"tasks={len(task_plan.tasks)})"
        )
        
        # Handle low confidence - need clarification
        if task_plan.confidence < 0.40:
            return {
                "task_plan": task_plan.model_dump(),
                "confidence": task_plan.confidence,
                "requires_clarification": True,
                "clarification_prompt": (
                    task_plan.clarification_needed 
                    or "Could you provide more details about what you need?"
                ),
                "llm_passes": current_llm_passes + 1,
                "project_context": project_context
            }
        
        # Successful plan generation
        return {
            "task_plan": task_plan.model_dump(),
            "confidence": task_plan.confidence,
            "routing_path": task_plan.routing_path.value,
            "requires_clarification": False,
            "clarification_prompt": None,
            "llm_passes": current_llm_passes + 1,
            "project_context": project_context
        }
        
    except Exception as e:
        logger.exception(f"Planner failed: {e}")
        
        # Fallback to template if available
        if intent_type in TASK_TEMPLATES:
            logger.info(f"Falling back to template for {intent_type}")
            return _use_template(state, intent_type)
        
        return {
            "task_plan": None,
            "confidence": 0.0,
            "requires_clarification": True,
            "clarification_prompt": "I had trouble understanding that. Could you rephrase?",
            "error": f"Planning failed: {str(e)}",
            "llm_passes": current_llm_passes + 1
        }


def _use_template(state: KortexState, intent_type: str) -> Dict[str, Any]:
    """Use a pre-defined template for known intents (fast path)."""
    template = TASK_TEMPLATES[intent_type]
    
    task_plan = TaskPlan(
        intent=template["intent"],
        confidence=0.90,  # High confidence for template match
        routing_path=template["routing_path"],
        tasks=template["tasks"],
        requires_api=template["requires_api"],
        requires_confirmation=template["requires_confirmation"],
        estimated_total_time_ms=template["estimated_total_time_ms"]
    )
    
    return {
        "task_plan": task_plan.model_dump(),
        "confidence": 0.90,
        "routing_path": template["routing_path"].value,
        "requires_clarification": False,
        "clarification_prompt": None,
        "llm_passes": state.get("llm_passes", 0)  # Templates don't use LLM pass
    }


async def _load_project_context(project_id: Optional[str]) -> Optional[dict]:
    """Load project context from SQLite."""
    if not project_id:
        return None
    
    try:
        async with get_session() as session:
            project = await ProjectCRUD.get(session, project_id)
            if not project:
                return None
            
            context = {
                "name": project.name,
                "stack": project.stack,
                "status": project.status,
                "last_session_note": project.last_session_note,
                "root_path": project.root_path
            }
            
            # Get open problems for context
            problems = await ProblemCRUD.get_by_project(
                session, project_id, status="open"
            )
            context["open_problems"] = [
                {"id": p.id, "title": p.title, "priority": p.priority}
                for p in problems[:5]  # Limit to 5 for context size
            ]
            
            return context
            
    except Exception as e:
        logger.warning(f"Failed to load project context: {e}")
        return None


async def _load_brain_context(project_id: Optional[str]) -> Optional[str]:
    """
    Load brain.md content and return as context string.
    
    This is THE KEY FUNCTION that makes brain.md work as a super-prompt.
    
    Args:
        project_id: The project ID, or None for global brain
        
    Returns:
        Brain content as string, or None if not found
    """
    try:
        from pathlib import Path
        import os
        
        # Get data directory from environment or use default
        data_dir = Path(os.environ.get('KORTEX_ROOT', './data'))
        
        # Import BrainReader
        from ...storage.brain_reader import BrainReader
        
        brain_reader = BrainReader(data_dir)
        
        if project_id:
            # Read project-specific brain
            brain_content = brain_reader.read_project_brain(project_id)
        else:
            # Read global brain
            brain_content = brain_reader.read_global_brain()
        
        if brain_content:
            # Build context snippet (limit to 2000 chars to not overwhelm context)
            return brain_reader.build_context_snippet(project_id, max_length=2000)
        else:
            logger.debug("No brain.md found, skipping context injection")
            return None
            
    except Exception as e:
        logger.warning(f"Failed to load brain context: {e}")
        return None


async def _load_file_index_context(query_hint: Optional[str] = None) -> Optional[str]:
    """
    Load file index summary for LLM context.
    
    Provides the LLM with awareness of the user's file system.
    
    Args:
        query_hint: Optional hint about what files to highlight (e.g., from user query)
        
    Returns:
        File index summary as string, or None if index is empty
    """
    try:
        from ...storage.database import get_session
        from ...storage.file_index import FileSearcher
        
        async with get_session() as session:
            searcher = FileSearcher(session)
            stats = await searcher.get_stats()
            
            if not stats.get('total_files'):
                return None
            
            # Build summary
            lines = ["[File System Memory]"]
            lines.append(f"Total indexed files: {stats['total_files']:,}")
            
            # By drive
            if stats.get('by_drive'):
                drives = ", ".join(f"{d}: {info['count']:,} files" 
                                   for d, info in list(stats['by_drive'].items())[:3])
                lines.append(f"Drives: {drives}")
            
            # By category (top 4)
            if stats.get('by_category'):
                cats = sorted(stats['by_category'].items(), key=lambda x: x[1], reverse=True)[:4]
                cats_str = ", ".join(f"{c}: {n:,}" for c, n in cats)
                lines.append(f"Categories: {cats_str}")
            
            # If user query hints at file types, get relevant recent files
            if query_hint:
                # Search for potentially relevant files
                recent = await searcher.find_recent(days=7, limit=5)
                if recent:
                    lines.append("\nRecent files:")
                    for f in recent[:5]:
                        lines.append(f"  - {f.filename} ({f.parent_dir})")
            
            return "\n".join(lines)
            
    except Exception as e:
        logger.debug(f"Failed to load file index context: {e}")
        return None


def _get_tools_description() -> str:
    """Get formatted description of available tools."""
    tools = registry.list_tools()
    
    if not tools:
        return "No tools currently registered."
    
    lines = []
    for tool in tools[:20]:  # Limit for context size
        lines.append(f"- {tool.id}: {tool.description} (Tier {tool.tier})")
    
    return "\n".join(lines)


def _build_planner_prompt(
    user_input: str, 
    context: Optional[dict], 
    tools: str
) -> str:
    """Build the planner prompt with context."""
    
    prompt_parts = [f"User Request: {user_input}\n"]
    
    if context:
        prompt_parts.append(f"""
Project Context:
- Name: {context['name']}
- Stack: {context['stack']}
- Status: {context['status']}
- Root: {context['root_path']}
- Last Session: {context.get('last_session_note', 'None')}
""")
        if context.get('open_problems'):
            prompt_parts.append("Open Problems:")
            for p in context['open_problems']:
                prompt_parts.append(f"  - [{p['priority']}] {p['title']}")
    
    prompt_parts.append(f"""
Available Tools:
{tools}

Generate a TaskPlan JSON with:
- intent: What the user wants to achieve
- confidence: Your confidence (0.0-1.0) in understanding the request
- routing_path: "fast", "medium", or "full" based on complexity
- tasks: Array of TaskStep objects with tool_id, description, params, tier
- requires_api: true if external API access needed
- requires_confirmation: true if user approval needed before execution
- clarification_needed: Question to ask if confidence < 0.40
- estimated_total_time_ms: Estimated execution time in milliseconds
""")
    
    return "\n".join(prompt_parts)


# ============= CLARIFICATION HELPERS =============

def _generate_clarification(user_input: str, intent_type: str) -> str:
    """Generate a clarification prompt based on what's missing."""
    
    clarifications = {
        "bootstrap": "What kind of project would you like to create? (e.g., FastAPI, React, CLI tool)",
        "create": "What would you like me to create? Please specify the type and name.",
        "query": "Could you be more specific about what you'd like to know?",
        "execute": "What command or action would you like me to perform?",
        "switch": "Which project would you like to switch to?",
        "remember": "What would you like me to remember?",
        "recall": "What would you like me to recall?",
        "explain": "What would you like me to explain?",
    }
    
    return clarifications.get(
        intent_type, 
        "Could you provide more details about what you need?"
    )


# ============= SYNC WRAPPER FOR LANGGRAPH =============

def planner_node_sync(state: KortexState) -> Dict[str, Any]:
    """
    Synchronous wrapper for planner_node for LangGraph compatibility.
    
    LangGraph nodes can be sync or async, but if the graph is run
    synchronously, this wrapper handles the async execution.
    """
    import asyncio
    
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # Already in async context, schedule as task
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(
                    asyncio.run, 
                    planner_node(state)
                )
                return future.result()
        else:
            return loop.run_until_complete(planner_node(state))
    except RuntimeError:
        # No event loop, create one
        return asyncio.run(planner_node(state))
