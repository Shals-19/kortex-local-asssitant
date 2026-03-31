"""
Learning Node - Post-execution Observer

Extracts patterns from successful executions for future optimization.
This runs ASYNCHRONOUSLY after execution - does not block response.

Learning captures:
- Command patterns the user frequently uses
- Project-specific conventions
- Successful task sequences
- Error patterns to avoid
- Workflow patterns (suggests named workflows after 3 repetitions)

Uses pure Python heuristics - Optional 1 LLM pass for complex reflections only.
"""

from typing import Dict, Any, Optional, List
from collections import Counter
from datetime import datetime, timedelta
import logging
import hashlib
import re
from pathlib import Path

from ..state import KortexState
from ...storage.database import get_session
from ...storage import crud

logger = logging.getLogger(__name__)


# ============= PATTERN DETECTION SETTINGS =============
MIN_COMMANDS = 2        # Minimum commands to form a sequence
MAX_GAP_MINUTES = 15    # Maximum time gap between commands in a sequence
MIN_REPETITIONS = 3     # Minimum repetitions before suggesting workflow


# ============= LEARNING NODE (ASYNC) =============

async def learning_node(state: KortexState) -> Dict[str, Any]:
    """
    Learning Node - post-execution observer.
    Runs asynchronously, never blocks user.
    
    This node:
    1. Evaluates execution result quality
    2. Detects workflow patterns in terminal history (pure Python)
    3. Suggests named workflows after 3 repetitions
    4. Logs learnings to memory (async, non-blocking)
    5. Optional 1 LLM pass for complex reflections
    
    Args:
        state: Current KortexState
        
    Returns:
        State updates with evaluation and workflow suggestions
    """
    project_id = state.get("project_id")
    execution_results = state.get("execution_results", [])
    tools_used = state.get("tools_used", [])
    
    # Evaluate execution results (pure Python)
    evaluation = _evaluate_results(execution_results)
    
    # Detect workflow patterns (pure Python, no LLM)
    workflow_suggestion = None
    if project_id:
        try:
            workflow_suggestion = await _detect_workflow_pattern(project_id)
        except Exception as e:
            logger.warning(f"Workflow detection error (non-fatal): {e}")
    
    # Log learnings to memory (async, non-blocking)
    if project_id and evaluation.get("learnings"):
        try:
            await _log_learnings(project_id, evaluation["learnings"])
        except Exception as e:
            logger.warning(f"Learning log error (non-fatal): {e}")
    
    # Track tool usage for patterns
    if project_id and tools_used:
        try:
            await _track_tool_usage(project_id, tools_used)
        except Exception as e:
            logger.warning(f"Tool tracking error (non-fatal): {e}")
    
    return {
        **state,
        "evaluation": evaluation,
        "workflow_suggestion": workflow_suggestion,
        "llm_passes": state.get("llm_passes", 0)  # No LLM in this basic flow
    }


# Sync wrapper for LangGraph compatibility
def learning_node_sync(state: KortexState) -> Dict[str, Any]:
    """Synchronous wrapper for learning_node."""
    import asyncio
    
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # Create task and return placeholder - async fire-and-forget
            asyncio.create_task(_learning_node_async_wrapper(state))
            return {
                "llm_passes": state.get("llm_passes", 0),
                "evaluation": {"success": True, "quality_score": 1.0, "learnings": []},
                "workflow_suggestion": None
            }
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    return loop.run_until_complete(learning_node(state))


async def _learning_node_async_wrapper(state: KortexState):
    """Async wrapper for fire-and-forget learning."""
    try:
        await learning_node(state)
    except Exception as e:
        logger.warning(f"Background learning error (non-fatal): {e}")


# ============= RESULT EVALUATION =============

def _evaluate_results(results: List[dict]) -> dict:
    """
    Evaluate execution results quality.
    Pure Python - no LLM.
    """
    if not results:
        return {"success": True, "quality_score": 1.0, "learnings": []}
    
    successful = [r for r in results if r.get("success", r.get("result", {}).get("success"))]
    failed = [r for r in results if not r.get("success", r.get("result", {}).get("success", True))]
    
    quality_score = len(successful) / len(results) if results else 1.0
    
    learnings = []
    for fail in failed:
        tool_id = fail.get("tool_id", fail.get("action", "unknown"))
        error = fail.get("error", fail.get("result", {}).get("error", "Unknown error"))
        learnings.append(f"Task {tool_id} failed: {error}")
    
    return {
        "success": len(failed) == 0,
        "quality_score": quality_score,
        "total_tasks": len(results),
        "successful": len(successful),
        "failed": len(failed),
        "learnings": learnings
    }


# ============= WORKFLOW PATTERN DETECTION =============

async def _detect_workflow_pattern(project_id: str) -> Optional[dict]:
    """
    Detect repeated command sequences.
    Pure Python heuristics - NO LLM.
    
    Analyzes terminal history to find patterns and suggests
    saving as named workflows after MIN_REPETITIONS occurrences.
    """
    try:
        async with get_session() as session:
            # Get recent terminal history for this project
            history = await crud.get_terminal_history(session, project_id, limit=100)
            
            if not history or len(history) < MIN_COMMANDS * MIN_REPETITIONS:
                return None
            
            # Extract command sequences
            sequences = _extract_sequences(history)
            
            if not sequences:
                return None
            
            # Find repeated sequences
            sequence_counts = Counter(sequences)
            
            for seq, count in sequence_counts.most_common(5):
                if count >= MIN_REPETITIONS:
                    # Check if this pattern was already suggested/dismissed
                    pattern_hash = _hash_sequence(seq)
                    
                    if await crud.is_pattern_dismissed(session, project_id, pattern_hash):
                        continue
                    
                    commands = seq.split("||")
                    return {
                        "commands": commands,
                        "count": count,
                        "pattern_hash": pattern_hash,
                        "suggestion": f"You've run this sequence {count} times. Save as workflow?",
                        "preview": " → ".join(commands[:3]) + ("..." if len(commands) > 3 else "")
                    }
    
    except Exception as e:
        # Pattern detection errors should not fail the request
        logger.debug(f"Pattern detection skipped: {e}")
    
    return None


def _extract_sequences(history: List[dict]) -> List[str]:
    """
    Extract command sequences from history.
    Groups commands by time proximity (within MAX_GAP_MINUTES).
    """
    sequences = []
    current_seq = []
    last_time = None
    
    for entry in history:
        cmd = entry.get("command", "")
        timestamp = entry.get("timestamp")
        
        if not cmd:
            continue
        
        # Parse timestamp if it's a string
        if isinstance(timestamp, str):
            try:
                timestamp = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
            except (ValueError, AttributeError):
                timestamp = None
        
        # Skip commands that shouldn't be in workflows
        if _should_skip_command(cmd):
            continue
        
        # Check time gap
        if last_time and timestamp:
            try:
                gap = (timestamp - last_time).total_seconds() / 60
                if gap > MAX_GAP_MINUTES:
                    # Gap too large, end current sequence
                    if len(current_seq) >= MIN_COMMANDS:
                        sequences.append("||".join(current_seq))
                    current_seq = []
            except (TypeError, AttributeError):
                pass
        
        normalized = _normalize_command(cmd)
        current_seq.append(normalized)
        last_time = timestamp
        
        # Emit sequence if long enough (sliding window)
        if len(current_seq) >= MIN_COMMANDS:
            sequences.append("||".join(current_seq[-MIN_COMMANDS:]))
            # Also emit longer sequences
            for length in range(MIN_COMMANDS + 1, min(len(current_seq) + 1, 6)):
                sequences.append("||".join(current_seq[-length:]))
    
    # Emit final sequence if long enough
    if len(current_seq) >= MIN_COMMANDS:
        sequences.append("||".join(current_seq))
    
    return sequences


def _should_skip_command(cmd: str) -> bool:
    """Filter out commands that shouldn't be in workflows."""
    cmd_lower = cmd.lower().strip()
    
    # Skip empty or very short commands
    if len(cmd_lower) < 2:
        return True
    
    # Skip navigation commands (single word cd, ls, etc.)
    skip_single = {'cd', 'ls', 'dir', 'pwd', 'cls', 'clear', 'exit', 'quit', 'history'}
    parts = cmd.split()
    if len(parts) == 1 and parts[0].lower() in skip_single:
        return True
    
    # Keep meaningful single commands
    keep_single = {'build', 'test', 'lint', 'deploy', 'install', 'start', 'run'}
    if len(parts) == 1 and parts[0].lower() in keep_single:
        return False
    
    # Skip commands with timestamps/UUIDs/random values
    if any(x in cmd_lower for x in ['--timestamp', '--uuid', '--random', '--seed']):
        return True
    
    # Skip git log/status/diff without specific flags (exploratory)
    if cmd_lower.startswith('git ') and any(x in cmd_lower for x in ['log', 'status', 'diff']) and len(parts) <= 2:
        return True
    
    return False


def _normalize_command(cmd: str) -> str:
    """
    Normalize command for pattern matching.
    Replaces specific paths/args with placeholders to find structural patterns.
    """
    parts = cmd.split()
    normalized = []
    
    for i, part in enumerate(parts):
        # Keep flags as-is
        if part.startswith('-'):
            normalized.append(part)
        # Replace paths with placeholder
        elif '/' in part or '\\' in part:
            normalized.append('<path>')
        # Replace numbers (likely ports, IDs)
        elif part.isdigit() and len(part) > 2:
            normalized.append('<num>')
        # Replace UUIDs
        elif re.match(r'^[a-f0-9]{8}-[a-f0-9]{4}-', part.lower()):
            normalized.append('<uuid>')
        # Replace file extensions
        elif '.' in part and i > 0:
            ext = part.split('.')[-1]
            if ext in {'js', 'ts', 'py', 'go', 'rs', 'java', 'cpp', 'c', 'h'}:
                normalized.append(f'<file>.{ext}')
            else:
                normalized.append(part)
        else:
            normalized.append(part)
    
    return ' '.join(normalized)


def _hash_sequence(seq: str) -> str:
    """Hash a sequence for deduplication and tracking."""
    return hashlib.md5(seq.encode()).hexdigest()[:12]


# ============= LEARNING PERSISTENCE =============

async def _log_learnings(project_id: str, learnings: List[str]):
    """Log learnings to database audit log (async)."""
    try:
        async with get_session() as session:
            for learning in learnings:
                await crud.AuditLogCRUD.create(
                    session,
                    project_id=project_id,
                    node="learning",
                    action_type="learning",
                    action_detail=learning
                )
    except Exception as e:
        logger.debug(f"Failed to log learning: {e}")


async def _track_tool_usage(project_id: str, tools: List[str]):
    """Track tool usage frequency for pattern analysis."""
    try:
        async with get_session() as session:
            for tool in tools:
                await crud.AuditLogCRUD.create(
                    session,
                    project_id=project_id,
                    node="learning",
                    action_type="tool_usage",
                    action_detail=tool
                )
    except Exception as e:
        logger.debug(f"Failed to track tool usage: {e}")


# ============= LEGACY PATTERN STORE (for backwards compatibility) =============

class PatternStore:
    """
    In-memory pattern store for backwards compatibility.
    New code should use the database via crud operations.
    """
    
    def __init__(self):
        self._patterns = []
        self._command_frequency = {}
        self._error_patterns = []
    
    async def store_pattern(self, pattern: dict) -> bool:
        """Store a learned pattern"""
        pattern["timestamp"] = datetime.now().isoformat()
        self._patterns.append(pattern)
        return True
    
    async def store_command_usage(self, command: str, project_id: str = None) -> bool:
        """Track command usage frequency"""
        key = f"{project_id}:{command}" if project_id else command
        self._command_frequency[key] = self._command_frequency.get(key, 0) + 1
        return True
    
    async def store_error_pattern(self, error: dict) -> bool:
        """Store an error pattern to avoid"""
        self._error_patterns.append(error)
        return True
    
    async def get_frequent_commands(
        self, 
        project_id: str = None, 
        limit: int = 10
    ) -> List[tuple]:
        """Get most frequent commands"""
        prefix = f"{project_id}:" if project_id else ""
        relevant = {
            k: v for k, v in self._command_frequency.items() 
            if k.startswith(prefix)
        }
        sorted_cmds = sorted(relevant.items(), key=lambda x: x[1], reverse=True)
        return sorted_cmds[:limit]


# Global pattern store instance (legacy)
_pattern_store: Optional[PatternStore] = None


def get_pattern_store() -> PatternStore:
    """Get or create the pattern store singleton (legacy)"""
    global _pattern_store
    if _pattern_store is None:
        _pattern_store = PatternStore()
    return _pattern_store


# ============= KEYWORD/CONVENTION EXTRACTION (kept for reference) =============

def _extract_keywords(text: str) -> List[str]:
    """Extract meaningful keywords from text"""
    # Remove common words
    stop_words = {
        "a", "an", "the", "is", "are", "was", "were",
        "to", "for", "with", "in", "on", "at", "by",
        "and", "or", "but", "if", "then", "else",
        "i", "me", "my", "you", "your", "we", "our",
        "please", "can", "could", "would", "should",
    }
    
    # Extract words
    words = re.findall(r'\b\w+\b', text.lower())
    
    # Filter and return unique keywords
    keywords = [w for w in words if w not in stop_words and len(w) > 2]
    return list(set(keywords))[:10]


def _detect_naming_style(paths: List[str]) -> Optional[str]:
    """Detect naming style from paths"""
    names = [Path(p).stem for p in paths if p]
    
    if not names:
        return None
    
    kebab_count = sum(1 for n in names if re.match(r'^[a-z]+(-[a-z]+)*$', n))
    snake_count = sum(1 for n in names if re.match(r'^[a-z]+(_[a-z]+)*$', n))
    camel_count = sum(1 for n in names if re.match(r'^[a-z]+([A-Z][a-z]+)*$', n))
    pascal_count = sum(1 for n in names if re.match(r'^[A-Z][a-z]+([A-Z][a-z]+)*$', n))
    
    max_count = max(kebab_count, snake_count, camel_count, pascal_count)
    
    if max_count < len(names) / 2:
        return None  # No clear pattern
    
    if kebab_count == max_count:
        return "kebab-case"
    elif snake_count == max_count:
        return "snake_case"
    elif camel_count == max_count:
        return "camelCase"
    elif pascal_count == max_count:
        return "PascalCase"
    
    return None
