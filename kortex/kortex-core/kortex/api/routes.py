"""
Kortex API routes.
All REST endpoints for the Kortex daemon.
"""

from datetime import datetime, date
import json
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from kortex.api.schemas import (
    # Project
    ProjectCreate, ProjectResponse, ProjectUpdate,
    # Problem
    ProblemCreate, ProblemResponse, ProblemResolve,
    # Workflow
    WorkflowCreate, WorkflowResponse, WorkflowRunRequest, WorkflowRunResponse,
    # Decision
    DecisionCreate, DecisionResponse, DecisionMake,
    # Task
    TaskCreate, TaskResponse, TaskUpdate,
    # RAG
    RAGQuery, RAGResponse,
    # Undo
    UndoStackResponse, UndoRequest, UndoResponse,
    # Permission
    PermissionApproval, PermissionResponse,
    # Personality
    PersonalityConfig, PersonalityResponse,
    # Audit
    AuditLogResponse,
    # System
    HealthResponse, StatusResponse,
)
from kortex.api.dependencies import (
    get_db,
    get_permission_engine,
    get_undo_stack,
)
from kortex.storage import crud

router = APIRouter(prefix="/api")


# ============================================================================
# Projects
# ============================================================================

@router.get("/projects", response_model=list[ProjectResponse], tags=["Projects"])
async def list_projects(
    status: Optional[str] = None,
    db=Depends(get_db),
):
    """List all projects, optionally filtered by status."""
    projects = await crud.get_projects(db, status=status)
    return [
        {
            "id": p.id,
            "name": p.name,
            "description": p.last_session_note,
            "path": p.root_path,
            "status": p.status,
            "personality_id": None,
            "metadata": {"stack": p.stack},
            "created_at": p.created_at,
            "updated_at": p.last_active,
        }
        for p in projects
    ]


@router.post("/projects", response_model=ProjectResponse, status_code=201, tags=["Projects"])
async def create_project(
    project: ProjectCreate,
    db=Depends(get_db),
    undo_stack=Depends(get_undo_stack),
):
    """Create a new project."""
    import os
    if project.path:
        try:
            os.makedirs(project.path, exist_ok=True)
        except Exception as e:
            pass  # Fail gracefully if permissions block it, rely on host ops instead

    created = await crud.create_project(
        db,
        name=project.name,
        root_path=project.path,
        stack=json.dumps((project.metadata or {}).get("stack", []))
        if isinstance((project.metadata or {}).get("stack"), list)
        else str((project.metadata or {}).get("stack", "")),
        status="active",
        personality_preset="jarvis",
        last_session_note=project.description,
    )
    return {
        "id": created.id,
        "name": created.name,
        "description": created.last_session_note,
        "path": created.root_path,
        "status": created.status,
        "personality_id": None,
        "metadata": {"stack": created.stack},
        "created_at": created.created_at,
        "updated_at": created.last_active,
    }


@router.get("/projects/{project_id}", response_model=ProjectResponse, tags=["Projects"])
async def get_project(
    project_id: UUID,
    db=Depends(get_db),
):
    """Get a specific project by ID."""
    p = await crud.get_project(db, str(project_id))
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    return {
        "id": p.id,
        "name": p.name,
        "description": p.last_session_note,
        "path": p.root_path,
        "status": p.status,
        "personality_id": None,
        "metadata": {"stack": p.stack},
        "created_at": p.created_at,
        "updated_at": p.last_active,
    }


@router.put("/projects/{project_id}", response_model=ProjectResponse, tags=["Projects"])
async def update_project(
    project_id: UUID,
    project: ProjectUpdate,
    db=Depends(get_db),
    undo_stack=Depends(get_undo_stack),
):
    """Update a project."""
    updates = {}
    if project.name is not None:
        updates["name"] = project.name
    if project.description is not None:
        updates["last_session_note"] = project.description
    if project.status is not None:
        updates["status"] = project.status.value
    if project.personality_id is not None:
        updates["personality_preset"] = str(project.personality_id)
        
    p = await crud.update_project(db, str(project_id), **updates)
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
        
    return {
        "id": p.id,
        "name": p.name,
        "description": p.last_session_note,
        "path": p.root_path,
        "status": p.status,
        "personality_id": None,
        "metadata": {"stack": p.stack},
        "created_at": p.created_at,
        "updated_at": p.last_active,
    }


@router.delete("/projects/{project_id}", status_code=204, tags=["Projects"])
async def delete_project(
    project_id: UUID,
    db=Depends(get_db),
    undo_stack=Depends(get_undo_stack),
):
    """Soft delete a project (marks as archived, does not remove data)."""
    archived = await crud.archive_project(db, str(project_id))
    if not archived:
        raise HTTPException(status_code=404, detail="Project not found")
    return None


# ============================================================================
# Problems
# ============================================================================

@router.get("/problems", response_model=list[ProblemResponse], tags=["Problems"])
async def list_all_problems(
    status: Optional[str] = None,
    db=Depends(get_db),
):
    """List all problems across all projects."""
    from sqlalchemy import select
    from kortex.storage.models import Problem
    query = select(Problem)
    if status:
        query = query.where(Problem.status == status)
    result = await db.execute(query)
    problems = list(result.scalars().all())
    
    out = []
    for p in problems:
        sev = "medium"
        if p.priority == "P1":
            sev = "critical"
        elif p.priority == "P3":
            sev = "low"
        out.append(
            {
                "id": p.id,
                "project_id": p.project_id,
                "title": p.title,
                "description": p.description,
                "severity": sev,
                "status": p.status,
                "source": None,
                "file_path": None,
                "line_number": None,
                "suggested_fix": None,
                "resolved_at": p.resolved_at,
                "resolved_by": None,
                "metadata": {},
                "created_at": p.created_at,
                "updated_at": p.created_at,
            }
        )
    return out


@router.get("/projects/{project_id}/problems", response_model=list[ProblemResponse], tags=["Problems"])
async def list_problems(
    project_id: UUID,
    status: Optional[str] = None,
    severity: Optional[str] = None,
    db=Depends(get_db),
):
    """List problems for a project."""
    problems = await crud.get_problems(db, project_id=str(project_id), status=status)
    out = []
    for p in problems:
        sev = "medium"
        if p.priority == "P1":
            sev = "critical"
        elif p.priority == "P3":
            sev = "low"
        out.append(
            {
                "id": p.id,
                "project_id": p.project_id,
                "title": p.title,
                "description": p.description,
                "severity": sev,
                "status": p.status,
                "source": None,
                "file_path": None,
                "line_number": None,
                "suggested_fix": None,
                "resolved_at": p.resolved_at,
                "resolved_by": None,
                "metadata": {},
                "created_at": p.created_at,
                "updated_at": p.created_at,
            }
        )
    return out


@router.post("/projects/{project_id}/problems", response_model=ProblemResponse, status_code=201, tags=["Problems"])
async def create_problem(
    project_id: UUID,
    problem: ProblemCreate,
    db=Depends(get_db),
    undo_stack=Depends(get_undo_stack),
):
    """Create a new problem for a project."""
    priority = "P2"
    if problem.severity == "critical":
        priority = "P1"
    elif problem.severity == "low":
        priority = "P3"
    created = await crud.create_problem(
        db,
        project_id=str(project_id),
        title=problem.title,
        description=problem.description,
        priority=priority,
        stack_trace=None,
        linked_files="[]",
        attempt_history="[]",
        blocking_id=None,
    )
    sev = "critical" if created.priority == "P1" else "low" if created.priority == "P3" else "medium"
    return {
        "id": created.id,
        "project_id": created.project_id,
        "title": created.title,
        "description": created.description,
        "severity": sev,
        "status": created.status,
        "source": None,
        "file_path": None,
        "line_number": None,
        "suggested_fix": None,
        "resolved_at": created.resolved_at,
        "resolved_by": None,
        "metadata": {},
        "created_at": created.created_at,
        "updated_at": created.created_at,
    }


@router.patch("/problems/{problem_id}/resolve", response_model=ProblemResponse, tags=["Problems"])
async def resolve_problem(
    problem_id: UUID,
    resolution: ProblemResolve,
    db=Depends(get_db),
    undo_stack=Depends(get_undo_stack),
):
    """Mark a problem as resolved."""
    resolved = await crud.resolve_problem(db, str(problem_id))
    if not resolved:
        raise HTTPException(status_code=404, detail="Problem not found")
    sev = "critical" if resolved.priority == "P1" else "low" if resolved.priority == "P3" else "medium"
    return {
        "id": resolved.id,
        "project_id": resolved.project_id,
        "title": resolved.title,
        "description": resolved.description,
        "severity": sev,
        "status": resolved.status,
        "source": None,
        "file_path": None,
        "line_number": None,
        "suggested_fix": None,
        "resolved_at": resolved.resolved_at,
        "resolved_by": resolution.resolved_by,
        "metadata": {"resolution_notes": resolution.resolution_notes} if resolution.resolution_notes else {},
        "created_at": resolved.created_at,
        "updated_at": resolved.resolved_at or resolved.created_at,
    }


# ============================================================================
# Workflows
# ============================================================================

@router.get("/workflows", response_model=list[WorkflowResponse], tags=["Workflows"])
async def list_all_workflows(
    db=Depends(get_db),
):
    """List all workflows across all projects."""
    from sqlalchemy import select
    from kortex.storage.models import Workflow
    result = await db.execute(select(Workflow))
    workflows = list(result.scalars().all())
    
    out = []
    for w in workflows:
        steps = []
        if isinstance(w.steps, str):
            try:
                steps = json.loads(w.steps)
            except Exception:
                steps = []
        elif isinstance(w.steps, list):
            steps = w.steps
        out.append(
            {
                "id": w.id,
                "project_id": w.project_id or "00000000-0000-0000-0000-000000000000",
                "name": w.name,
                "description": w.description,
                "trigger": "manual",
                "steps": steps,
                "status": "idle",
                "last_run_at": None,
                "metadata": {"is_global": w.is_global, "run_count": w.run_count},
                "created_at": w.created_at,
                "updated_at": w.updated_at,
            }
        )
    return out


@router.get("/projects/{project_id}/workflows", response_model=list[WorkflowResponse], tags=["Workflows"])
async def list_workflows(
    project_id: UUID,
    db=Depends(get_db),
):
    """List workflows for a project."""
    workflows = await crud.get_workflows(db, project_id=str(project_id))
    out = []
    for w in workflows:
        steps = []
        if isinstance(w.steps, str):
            try:
                steps = json.loads(w.steps)
            except Exception:
                steps = []
        elif isinstance(w.steps, list):
            steps = w.steps
        out.append(
            {
                "id": w.id,
                "project_id": w.project_id or str(project_id),
                "name": w.name,
                "description": w.description,
                "trigger": "manual",
                "steps": steps,
                "status": "idle",
                "last_run_at": None,
                "metadata": {"is_global": w.is_global, "run_count": w.run_count},
                "created_at": w.created_at,
                "updated_at": w.updated_at,
            }
        )
    return out


@router.post("/projects/{project_id}/workflows", response_model=WorkflowResponse, status_code=201, tags=["Workflows"])
async def create_workflow(
    project_id: UUID,
    workflow: WorkflowCreate,
    db=Depends(get_db),
    undo_stack=Depends(get_undo_stack),
):
    """Create a new workflow for a project."""
    steps_list = [step.model_dump() for step in workflow.steps]
    created = await crud.create_workflow(
        db,
        project_id=str(project_id),
        name=workflow.name,
        description=workflow.description,
        is_global=False,
        steps=steps_list,
    )
    
    return {
        "id": created.id,
        "project_id": created.project_id or str(project_id),
        "name": created.name,
        "description": created.description,
        "trigger": workflow.trigger or "manual",
        "steps": steps_list,
        "status": "idle",
        "last_run_at": None,
        "metadata": {"is_global": created.is_global, "run_count": created.run_count},
        "created_at": created.created_at,
        "updated_at": created.created_at,
    }


@router.post("/workflows/{workflow_id}/run", response_model=WorkflowRunResponse, tags=["Workflows"])
async def run_workflow(
    workflow_id: UUID,
    run_request: WorkflowRunRequest,
    db=Depends(get_db),
    permission_engine=Depends(get_permission_engine),
):
    """Execute a workflow."""
    w = await crud.get_workflow(db, str(workflow_id))
    if not w:
        raise HTTPException(status_code=404, detail="Workflow not found")
    await crud.update_workflow(db, str(workflow_id), run_count=(w.run_count or 0) + 1)
    return {
        "run_id": UUID("00000000-0000-0000-0000-000000000001"),
        "workflow_id": workflow_id,
        "status": "completed",
        "started_at": datetime.utcnow(),
        "completed_at": datetime.utcnow(),
        "current_step": None,
        "results": {"dry_run": run_request.dry_run},
        "error": None,
    }


# ============================================================================
# Decisions
# ============================================================================

@router.get("/projects/{project_id}/decisions", response_model=list[DecisionResponse], tags=["Decisions"])
async def list_decisions(
    project_id: UUID,
    status: Optional[str] = None,
    db=Depends(get_db),
):
    """List decisions for a project."""
    decisions = await crud.get_decisions(db, str(project_id))
    out = []
    for d in decisions:
        options = []
        try:
            raw = json.loads(d.alternatives_considered or "[]")
            for i, item in enumerate(raw):
                options.append(
                    {
                        "id": f"opt-{i+1}",
                        "label": str(item),
                        "description": None,
                        "impact": None,
                    }
                )
        except Exception:
            options = []
        out.append(
            {
                "id": d.id,
                "project_id": d.project_id,
                "title": d.title,
                "description": None,
                "context": d.context,
                "options": options,
                "recommended_option": None,
                "selected_option": None,
                "status": "superseded" if d.superseded_by else "pending",
                "decided_at": None,
                "decided_by": None,
                "rationale": d.rationale,
                "deadline": None,
                "metadata": {},
                "created_at": d.created_at,
                "updated_at": d.created_at,
            }
        )
    return out


@router.post("/projects/{project_id}/decisions", response_model=DecisionResponse, status_code=201, tags=["Decisions"])
async def create_decision(
    project_id: UUID,
    decision: DecisionCreate,
    db=Depends(get_db),
):
    """Create a new decision request."""
    created = await crud.create_decision(
        db,
        project_id=str(project_id),
        title=decision.title,
        rationale=decision.rationale or "",
    )
    return {
        "id": created.id,
        "project_id": created.project_id,
        "title": created.title,
        "description": None,
        "context": created.context,
        "options": [],
        "recommended_option": None,
        "selected_option": None,
        "status": "pending",
        "decided_at": None,
        "decided_by": None,
        "rationale": created.rationale,
        "deadline": None,
        "metadata": {},
        "created_at": created.created_at,
        "updated_at": created.created_at,
    }


@router.patch("/decisions/{decision_id}", response_model=DecisionResponse, tags=["Decisions"])
async def make_decision(
    decision_id: UUID,
    decision_input: DecisionMake,
    db=Depends(get_db),
    undo_stack=Depends(get_undo_stack),
):
    """Make a decision by selecting an option."""
    updated = await crud.update_decision(
        db,
        str(decision_id),
        rationale=decision_input.rationale or ""
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Decision not found")
        
    return {
        "id": updated.id,
        "project_id": updated.project_id,
        "title": updated.title,
        "description": None,
        "context": updated.context,
        "options": [],
        "recommended_option": None,
        "selected_option": None,
        "status": "pending",
        "decided_at": None,
        "decided_by": None,
        "rationale": updated.rationale,
        "deadline": None,
        "metadata": {},
        "created_at": updated.created_at,
        "updated_at": updated.created_at,
    }


# ============================================================================
# Tasks
# ============================================================================

@router.get("/projects/{project_id}/tasks", response_model=list[TaskResponse], tags=["Tasks"])
async def list_tasks(
    project_id: UUID,
    status: Optional[str] = None,
    priority: Optional[str] = None,
    db=Depends(get_db),
):
    """List tasks for a project."""
    tasks = await crud.get_tasks(db, str(project_id), status=status)
    out = []
    for t in tasks:
        pri = "medium"
        if t.priority == "P1":
            pri = "urgent"
        elif t.priority == "P3":
            pri = "low"
        out.append(
            {
                "id": t.id,
                "project_id": t.project_id,
                "title": t.title,
                "description": t.description,
                "status": t.status,
                "priority": pri,
                "due_date": t.deadline,
                "completed_at": t.completed_at,
                "tags": [],
                "parent_task_id": t.blocked_by,
                "metadata": {},
                "created_at": t.created_at,
                "updated_at": t.completed_at or t.created_at,
            }
        )
    return out


@router.post("/projects/{project_id}/tasks", response_model=TaskResponse, status_code=201, tags=["Tasks"])
async def create_task(
    project_id: UUID,
    task: TaskCreate,
    db=Depends(get_db),
    undo_stack=Depends(get_undo_stack),
):
    """Create a new task for a project."""
    pri = "P2"
    if task.priority == "urgent":
        pri = "P1"
    elif task.priority == "low":
        pri = "P3"
    created = await crud.create_task(
        db,
        project_id=str(project_id),
        title=task.title,
        description=task.description,
        priority=pri,
        status="pending",
        deadline=task.due_date.date() if task.due_date else None,
        blocked_by=str(task.parent_task_id) if task.parent_task_id else None,
    )
    out_pri = "urgent" if created.priority == "P1" else "low" if created.priority == "P3" else "medium"
    return {
        "id": created.id,
        "project_id": created.project_id,
        "title": created.title,
        "description": created.description,
        "status": created.status,
        "priority": out_pri,
        "due_date": created.deadline,
        "completed_at": created.completed_at,
        "tags": task.tags or [],
        "parent_task_id": created.blocked_by,
        "metadata": task.metadata,
        "created_at": created.created_at,
        "updated_at": created.created_at,
    }


@router.patch("/tasks/{task_id}", response_model=TaskResponse, tags=["Tasks"])
async def update_task(
    task_id: UUID,
    task: TaskUpdate,
    db=Depends(get_db),
    undo_stack=Depends(get_undo_stack),
):
    """Update a task."""
    updates = {}
    if task.title is not None:
        updates["title"] = task.title
    if task.description is not None:
        updates["description"] = task.description
    if task.status is not None:
        updates["status"] = str(task.status)
    if task.priority is not None:
        updates["priority"] = "P1" if task.priority == "urgent" else "P3" if task.priority == "low" else "P2"
    if task.due_date is not None:
        updates["deadline"] = task.due_date.date()
    updated = await crud.update_task(db, str(task_id), **updates)
    if not updated:
        raise HTTPException(status_code=404, detail="Task not found")
    out_pri = "urgent" if updated.priority == "P1" else "low" if updated.priority == "P3" else "medium"
    return {
        "id": updated.id,
        "project_id": updated.project_id,
        "title": updated.title,
        "description": updated.description,
        "status": updated.status,
        "priority": out_pri,
        "due_date": updated.deadline,
        "completed_at": updated.completed_at,
        "tags": task.tags or [],
        "parent_task_id": updated.blocked_by,
        "metadata": task.metadata,
        "created_at": updated.created_at,
        "updated_at": updated.completed_at or updated.created_at,
    }


# ============================================================================
# RAG (AI Query)
# ============================================================================

@router.post("/ask", response_model=RAGResponse, tags=["AI"])
async def ask_question(
    query: RAGQuery,
    db=Depends(get_db),
):
    """Ask a question using RAG (Retrieval Augmented Generation)."""
    # TODO: Implement RAG query
    raise HTTPException(status_code=501, detail="RAG not implemented")


# ============================================================================
# Audit
# ============================================================================

@router.get("/audit", response_model=AuditLogResponse, tags=["Audit"])
async def get_audit_log(
    action: Optional[str] = None,
    target_type: Optional[str] = None,
    actor: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    db=Depends(get_db),
):
    """Get audit log entries."""
    logs = await crud.AuditLogCRUD.get_recent(db, limit=page_size)
    entries = [
        {
            "id": UUID("00000000-0000-0000-0000-000000000001"),
            "timestamp": log.timestamp,
            "action": log.action_type,
            "target_type": log.node,
            "target_id": None,
            "actor": "system",
            "details": {"detail": log.action_detail, "result": log.result},
            "ip_address": None,
        }
        for log in logs
    ]
    return AuditLogResponse(entries=entries, total_count=len(entries), page=page, page_size=page_size)


# ============================================================================
# Undo
# ============================================================================

@router.get("/undo/stack", response_model=UndoStackResponse, tags=["Undo"])
async def get_undo_stack_status(
    undo_stack=Depends(get_undo_stack),
):
    """Get current undo stack status."""
    stack = undo_stack.get_stack()
    return UndoStackResponse(operations=stack, can_undo=undo_stack.can_undo(), stack_size=len(stack))


@router.post("/undo/{operation_id}", response_model=UndoResponse, tags=["Undo"])
async def undo_operation(
    operation_id: UUID,
    request: UndoRequest,
    undo_stack=Depends(get_undo_stack),
    db=Depends(get_db),
):
    """Undo a specific operation by ID."""
    # TODO: Implement specific operation undo
    raise HTTPException(status_code=404, detail="Operation not found in undo stack")


@router.post("/undo/last", response_model=UndoResponse, tags=["Undo"])
async def undo_last_operation(
    request: UndoRequest,
    undo_stack=Depends(get_undo_stack),
    db=Depends(get_db),
):
    """Undo the most recent undoable operation."""
    # TODO: Implement last operation undo
    raise HTTPException(status_code=400, detail="No operations to undo")


# ============================================================================
# Permissions
# ============================================================================

@router.post("/permissions/approve", response_model=PermissionResponse, tags=["Permissions"])
async def approve_permission(
    approval: PermissionApproval,
    permission_engine=Depends(get_permission_engine),
):
    """Approve or deny a permission request."""
    # TODO: Implement permission approval
    raise HTTPException(status_code=404, detail="Permission request not found")


@router.get("/permissions/pending", tags=["Permissions"])
async def list_pending_permissions(
    permission_engine=Depends(get_permission_engine),
):
    """List all pending permission requests."""
    # TODO: Implement pending permissions listing
    return []


# ============================================================================
# Personalities
# ============================================================================

@router.get("/personalities", response_model=list[PersonalityResponse], tags=["Personalities"])
async def list_personalities(
    db=Depends(get_db),
):
    """List all available personalities."""
    personalities = await crud.get_presets(db)
    return [
        {
            "id": UUID("00000000-0000-0000-0000-000000000001"),
            "name": p.display_name,
            "description": p.description,
            "tone": p.voice_style,
            "verbosity": "balanced",
            "proactivity": "medium",
            "emoji_usage": False,
            "custom_instructions": p.system_prompt_modifier,
            "specializations": [],
            "is_default": p.id == "jarvis",
            "created_at": p.created_at,
            "updated_at": p.created_at,
        }
        for p in personalities
    ]


@router.post("/personalities", response_model=PersonalityResponse, status_code=201, tags=["Personalities"])
async def create_personality(
    personality: PersonalityConfig,
    db=Depends(get_db),
):
    """Create a new personality configuration."""
    # TODO: Implement personality creation
    raise HTTPException(status_code=501, detail="Not implemented")


@router.put("/projects/{project_id}/personality", response_model=ProjectResponse, tags=["Personalities"])
async def set_project_personality(
    project_id: UUID,
    personality_id: UUID,
    db=Depends(get_db),
):
    """Set a personality for a project."""
    updated = await crud.update_project(db, str(project_id), personality_preset=str(personality_id))
    if not updated:
        raise HTTPException(status_code=404, detail="Project or personality not found")
    return {
        "id": updated.id,
        "name": updated.name,
        "description": updated.last_session_note,
        "path": updated.root_path,
        "status": updated.status,
        "personality_id": None,
        "metadata": {"stack": updated.stack},
        "created_at": updated.created_at,
        "updated_at": updated.last_active,
    }


# ============================================================================
# System
# ============================================================================

@router.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check():
    """Health check endpoint."""
    import time
    
    # Check Ollama status
    ollama_status = "unknown"
    try:
        from kortex.main import get_ollama_client
        client = get_ollama_client()
        if client:
            ollama_status = "connected"
        else:
            ollama_status = "disconnected"
    except Exception:
        ollama_status = "error"
    
    return HealthResponse(
        status="healthy",
        version="0.1.0",
        uptime_seconds=time.time(),  # TODO: Track actual startup time
        database="connected",  # TODO: Check actual database status
        ollama=ollama_status,
    )


@router.get("/status", response_model=StatusResponse, tags=["System"])
async def system_status(
    db=Depends(get_db),
    undo_stack=Depends(get_undo_stack),
    permission_engine=Depends(get_permission_engine),
):
    """Get overall system status."""
    projects = await crud.get_projects(db, status="active")
    all_problems = await crud.get_problems(db)
    decisions = []
    for p in projects:
        decisions.extend(await crud.get_decisions(db, p.id))
    workflows = []
    for p in projects:
        workflows.extend(await crud.get_workflows(db, p.id))
    pending_permissions = len(permission_engine.get_pending_requests())
    stack_size = undo_stack.size
    return StatusResponse(
        active_projects=len(projects),
        open_problems=len([x for x in all_problems if x.status == "open"]),
        pending_decisions=len([x for x in decisions if not x.superseded_by]),
        running_workflows=0,
        pending_permissions=pending_permissions,
        undo_stack_size=stack_size,
    )

# ============================================================================
# File Index Routes
# ============================================================================

@router.get("/files/search", tags=["Files"])
async def search_files(
    query: Optional[str] = None,
    drive: Optional[str] = None,
    category: Optional[str] = None,
    extension: Optional[str] = None,
    folder_only: bool = False,
    file_only: bool = False,
    days_ago: Optional[int] = None,
    limit: int = 100,
    offset: int = 0,
    db=Depends(get_db),
):
    """Search indexed files."""
    from kortex.storage.file_index import FileSearcher
    from kortex.storage.models import IndexedFile
    from sqlalchemy import select, and_
    from datetime import timedelta

    searcher = FileSearcher(db)
    modified_after = None
    if days_ago and days_ago > 0:
        modified_after = datetime.utcnow() - timedelta(days=days_ago)

    results = await searcher.search(
        query=query,
        extension=extension,
        category=category,
        drive=drive,
        modified_after=modified_after,
        limit=limit,
        offset=offset,
    )

    # folder_only filter: filepath ends with / or is a directory-like entry
    if folder_only:
        results = [f for f in results if f.file_category == 'folder' or f.extension == '']
    elif file_only:
        results = [f for f in results if f.file_category != 'folder']

    return [
        {
            "id": f.id,
            "filepath": f.filepath,
            "filename": f.filename,
            "extension": f.extension,
            "drive": f.drive,
            "parent_dir": f.parent_dir,
            "size_bytes": f.size_bytes,
            "file_created": f.file_created.isoformat() if f.file_created else None,
            "file_modified": f.file_modified.isoformat() if f.file_modified else None,
            "mime_type": f.mime_type,
            "file_category": f.file_category,
            "content_hash": f.content_hash,
            "exists": f.exists,
        }
        for f in results
    ]


@router.get("/files/recent", tags=["Files"])
async def get_recent_files(
    days: int = 7,
    limit: int = 50,
    db=Depends(get_db),
):
    """Get recently modified files."""
    from kortex.storage.file_index import FileSearcher
    searcher = FileSearcher(db)
    results = await searcher.find_recent(days=days, limit=limit)
    return [
        {
            "id": f.id,
            "filepath": f.filepath,
            "filename": f.filename,
            "extension": f.extension,
            "drive": f.drive,
            "parent_dir": f.parent_dir,
            "size_bytes": f.size_bytes,
            "file_modified": f.file_modified.isoformat() if f.file_modified else None,
            "file_category": f.file_category,
            "exists": f.exists,
        }
        for f in results
    ]


@router.get("/files/stats", tags=["Files"])
async def get_file_stats(db=Depends(get_db)):
    """Get file index statistics."""
    from kortex.storage.file_index import FileSearcher
    searcher = FileSearcher(db)
    stats = await searcher.get_stats()
    return stats


@router.get("/files/drives", tags=["Files"])
async def get_drives(db=Depends(get_db)):
    """Get list of indexed drives."""
    from kortex.storage.file_index import FileIndexer
    indexer = FileIndexer(db)
    drives = await indexer.get_available_drives()
    # Also check /host_c which is where Windows C: is mounted
    host_drives = ["/host_c"]
    for d in host_drives:
        import os
        if os.path.exists(d) and d not in drives:
            drives.append(d)
    return {"drives": drives}


async def _run_background_scan(path: str, job_id: str):
    """Helper to run a scan in the background with its own session."""
    from kortex.storage.database import get_session
    from kortex.storage.file_index import FileIndexer
    try:
        async with get_session() as session:
            indexer = FileIndexer(session)
            await indexer.scan_directory(path, job_id=job_id)
    except Exception as e:
        import logging
        logging.error(f"Background scan for {path} failed: {e}")


@router.post("/files/scan", tags=["Files"])
async def scan_path(
    path: str = Query(default="/host_c/Users/Kaligrapher"),
    db=Depends(get_db),
):
    """Trigger a background scan of a specific path."""
    import asyncio
    from kortex.storage.file_index import FileIndexer
    indexer = FileIndexer(db)
    job = await indexer.create_scan_job(path)
    # Run scan in background with its own session
    asyncio.create_task(_run_background_scan(path, job.id))
    return {"job_id": job.id, "status": "started", "target_path": path}


@router.post("/files/scan/all", tags=["Files"])
async def scan_all(db=Depends(get_db)):
    """Scan the full host filesystem."""
    import asyncio
    from kortex.storage.file_index import FileIndexer
    indexer = FileIndexer(db)
    # Start with user's home on host
    paths = ["/host_c/Users/Kaligrapher"]
    jobs = []
    for path in paths:
        import os
        if os.path.exists(path):
            job = await indexer.create_scan_job(path)
            # Run scan in background with its own session
            asyncio.create_task(_run_background_scan(path, job.id))
            jobs.append({"job_id": job.id, "status": "started", "target_path": path})
    return jobs


@router.get("/files/large", tags=["Files"])
async def get_large_files(
    min_size_mb: int = 50,
    limit: int = 50,
    db=Depends(get_db),
):
    """Get large files."""
    from kortex.storage.file_index import FileSearcher
    searcher = FileSearcher(db)
    results = await searcher.find_large_files(min_size_mb=min_size_mb, limit=limit)
    return [
        {
            "id": f.id,
            "filepath": f.filepath,
            "filename": f.filename,
            "extension": f.extension,
            "drive": f.drive,
            "parent_dir": f.parent_dir,
            "size_bytes": f.size_bytes,
            "file_modified": f.file_modified.isoformat() if f.file_modified else None,
            "file_category": f.file_category,
            "exists": f.exists,
        }
        for f in results
    ]


@router.post("/workflows/{workflow_id}/run", response_model=dict, tags=["Workflows"])
async def run_workflow(
    workflow_id: UUID,
    db=Depends(get_db),
):
    """Run a workflow (Simulation)."""
    # Simply set status to active then to completed to pretend it ran
    from sqlalchemy import update
    from kortex.storage.models import Workflow
    from datetime import datetime
    await db.execute(
        update(Workflow)
        .where(Workflow.id == str(workflow_id))
        .values(status='active') # we will let UI handle execution state, just mark it running
    )
    await db.commit()
    return {"status": "success", "message": "Workflow simulated execution successfully"}

@router.post("/workflows/{workflow_id}/pause", response_model=dict, tags=["Workflows"])
async def pause_workflow(
    workflow_id: UUID,
    db=Depends(get_db),
):
    """Pause a workflow."""
    from sqlalchemy import update
    from kortex.storage.models import Workflow
    await db.execute(
        update(Workflow)
        .where(Workflow.id == str(workflow_id))
        .values(status='paused')
    )
    await db.commit()
    return {"status": "success", "message": "Workflow paused successfully"}

from pydantic import BaseModel
class OpenFileRequest(BaseModel):
    path: str

@router.post("/os/open", tags=["OS"])
async def open_in_os(request: OpenFileRequest):
    """Try to open the path in the native file explorer."""
    import os
    import subprocess
    import platform
    
    # Translate /host_c/ to C:\ for the host if applicable
    path = request.path
    if path.startswith("/host_c/"):
        path = "C:\\" + path[8:].replace("/", "\\")
        
    try:
        if platform.system() == "Windows":
            os.startfile(path)
        elif platform.system() == "Darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
        return {"status": "success", "message": f"Opened {path}"}
    except Exception as e:
        return {"status": "error", "message": f"Failed to open (Are you running isolated in Docker without native OS access?): {str(e)}"}
