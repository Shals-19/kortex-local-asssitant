from typing import List, Dict, Any
from ..state import KortexState
from ...permissions.engine import permission_engine, PermissionRequired
from ...tools.registry import registry
from ...undo.stack import undo_stack
from ...storage.crud import append_audit_log
import logging

logger = logging.getLogger(__name__)


async def execution_node(state: KortexState) -> KortexState:
    """
    Execution Node - the ONLY node that touches the live system
    NO LLM - executes pre-validated tool calls from TaskPlan
    """
    
    task_plan = state.get("task_plan")
    if not task_plan or not task_plan.get("tasks"):
        return {**state, "error": "No tasks to execute"}
        
    tasks = task_plan["tasks"]
    project_id = state.get("project_id")
    results = []
    permissions_pending = []
    
    for i, task in enumerate(tasks):
        tool_id = task["tool_id"]
        params = task["params"]
        
        try:
            # Check permission BEFORE execution
            perm_result = await permission_engine.check(tool_id, params, project_id)
            
            if not perm_result.approved:
                if perm_result.needs_approval:
                    permissions_pending.append({
                        "task_index": i,
                        "tool_id": tool_id,
                        "params": params,
                        "tier": perm_result.tier,
                        "description": task.get("description", tool_id)
                    })
                    continue
                else:
                    results.append({
                        "task_index": i,
                        "tool_id": tool_id,
                        "success": False,
                        "error": "Permission denied"
                    })
                    continue
            
            # Record in undo stack for file/command operations
            if tool_id in ["file_writer", "file_deleter", "terminal_runner"]:
                await undo_stack.record(
                    operation_type=_get_undo_type(tool_id),
                    file_path=params.get("path"),
                    description=task.get("description")
                )
            
            # Execute the tool
            logger.info(f"Executing {tool_id} with params: {params}")
            result = await registry.execute(tool_id, params)
            
            # Log to audit
            await _audit_execution(tool_id, params, result, project_id)
            
            results.append({
                "task_index": i,
                "tool_id": tool_id,
                "success": True,
                "result": result
            })
            
        except PermissionRequired as e:
            permissions_pending.append({
                "task_index": i,
                "tool_id": tool_id,
                "params": params,
                "tier": e.tier,
                "description": task.get("description", tool_id)
            })
            
        except Exception as e:
            logger.error(f"Execution failed for {tool_id}: {e}")
            results.append({
                "task_index": i,
                "tool_id": tool_id,
                "success": False,
                "error": str(e)
            })
            # Don't auto-retry - show error to user
            break
            
    return {
        **state,
        "execution_results": results,
        "permissions_pending": permissions_pending,
        "current_task_index": len(results)
    }


def _get_undo_type(tool_id: str) -> str:
    """Map tool ID to undo operation type"""
    mapping = {
        "file_writer": "file_write",
        "file_deleter": "file_delete",
        "terminal_runner": "command_exec",
        "git_commit": "git_commit",
    }
    return mapping.get(tool_id, "command_exec")


async def _audit_execution(tool_id: str, params: dict, result: Any, project_id: str):
    """Log execution to audit trail"""
    from ...storage.database import get_session
    async with get_session() as session:
        await append_audit_log(
            session,
            project_id=project_id,
            node="execution",
            action_type=tool_id,
            action_detail=str(params)[:500],
            result="success" if result else "no_output",
            user_approved=True
        )
