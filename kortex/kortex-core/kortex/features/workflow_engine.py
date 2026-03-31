import json
from typing import List, Optional
from ..storage.database import get_session
from ..storage import crud
from ..undo.stack import undo_stack
import logging
from ..core.state import RoutingPath

logger = logging.getLogger(__name__)

class WorkflowEngine:
    """Manage and execute saved workflows"""
    
    async def save_workflow(
        self, 
        project_id: Optional[str],
        name: str,
        steps: List[dict],
        is_global: bool = False
    ):
        """Save a workflow"""
        async with get_session() as session:
            await undo_stack.record(
                operation_type="db_create",
                table_name="workflows",
                description=f"Save workflow: {name}"
            )
            
            return await crud.create_workflow(
                session,
                project_id=project_id if not is_global else None,
                name=name,
                steps=steps,
                is_global=is_global
            )
    
    async def run_workflow(self, workflow_id: str) -> dict:
        """Execute a workflow"""
        async with get_session() as session:
            workflow = await crud.get_workflow(session, workflow_id)
            if not workflow:
                raise ValueError(f"Workflow not found: {workflow_id}")
            
            # Increment run count
            await crud.update_workflow(session, workflow_id, run_count=workflow.run_count + 1)
            
            # Execute steps via execution node
            from ..core.state import KortexState
            from ..core.nodes.execution import execution_node
            
            state: KortexState = {
                "user_input": f"run workflow {workflow.name}",
                "project_id": workflow.project_id,
                "task_plan": {
                    "intent": f"Execute workflow: {workflow.name}",
                    "tasks": workflow.steps,
                    "confidence": 1.0
                },
                "llm_passes": 0,
                "routing_path": RoutingPath.FAST,
                "intent_type": "execute"
            }
            
            result_state = await execution_node(state)
            
            return {
                "workflow_id": workflow_id,
                "name": workflow.name,
                "results": result_state.get("execution_results", [])
            }
    
    async def promote_to_global(self, workflow_id: str):
        """Make a workflow global"""
        async with get_session() as session:
            await crud.update_workflow(session, workflow_id, is_global=True, project_id=None)
    
    async def list_workflows(self, project_id: str = None, global_only: bool = False):
        """List workflows"""
        async with get_session() as session:
            workflows = await crud.get_workflows(session, project_id, global_only)
            for workflow in workflows:
                if isinstance(workflow.steps, str):
                    try:
                        workflow.steps = json.loads(workflow.steps)
                    except Exception:
                        workflow.steps = []
            return workflows

workflow_engine = WorkflowEngine()
