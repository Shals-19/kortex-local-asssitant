from typing import Any
from ..state import KortexState
from ...storage.database import get_session
from ...storage.brain_writer import brain_writer
from ...storage import crud
from ...undo.stack import undo_stack
import logging

logger = logging.getLogger(__name__)


async def memory_node(state: KortexState) -> KortexState:
    """
    Memory Node - owns all persistent writes
    NO LLM - purely deterministic write operations
    """
    
    write_requests = state.get("write_requests", [])
    project_id = state.get("project_id")
    results = []
    
    async with get_session() as session:
        for request in write_requests:
            try:
                result = await _process_write(session, request, project_id)
                results.append({"success": True, **result})
            except Exception as e:
                logger.error(f"Write failed: {e}")
                results.append({"success": False, "error": str(e)})
                
    # Trigger async updates (non-blocking)
    if project_id and any(r["success"] for r in results):
        await brain_writer.queue_update(project_id)
        
    return {
        **state,
        "write_results": results,
        "response": _format_write_response(results, state)
    }


async def _process_write(session, request: dict, project_id: str) -> dict:
    """Process a single write request"""
    write_type = request["type"]
    data = request["data"]
    
    # Record in undo stack before write
    if write_type in ["create", "update", "delete"]:
        await undo_stack.record(
            operation_type=f"db_{write_type}",
            table_name=request.get("table"),
            record_id=request.get("id"),
            old_data=request.get("old_data")
        )
    
    if write_type == "project_update":
        project = await crud.update_project(session, project_id, **data)
        return {"type": "project", "id": project.id}
        
    elif write_type == "problem_create":
        problem = await crud.create_problem(session, project_id=project_id, **data)
        return {"type": "problem", "id": problem.id}
        
    elif write_type == "problem_resolve":
        problem = await crud.resolve_problem(session, request["id"], data["resolution"])
        return {"type": "problem", "id": problem.id, "resolved": True}
        
    elif write_type == "workflow_create":
        workflow = await crud.create_workflow(session, project_id=project_id, **data)
        return {"type": "workflow", "id": workflow.id}
        
    elif write_type == "decision_log":
        decision = await crud.create_decision(session, project_id=project_id, **data)
        return {"type": "decision", "id": decision.id}
        
    elif write_type == "task_create":
        task = await crud.create_task(session, project_id=project_id, **data)
        return {"type": "task", "id": task.id}
        
    elif write_type == "session_note":
        await crud.update_project(session, project_id, last_session_note=data["note"])
        return {"type": "session_note", "project_id": project_id}
        
    elif write_type == "audit_log":
        # Audit log is append-only
        await crud.append_audit_log(session, **data)
        return {"type": "audit", "logged": True}
        
    else:
        raise ValueError(f"Unknown write type: {write_type}")


def _format_write_response(results: list, state: KortexState) -> str:
    """Format response based on write results"""
    # Use personality formatting
    successful = [r for r in results if r["success"]]
    failed = [r for r in results if not r["success"]]
    
    if not failed:
        return f"Completed {len(successful)} write(s) successfully."
    else:
        return f"Completed {len(successful)}, failed {len(failed)}: {failed[0].get('error')}"
