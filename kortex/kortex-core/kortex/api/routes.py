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
    AuditEntry, AuditLogResponse,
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
    result = []
    for p in projects:
        result.append({
            "id": p.id,
            "name": p.name,
            "description": p.last_session_note,
            "path": p.root_path,
            "status": p.status,
            "personality_id": None,
            "metadata": {"stack": p.stack},
            "created_at": p.created_at,
            "updated_at": p.last_active or p.created_at,
        })
    return result


@router.post("/projects", response_model=ProjectResponse, status_code=201, tags=["Projects"])
async def create_project(
    project: ProjectCreate,
    db=Depends(get_db),
    undo_stack=Depends(get_undo_stack),
):
    """Create a new project."""
    # Default path to project name if not provided
    project_path = project.path or f"/projects/{project.name}"
    created = await crud.create_project(
        db,
        name=project.name,
        root_path=project_path,
        stack=json.dumps((project.metadata or {}).get("stack", []))
        if isinstance((project.metadata or {}).get("stack"), list)
        else str((project.metadata or {}).get("stack", "")),
        status="active",
        personality_preset="jarvis",
        last_session_note=project.description,
    )
    
    # Log success
    import logging
    logging.getLogger(__name__).info(f"Created project {created.name} with ID {created.id}")
    
    return {
        "id": created.id,
        "name": created.name,
        "description": created.last_session_note,
        "path": created.root_path,
        "status": created.status,
        "personality_id": None,
        "metadata": {"stack": created.stack},
        "created_at": created.created_at,
        "updated_at": created.last_active or created.created_at,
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
        "updated_at": p.last_active or p.created_at,
    }


@router.put("/projects/{project_id}", response_model=ProjectResponse, tags=["Projects"])
async def update_project(
    project_id: UUID,
    project: ProjectUpdate,
    db=Depends(get_db),
    undo_stack=Depends(get_undo_stack),
):
    """Update a project."""
    # TODO: Implement project update
    raise HTTPException(status_code=404, detail="Project not found")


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
    problems = await crud.get_problems(db, status=status)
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
                "detailed_description": p.context,
                "file_path": p.path,
                "line_number": p.line,
                "suggested_fix": p.suggested_fix,
                "metadata": {"priority": p.priority, "category": p.category},
                "created_at": p.created_at,
                "updated_at": p.updated_at,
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
    workflows = await crud.get_workflows(db)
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
    steps_data = [step.model_dump() for step in workflow.steps] if workflow.steps else []
    created = await crud.create_workflow(
        db,
        project_id=str(project_id),
        name=workflow.name,
        description=workflow.description,
        steps=steps_data,
        is_global=False,
        run_count=0,
    )
    # Parse steps back for response
    parsed_steps = []
    if isinstance(created.steps, str):
        try:
            parsed_steps = json.loads(created.steps)
        except Exception:
            parsed_steps = []
    elif isinstance(created.steps, list):
        parsed_steps = created.steps
    return {
        "id": created.id,
        "project_id": created.project_id or str(project_id),
        "name": created.name,
        "description": created.description,
        "trigger": workflow.trigger or "manual",
        "steps": parsed_steps,
        "status": "idle",
        "last_run_at": None,
        "metadata": {"is_global": created.is_global, "run_count": created.run_count},
        "created_at": created.created_at,
        "updated_at": created.updated_at,
    }


@router.post("/workflows", response_model=WorkflowResponse, status_code=201, tags=["Workflows"])
async def create_global_workflow(
    workflow: WorkflowCreate,
    db=Depends(get_db),
    undo_stack=Depends(get_undo_stack),
):
    """Create a new global workflow."""
    steps_data = [step.model_dump() for step in workflow.steps] if workflow.steps else []
    created = await crud.create_workflow(
        db,
        project_id=None,
        name=workflow.name,
        description=workflow.description,
        steps=steps_data,
        is_global=True,
        run_count=0,
    )
    parsed_steps = []
    if isinstance(created.steps, str):
        try:
            parsed_steps = json.loads(created.steps)
        except Exception:
            parsed_steps = []
    elif isinstance(created.steps, list):
        parsed_steps = created.steps

    return {
        "id": created.id,
        "project_id": created.project_id or "00000000-0000-0000-0000-000000000000",
        "name": created.name,
        "description": created.description,
        "trigger": workflow.trigger or "manual",
        "steps": parsed_steps,
        "status": "idle",
        "last_run_at": None,
        "metadata": {"is_global": created.is_global, "run_count": created.run_count},
        "created_at": created.created_at,
        "updated_at": created.updated_at,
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
    # TODO: Implement decision creation
    raise HTTPException(status_code=501, detail="Not implemented")


@router.patch("/decisions/{decision_id}", response_model=DecisionResponse, tags=["Decisions"])
async def make_decision(
    decision_id: UUID,
    decision_input: DecisionMake,
    db=Depends(get_db),
    undo_stack=Depends(get_undo_stack),
):
    """Make a decision by selecting an option."""
    # TODO: Implement decision making
    raise HTTPException(status_code=404, detail="Decision not found")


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

@router.get("/audit", response_model=list[AuditEntry], tags=["Audit"])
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
    return entries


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