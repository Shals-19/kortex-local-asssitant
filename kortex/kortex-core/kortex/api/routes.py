"""
Kortex API routes.
All REST endpoints for the Kortex daemon.
"""

import re
import logging
from datetime import datetime, date
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Optional, Any
from uuid import UUID

from kortex.api.ollama import get_ollama_client, get_best_model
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
    # Assistant
    AssistantCommandRequest, AssistantCommandResponse,
    # Chat
    ChatMessageCreate, ChatMessageResponse, ChatHistoryResponse,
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
    get_ollama_client,
)
from kortex.storage import crud

from pydantic import BaseModel

router = APIRouter(prefix="/api")
logger = logging.getLogger(__name__)  # ADD THIS LINE

class OpenPath(BaseModel):
    path: str


def _to_host_path(path_str: str) -> Path:
    """Translate a Windows path to the Docker host mount path.
    Inside Docker, C:\ is mounted at /host_c, so C:/Users/... → /host_c/Users/...
    When running natively on Windows, the path is returned as-is.
    """
    import re as _re
    # Match drive letter patterns: C:/, C:\, c:/, etc.
    m = _re.match(r'^([A-Za-z]):[/\\](.*)', path_str)
    if m and Path('/host_c').exists():
        drive = m.group(1).lower()
        rest = m.group(2)
        return Path(f'/host_{drive}') / rest
    return Path(path_str)


def _normalize_text(value: Optional[str]) -> str:
    return value.strip().lower() if value else ""


async def _find_project_by_name(db, project_name: str):
    if not project_name:
        return None
    projects = await crud.get_projects(db)
    normalized = _normalize_text(project_name)
    for proj in projects:
        if _normalize_text(proj.name) == normalized:
            return proj
    for proj in projects:
        if normalized in _normalize_text(proj.name):
            return proj
    return None


async def _find_workflow_by_name(db, workflow_name: str, project_id: Optional[str] = None):
    if not workflow_name:
        return None
    workflows = await crud.get_workflows(db, project_id=project_id) if project_id else await crud.get_workflows(db)
    normalized = _normalize_text(workflow_name)
    for wf in workflows:
        if _normalize_text(wf.name) == normalized:
            return wf
    for wf in workflows:
        if normalized in _normalize_text(wf.name):
            return wf
    return None


def _extract_json_object(text: str) -> str:
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end >= 0 and end > start:
        return text[start:end+1]
    return text


async def _parse_assistant_command(command: str, ollama_client: Optional[Any]) -> dict[str, Any]:
    parsed: dict[str, Any] = {
        "action": "noop",
        "project_name": None,
        "project_id": None,
        "workflow_name": None,
        "workflow_id": None,
        "path": None,
        "description": None,
        "steps": None,
        "confirm": False,
        "stack": None,
        "source_path": None,
        "target_format": None,
        "new_name": None,
    }

    if ollama_client is not None:
        prompt = (
            "You are a KORTEX assistant parser. Convert the user's natural language command "
            "into a JSON object using only the specified fields. Respond with valid JSON only."
        )
        schema = {
            "action": "create_project|scaffold_project|update_project|rename_project|delete_project|"
                      "create_workflow|run_workflow|convert_file|rename_file|open_folder|"
                      "generate_plan|list_files|noop",
            "project_name": "string optional",
            "project_id": "string optional",
            "workflow_name": "string optional",
            "workflow_id": "string optional",
            "path": "string optional",
            "description": "string optional",
            "steps": "list of step objects optional",
            "confirm": "boolean optional",
            "stack": "string optional — e.g. html, fastapi, react, flask, node, python",
            "source_path": "string optional — file path for conversion/rename",
            "target_format": "string optional — e.g. docx, pdf",
            "new_name": "string optional — new name for rename",
        }
        try:
            model = await get_best_model()
            response = await ollama_client.post(
                "/api/chat",
                json={
                    "model": model,
                    "messages": [
                        {"role": "system", "content": prompt},
                        {"role": "user", "content": f"Command: {command}\nSchema: {json.dumps(schema)}"},
                    ],
                    "stream": False,
                    "options": {"temperature": 0.2},
                },
                timeout=30.0,
            )
            if response.status_code == 200:
                body = response.json()
                content = body.get("message", {}).get("content", "") or ""
                json_text = _extract_json_object(content)
                parsed.update(json.loads(json_text))
                return parsed
        except Exception as e:
            logger.warning(f"LLM command parsing failed, falling back to regex: {e}")

    # ── regex fallback ──────────────────────────────────────────────────────
    lower = command.lower()

    # ── Detect action ─────────────────────────────────────────────────────

    # --- File conversion (check early — "convert pdf to word" etc.) ---
    if re.search(r'(?:convert|turn|change|transform)\s+.+\s+(?:to|into)\s+(?:pdf|docx|word|doc)', lower):
        parsed["action"] = "convert_file"
    elif re.search(r'(?:pdf|docx|word)\s+to\s+(?:pdf|docx|word)', lower):
        parsed["action"] = "convert_file"

    # --- Rename file ---
    elif re.search(r'rename\s+(?:file|folder)?\s*.+\s+to\s+', lower):
        parsed["action"] = "rename_file"

    # --- Open folder/project ---
    elif re.search(r'open\s+(?:the\s+)?(?:project|folder|directory|dir)\s+', lower):
        parsed["action"] = "open_folder"
    elif re.search(r'open\s+(?:existing\s+)?(?:project|folder)\s*', lower):
        parsed["action"] = "open_folder"

    # --- Generate plan/implementation plan ---
    elif re.search(r'(?:give|generate|create|make|write)\s+(?:me\s+)?(?:a\s+)?(?:an?\s+)?(?:implementation\s+)?plan', lower):
        parsed["action"] = "generate_plan"
    elif "implementation plan" in lower or "workflow plan" in lower:
        parsed["action"] = "generate_plan"

    # --- List files ---
    elif re.search(r'(?:show|list|display|what\'?s?\s+in)\s+(?:the\s+)?(?:files|contents|dir)', lower):
        parsed["action"] = "list_files"

    # --- Project creation (with potential stack detection) ---
    elif re.search(r'(?:create|make|start|bootstrap|init|scaffold)\s+(?:a\s+)?(?:new\s+)?(?:website|web\s*page|html|react|flask|django|node|express|fastapi|python)\s+(?:project|app|site|page)', lower):
        parsed["action"] = "scaffold_project"
    elif re.search(r'(?:create|make|start|bootstrap|init|scaffold)\s+(?:a\s+)?(?:new\s+)?project\s+.+(?:with|using)\s+(?:html|css|js|javascript|react|flask|node|python|fastapi)', lower):
        parsed["action"] = "scaffold_project"
    elif re.search(r'(?:create|make|start|bootstrap|init|scaffold)\s+(?:a\s+)?(?:new\s+)?project', lower):
        parsed["action"] = "create_project"

    # --- Other existing actions ---
    elif "rename project" in lower or "change project name" in lower:
        parsed["action"] = "rename_project"
    elif "edit project" in lower or "update project" in lower:
        parsed["action"] = "update_project"
    elif "delete project" in lower or "archive project" in lower or "remove project" in lower:
        parsed["action"] = "delete_project"
    elif re.search(r'(?:create|make|add)\s+(?:a\s+)?(?:new\s+)?workflow', lower):
        parsed["action"] = "create_workflow"
    elif re.search(r'(?:run|execute|start|trigger)\s+(?:the\s+)?workflow', lower):
        parsed["action"] = "run_workflow"

    # ── Extract stack / template type ─────────────────────────────────────
    from kortex.tools.templates import detect_stack
    detected_stack = detect_stack(command)
    if detected_stack:
        parsed["stack"] = detected_stack
        # If stack detected but action is still create_project, upgrade to scaffold
        if parsed["action"] == "create_project":
            parsed["action"] = "scaffold_project"

    # ── Extract project name ──────────────────────────────────────────────
    name_patterns = [
        r'project\s+(?:called|named)\s+["\']?([A-Za-z0-9_\- ]+)',
        r'(?:create|make|start|bootstrap|scaffold)\s+(?:a\s+)?(?:new\s+)?(?:\w+\s+)?project\s+(?:called\s+|named\s+)?["\']?([A-Za-z0-9_\- ]+)',
        r'(?:create|make|start|bootstrap|scaffold)\s+(?:a\s+)?(?:new\s+)?project\s+["\']?([A-Za-z0-9_\- ]+)',
        # "create website called X", "make a react app called X"
        r'(?:create|make|start)\s+(?:a\s+)?(?:new\s+)?(?:website|app|site|page)\s+(?:called\s+|named\s+)?["\']?([A-Za-z0-9_\- ]+)',
    ]
    if not parsed["project_name"]:
        for pattern in name_patterns:
            match = re.search(pattern, command, re.IGNORECASE)
            if match:
                name = match.group(1).strip().rstrip('.')
                noise = ('a', 'the', 'my', 'our', 'for', 'in', 'on', 'with', 'using',
                         'html', 'css', 'js', 'javascript', 'react', 'flask', 'node',
                         'python', 'fastapi', 'express', 'django', 'website', 'web')
                if name.lower() not in noise:
                    parsed["project_name"] = name
                    break

    # ── Extract file paths for conversion/rename ──────────────────────────
    if parsed["action"] == "convert_file":
        from kortex.tools.converters import detect_conversion
        conv = detect_conversion(command)
        if conv:
            parsed["source_path"] = conv.get("file_path")
            parsed["target_format"] = conv.get("target_ext")

    if parsed["action"] == "rename_file":
        rename_match = re.search(r'rename\s+(?:file\s+|folder\s+)?["\']?(.+?)["\']?\s+to\s+["\']?(.+?)["\']?$', command, re.IGNORECASE)
        if rename_match:
            parsed["source_path"] = rename_match.group(1).strip()
            parsed["new_name"] = rename_match.group(2).strip()

    if parsed["action"] == "open_folder":
        open_match = re.search(r'open\s+(?:the\s+)?(?:project|folder|directory|existing\s+project)?\s*["\']?(.+?)["\']?$', command, re.IGNORECASE)
        if open_match:
            parsed["path"] = open_match.group(1).strip()

    # ── Extract workflow name ─────────────────────────────────────────────
    wf_patterns = [
        r'workflow\s+(?:called|named)\s+["\']?([A-Za-z0-9_\- ]+)',
        r'(?:run|execute|start|trigger)\s+(?:the\s+)?(?:workflow\s+)?["\']?([A-Za-z0-9_\- ]+)\s*workflow',
        r'(?:run|execute|start|trigger)\s+(?:the\s+)?["\']?([A-Za-z0-9_\- ]+)\s*workflow',
    ]
    if not parsed["workflow_name"]:
        for pattern in wf_patterns:
            match = re.search(pattern, command, re.IGNORECASE)
            if match:
                parsed["workflow_name"] = match.group(1).strip()
                break

    if "path" in lower and "project" in lower and not parsed["path"]:
        match = re.search(r'path (?:to )?(?:project )?["\']?([^"\']+)["\']?', command)
        if match:
            parsed["path"] = match.group(1).strip()
    if "confirm" in lower or "approve" in lower:
        parsed["confirm"] = True

    return parsed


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
    # Default path: use the user's Documents folder if no explicit path provided
    if project.path and project.path.strip() and not project.path.startswith("/projects/"):
        base_path = project.path.strip().rstrip('/').rstrip('\\')
        # Append project name if the path doesn't already end with it
        safe_name = project.name.replace(' ', '-')
        if not base_path.lower().endswith(safe_name.lower()):
            project_path = f"{base_path}/{safe_name}"
        else:
            project_path = base_path
    else:
        docs_dir = Path.home() / "Documents" / project.name.replace(' ', '-')
        project_path = str(docs_dir)

    # ── Actually create the project folder on disk ──
    try:
        target_path = _to_host_path(project_path)
        target_path.mkdir(parents=True, exist_ok=True)

        # Scaffold basic files
        readme_path = target_path / "README.md"
        if not readme_path.exists():
            readme_path.write_text(
                f"# {project.name}\n\nThis project was created with Kortex.\n",
                encoding="utf-8",
            )

        kortex_cfg = target_path / ".kortex.json"
        if not kortex_cfg.exists():
            import json as _json
            from datetime import datetime as _dt
            kortex_cfg.write_text(
                _json.dumps(
                    {
                        "name": project.name,
                        "stack": (project.metadata or {}).get("stack", []),
                        "created_at": _dt.now().isoformat(),
                        "version": "0.1.0",
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
        logger.info(f"Created project folder at {target_path}")
    except Exception as e:
        logger.error(f"Could not create project folder at {project_path}: {e}")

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
    
    logger.info(f"Created project {created.name} with ID {created.id}")
    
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


@router.patch("/projects/{project_id}", response_model=ProjectResponse, tags=["Projects"])
@router.put("/projects/{project_id}", response_model=ProjectResponse, tags=["Projects"])
async def update_project(
    project_id: UUID,
    project: ProjectUpdate,
    db=Depends(get_db),
    undo_stack=Depends(get_undo_stack),
):
    """Update a project."""
    updates: dict[str, object] = {}
    if project.name is not None:
        updates["name"] = project.name
    if project.description is not None:
        updates["last_session_note"] = project.description
    if project.status is not None:
        updates["status"] = project.status.value
    if project.path is not None:
        updates["root_path"] = project.path
    if project.personality_id is not None:
        updates["personality_preset"] = str(project.personality_id)
    if project.metadata is not None:
        stack_value = project.metadata.get("stack") if isinstance(project.metadata, dict) else None
        if isinstance(stack_value, list):
            updates["stack"] = json.dumps(stack_value)

    if updates:
        updated = await crud.update_project(db, str(project_id), **updates)
    else:
        updated = await crud.get_project(db, str(project_id))

    if not updated:
        raise HTTPException(status_code=404, detail="Project not found")

    return {
        "id": updated.id,
        "name": updated.name,
        "description": updated.last_session_note,
        "path": updated.root_path,
        "status": updated.status,
        "personality_id": None,
        "metadata": {"stack": updated.stack},
        "created_at": updated.created_at,
        "updated_at": updated.last_active or updated.created_at,
    }


@router.post("/os/open", status_code=204, tags=["System"])
async def open_os_path(
    payload: OpenPath,
):
    resolved_path = Path(payload.path).expanduser()
    if not resolved_path.exists():
        raise HTTPException(status_code=404, detail="Path not found")

    try:
        if os.name == "nt":
            if resolved_path.is_dir():
                os.startfile(str(resolved_path))
            else:
                subprocess.run(["explorer", "/select," + str(resolved_path)], check=False)
        elif sys.platform == "darwin":
            subprocess.run(["open", str(resolved_path)], check=False)
        else:
            target = resolved_path if resolved_path.is_dir() else resolved_path.parent
            subprocess.run(["xdg-open", str(target)], check=False)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    return None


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


@router.post("/assistant/command", response_model=AssistantCommandResponse, tags=["Assistant"])
async def assistant_command(
    payload: AssistantCommandRequest,
    db=Depends(get_db),
    permission_engine=Depends(get_permission_engine),
    ollama_client=Depends(get_ollama_client),
):
    """Interpret and execute an assistant command."""
    parsed = await _parse_assistant_command(payload.command, ollama_client)
    action = parsed.get("action", "noop")
    project_id = parsed.get("project_id")
    workflow_id = parsed.get("workflow_id")
    project_name = parsed.get("project_name")
    workflow_name = parsed.get("workflow_name")
    path = parsed.get("path")
    description = parsed.get("description")
    steps = parsed.get("steps") or []
    confirm = parsed.get("confirm") or payload.confirm

    # Resolve project by id or name
    project = None
    if project_id:
        project = await crud.get_project(db, str(project_id))
    elif project_name:
        project = await _find_project_by_name(db, project_name)

    if action in ("create_project", "scaffold_project"):
        project_name = project_name or "new-project"
        stack = parsed.get("stack")

        # Auto-detect stack from user command if not already set
        if not stack:
            from kortex.tools.templates import detect_stack
            stack = detect_stack(payload.command)

        # Default path to Documents folder
        if path and not path.startswith("/projects/"):
            base_path = path.strip().rstrip('/').rstrip('\\')
            safe_name = project_name.replace(' ', '-').lower()
            if not base_path.lower().endswith(safe_name):
                project_path = f"{base_path}/{safe_name}"
            else:
                project_path = base_path
        else:
            docs_dir = Path.home() / "Documents" / project_name.replace(' ', '-').lower()
            project_path = str(docs_dir)

        # ── Actually create the project folder on disk ──
        try:
            target = _to_host_path(project_path)
            target.mkdir(parents=True, exist_ok=True)

            # Scaffold template files if stack is detected
            if stack:
                from kortex.tools.templates import scaffold_project
                scaffold_result = scaffold_project(str(target), stack, project_name)
                files_created = sum(1 for v in scaffold_result.values() if v)
                file_list = ", ".join(k for k, v in scaffold_result.items() if v)
                logger.info(f"Scaffolded {files_created} files for {stack}: {file_list}")
            else:
                # Minimal scaffolding (no stack detected)
                readme = target / "README.md"
                if not readme.exists():
                    readme.write_text(f"# {project_name}\n\nCreated with Kortex.\n", encoding="utf-8")
                cfg = target / ".kortex.json"
                if not cfg.exists():
                    cfg.write_text(json.dumps({"name": project_name, "created_at": datetime.now().isoformat(), "version": "0.1.0"}, indent=2), encoding="utf-8")
                files_created = 0
                file_list = ""

            logger.info(f"Assistant created project folder at {target}")
        except Exception as e:
            logger.error(f"Could not create project folder via assistant: {e}")
            files_created = 0
            file_list = ""

        created = await crud.create_project(
            db,
            name=project_name,
            root_path=project_path,
            stack=stack or json.dumps((parsed.get("metadata") or {}).get("stack", []))
            if not stack
            else stack,
            status="active",
            personality_preset="jarvis",
            last_session_note=description,
        )

        msg = f"Created project '{created.name}' at {project_path}."
        if stack and files_created:
            msg += f" Scaffolded {files_created} {stack} files: {file_list}"

        return AssistantCommandResponse(
            status="success",
            message=msg,
            action=action,
            project_id=UUID(str(created.id)),
            details={"path": created.root_path, "stack": stack, "files": file_list},
        )

    if action in ("update_project", "rename_project"):
        if not project:
            raise HTTPException(status_code=404, detail="Project not found for update")
        updates = {}
        if project_name and action == "rename_project":
            updates["name"] = project_name
        if project_name and action == "update_project":
            updates["name"] = project_name
        if description is not None:
            updates["last_session_note"] = description
        if path is not None:
            updates["root_path"] = path
        if updates:
            updated = await crud.update_project(db, str(project.id), **updates)
            return AssistantCommandResponse(
                status="success",
                message=f"Updated project '{updated.name}'.",
                action=action,
                project_id=UUID(str(updated.id)),
            )
        return AssistantCommandResponse(
            status="success",
            message=f"No project updates were needed for '{project.name}'.",
            action=action,
            project_id=UUID(str(project.id)),
        )

    if action == "delete_project":
        if not project:
            raise HTTPException(status_code=404, detail="Project not found for deletion")
        archived = await crud.archive_project(db, str(project.id))
        return AssistantCommandResponse(
            status="success",
            message=f"Archived project '{project.name}'.",
            action=action,
            project_id=UUID(str(project.id)),
        )

    if action == "create_workflow":
        if project:
            target_project_id = str(project.id)
        else:
            target_project_id = None
        workflow_name = workflow_name or description or "untitled workflow"
        if not steps:
            steps = [
                {
                    "id": "step-1",
                    "name": workflow_name,
                    "action": "note",
                    "params": {"message": description or "Auto generated workflow step."},
                }
            ]
        created = await crud.create_workflow(
            db,
            project_id=target_project_id,
            name=workflow_name,
            description=description,
            steps=steps,
            is_global=target_project_id is None,
            run_count=0,
        )
        return AssistantCommandResponse(
            status="success",
            message=f"Created workflow '{created.name}'.",
            action=action,
            project_id=UUID(str(created.project_id)) if created.project_id else None,
            workflow_id=UUID(str(created.id)),
        )

    if action == "run_workflow":
        if workflow_id:
            workflow = await crud.get_workflow(db, str(workflow_id))
        else:
            workflow = await _find_workflow_by_name(db, workflow_name or "", str(project.id) if project else None)
        if not workflow:
            raise HTTPException(status_code=404, detail="Workflow not found")
        allowed = await permission_engine.check_permission(
            "workflow_run",
            str(workflow.id),
            "execute",
        )
        if not allowed and not confirm:
            request_id = await permission_engine.request_permission(
                "workflow_run",
                str(workflow.id),
                "execute",
                f"Run workflow '{workflow.name}' on demand.",
                risk_level="medium",
            )
            return AssistantCommandResponse(
                status="approval_required",
                message=f"Workflow '{workflow.name}' requires approval before running.",
                action=action,
                project_id=UUID(str(workflow.project_id)) if workflow.project_id else None,
                workflow_id=UUID(str(workflow.id)),
                request_id=request_id,
            )
        if not allowed and confirm:
            raise HTTPException(status_code=403, detail="Workflow run approval required")
        await crud.update_workflow(db, str(workflow.id), run_count=(workflow.run_count or 0) + 1)
        return AssistantCommandResponse(
            status="success",
            message=f"Workflow '{workflow.name}' was triggered successfully.",
            action=action,
            project_id=UUID(str(workflow.project_id)) if workflow.project_id else None,
            workflow_id=UUID(str(workflow.id)),
        )

    # ── Convert file ─────────────────────────────────────────────────────
    if action == "convert_file":
        source_path = parsed.get("source_path")
        target_format = parsed.get("target_format")

        if not source_path or not target_format:
            # Try re-detecting from the original command
            from kortex.tools.converters import detect_conversion
            conv = detect_conversion(payload.command)
            if conv:
                source_path = conv.get("file_path") or source_path
                target_format = conv.get("target_ext") or target_format

        if not source_path:
            return AssistantCommandResponse(
                status="error",
                message="I need a file path to convert. Example: 'convert C:/docs/report.pdf to word'",
                action=action,
            )

        if not os.path.exists(source_path):
            return AssistantCommandResponse(
                status="error",
                message=f"File not found: {source_path}",
                action=action,
            )

        target_format = target_format or "docx"
        source_ext = Path(source_path).suffix.lower().lstrip(".")

        try:
            if source_ext == "pdf" and target_format in ("docx", "word", "doc"):
                from kortex.tools.converters import pdf_to_docx
                result = await pdf_to_docx({"input_path": source_path})
            elif source_ext in ("docx", "doc") and target_format == "pdf":
                from kortex.tools.converters import docx_to_pdf
                result = await docx_to_pdf({"input_path": source_path})
            else:
                return AssistantCommandResponse(
                    status="error",
                    message=f"Unsupported conversion: {source_ext} → {target_format}",
                    action=action,
                )

            if result.get("success"):
                return AssistantCommandResponse(
                    status="success",
                    message=f"Converted {source_ext.upper()} → {target_format.upper()} ({result.get('pages', 0)} pages). Output: {result['output_path']}",
                    action=action,
                    details={"output_path": result["output_path"], "pages": result.get("pages", 0)},
                )
            else:
                return AssistantCommandResponse(
                    status="error",
                    message=f"Conversion failed: {result.get('error', 'unknown')}",
                    action=action,
                )
        except Exception as e:
            return AssistantCommandResponse(
                status="error",
                message=f"Conversion error: {e}",
                action=action,
            )

    # ── Rename file ────────────────────────────────────────────────────────
    if action == "rename_file":
        source_path = parsed.get("source_path")
        new_name = parsed.get("new_name")

        if not source_path or not new_name:
            return AssistantCommandResponse(
                status="error",
                message="Usage: 'rename file <path> to <new_name>'",
                action=action,
            )

        try:
            from kortex.tools.converters import file_renamer
            result = await file_renamer({"path": source_path, "new_name": new_name})
            if result.get("success"):
                return AssistantCommandResponse(
                    status="success",
                    message=f"Renamed '{result['old_path']}' → '{result['new_path']}'",
                    action=action,
                    details={"old_path": result["old_path"], "new_path": result["new_path"]},
                )
            else:
                return AssistantCommandResponse(
                    status="error",
                    message=f"Rename failed: {result.get('error', 'unknown')}",
                    action=action,
                )
        except Exception as e:
            return AssistantCommandResponse(
                status="error",
                message=f"Rename error: {e}",
                action=action,
            )

    # ── Open folder ────────────────────────────────────────────────────────
    if action == "open_folder":
        folder_path = parsed.get("path")

        # Try to find project by name if path looks like a project name
        if folder_path and not os.path.exists(folder_path):
            p = await _find_project_by_name(db, folder_path)
            if p:
                folder_path = p.root_path

        if not folder_path or not os.path.exists(folder_path):
            return AssistantCommandResponse(
                status="error",
                message=f"Folder not found: {folder_path or 'no path provided'}",
                action=action,
            )

        try:
            resolved = Path(folder_path).resolve()
            if os.name == "nt":
                os.startfile(str(resolved))
            elif sys.platform == "darwin":
                subprocess.run(["open", str(resolved)], check=False)
            else:
                subprocess.run(["xdg-open", str(resolved)], check=False)

            return AssistantCommandResponse(
                status="success",
                message=f"Opened folder: {resolved}",
                action=action,
                details={"path": str(resolved)},
            )
        except Exception as e:
            return AssistantCommandResponse(
                status="error",
                message=f"Could not open folder: {e}",
                action=action,
            )

    # ── Generate plan ──────────────────────────────────────────────────────
    if action == "generate_plan":
        plan_topic = description or payload.command
        if ollama_client is not None:
            try:
                model = await get_best_model()
                response = await ollama_client.post(
                    "/api/chat",
                    json={
                        "model": model,
                        "messages": [
                            {"role": "system", "content": (
                                "You are KORTEX, a project planning assistant. "
                                "Create a detailed implementation plan with clear steps, "
                                "estimated timelines, and technical requirements. "
                                "Format as markdown."
                            )},
                            {"role": "user", "content": plan_topic},
                        ],
                        "stream": False,
                    },
                    timeout=60.0,
                )
                if response.status_code == 200:
                    plan = response.json().get("message", {}).get("content", "")
                    return AssistantCommandResponse(
                        status="success",
                        message=plan,
                        action=action,
                    )
            except Exception as e:
                logger.warning(f"Plan generation failed: {e}")

        return AssistantCommandResponse(
            status="error",
            message="Could not generate plan — AI service unavailable.",
            action=action,
        )

    # ── List files ─────────────────────────────────────────────────────────
    if action == "list_files":
        target_path = parsed.get("path")

        # Try to resolve project name to path
        if not target_path and project_name:
            p = await _find_project_by_name(db, project_name)
            if p:
                target_path = p.root_path

        if not target_path and project:
            target_path = project.root_path

        if not target_path:
            # Use first project as default
            projects = await crud.get_projects(db)
            if projects:
                target_path = projects[0].root_path

        if not target_path or not os.path.exists(target_path):
            return AssistantCommandResponse(
                status="error",
                message=f"Directory not found: {target_path or 'no path'}",
                action=action,
            )

        try:
            from kortex.tools.file_ops import directory_lister
            result = await directory_lister({"path": target_path, "recursive": False})
            entries = result.get("entries", [])
            file_list = "\n".join(
                f"{'📁' if e['is_dir'] else '📄'} {e['name']}" + (f" ({e['size']} bytes)" if not e['is_dir'] else "")
                for e in entries[:50]
            )
            return AssistantCommandResponse(
                status="success",
                message=f"Contents of {target_path}:\n\n{file_list}\n\n({result.get('count', 0)} items)",
                action=action,
                details={"path": target_path, "count": result.get("count", 0)},
            )
        except Exception as e:
            return AssistantCommandResponse(
                status="error",
                message=f"Could not list files: {e}",
                action=action,
            )

    return AssistantCommandResponse(
        status="noop",
        message="I couldn't interpret the command. Try things like:\n"
                "• 'create a website project called my-site with html, css, js'\n"
                "• 'convert report.pdf to word'\n"
                "• 'rename file old.txt to new.txt'\n"
                "• 'open project my-site'\n"
                "• 'give me an implementation plan for a todo app'\n"
                "• 'show files in my project'\n"
                "• 'create a workflow'\n",
        action="noop",
    )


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
    from kortex.features.workflow_engine import workflow_engine
    
    w = await crud.get_workflow(db, str(workflow_id))
    if not w:
        raise HTTPException(status_code=404, detail="Workflow not found")
    
    # Record start in DB
    run_record = await crud.WorkflowRunCRUD.start(db, str(workflow_id))
    
    try:
        # Execute
        result = await workflow_engine.run_workflow(str(workflow_id))
        
        # Mark as completed
        await crud.WorkflowRunCRUD.complete(db, run_record.id, results=result.get("results", {}))
        
        return {
            "run_id": UUID(run_record.id),
            "workflow_id": workflow_id,
            "status": "completed",
            "started_at": run_record.started_at,
            "completed_at": datetime.utcnow(),
            "current_step": None,
            "results": result.get("results", {}),
            "error": None,
        }
    except Exception as e:
        # Mark as failed
        await crud.WorkflowRunCRUD.fail(db, run_record.id, error=str(e))
        return {
            "run_id": UUID(run_record.id),
            "workflow_id": workflow_id,
            "status": "failed",
            "started_at": run_record.started_at,
            "completed_at": datetime.utcnow(),
            "current_step": None,
            "results": {},
            "error": str(e),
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
    options_raw = [opt.model_dump() for opt in decision.options]
    created = await crud.create_decision(
        db,
        project_id=str(project_id),
        title=decision.title,
        context=decision.context,
        alternatives_considered=json.dumps(options_raw),
        rationale=decision.description,
    )
    
    # Map back to response
    return {
        "id": created.id,
        "project_id": created.project_id,
        "title": created.title,
        "description": created.rationale,
        "context": created.context,
        "options": [{"id": opt["id"], "label": opt["label"], "description": opt.get("description"), "impact": opt.get("impact")} for opt in options_raw],
        "recommended_option": decision.recommended_option,
        "selected_option": None,
        "status": "pending",
        "decided_at": None,
        "decided_by": None,
        "rationale": None,
        "deadline": decision.deadline,
        "metadata": decision.metadata or {},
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
    updated = await crud.DecisionCRUD.make(
        db, 
        str(decision_id),
        selected_option=decision_input.selected_option,
        rationale=decision_input.rationale,
        decided_by=decision_input.decided_by or "user"
    )
    
    if not updated:
        raise HTTPException(status_code=404, detail="Decision not found")

    options_raw = []
    try:
        options_raw = json.loads(updated.alternatives_considered or "[]")
    except:
        pass

    return {
        "id": updated.id,
        "project_id": updated.project_id,
        "title": updated.title,
        "description": updated.rationale,
        "context": updated.context,
        "options": options_raw,
        "recommended_option": None,
        "selected_option": updated.selected_option,
        "status": "approved" if updated.selected_option else "pending",
        "decided_at": updated.decided_at,
        "decided_by": updated.decided_by,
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
    if approval.approved:
        granted = await permission_engine.approve(str(approval.request_id), scope=approval.scope or "once")
    else:
        granted = await permission_engine.deny(str(approval.request_id))

    if not granted:
        raise HTTPException(status_code=404, detail="Permission request not found")

    return {
        "request_id": approval.request_id,
        "approved": approval.approved,
        "scope": approval.scope or "once",
        "approved_at": datetime.utcnow(),
        "approved_by": "user",
    }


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
# Chat & Conversations
# ============================================================================

@router.get("/chat/history", response_model=ChatHistoryResponse, tags=["Chat"])
async def get_chat_history(
    project_id: Optional[UUID] = None,
    limit: int = 50,
    db=Depends(get_db),
):
    """Retrieve chat history, optionally for a specific project."""
    messages = await crud.ChatMessageCRUD.get_history(db, str(project_id) if project_id else None, limit)
    return {
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "project_id": m.project_id,
                "timestamp": m.timestamp,
            }
            for m in messages
        ],
        "count": len(messages),
    }


@router.post("/chat", response_model=ChatMessageResponse, tags=["Chat"])
async def send_chat_message(
    payload: ChatMessageCreate,
    db=Depends(get_db),
    ollama_client=Depends(get_ollama_client),
    permission_engine=Depends(get_permission_engine),
):
    """Send a message to the assistant and get a response (Action or Chat)."""
    # 1. Save user message
    user_msg = await crud.ChatMessageCRUD.add_message(
        db, role="user", content=payload.content, project_id=str(payload.project_id) if payload.project_id else None
    )
    
    # 2. Try to interpret as an ACTION first (Smart Chat)
    try:
        # Local import for context
        from .schemas import AssistantCommandRequest

        cmd_result = await assistant_command(
            AssistantCommandRequest(command=payload.content, project_id=payload.project_id, confirm=True),
            db=db,
            permission_engine=permission_engine,
            ollama_client=ollama_client,
        )

        if cmd_result.status != "noop":
            # Action was performed!
            ai_content = f"[ACTION: {cmd_result.action}] {cmd_result.message}"
            ai_msg = await crud.ChatMessageCRUD.add_message(
                db, role="assistant", content=ai_content, project_id=str(payload.project_id) if payload.project_id else None
            )
            return {
                "id": ai_msg.id,
                "role": "assistant",
                "content": ai_msg.content,
                "project_id": ai_msg.project_id,
                "timestamp": ai_msg.timestamp,
            }
    except Exception as e:
        logger.warning(f"Smart action lookup failed: {e}")

    # 3. Fallback to normal CONVERSATION
    try:
        model = await get_best_model()
        logger.info(f"Using AI model: {model}")
        system_prompt = "You are KORTEX, a powerful agentic AI assistant. You help users manage projects, code, and automate workflows."
        
        response = await ollama_client.post(
            "/api/chat",
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": payload.content},
                ],
                "stream": False,
            },
            timeout=30.0
        )
        
        if response.status_code == 200:
            ai_content = response.json().get("message", {}).get("content", "I encountered an error processing your request.")
        else:
            error_detail = response.text
            ai_content = f"Error from AI service ({response.status_code}): {error_detail or 'No detail provided.'} (Model: {model})"
            logger.error(f"Ollama error {response.status_code}: {error_detail}")
    except Exception as e:
        ai_content = f"Could not connect to AI service: {str(e)}"
        logger.exception("AI connection failure")

    # 4. Save AI message
    ai_msg = await crud.ChatMessageCRUD.add_message(
        db, role="assistant", content=ai_content, project_id=str(payload.project_id) if payload.project_id else None
    )
    
    return {
        "id": ai_msg.id,
        "role": "assistant",
        "content": ai_msg.content,
        "project_id": ai_msg.project_id,
        "timestamp": ai_msg.timestamp,
    }


@router.delete("/chat/history", status_code=204, tags=["Chat"])
async def clear_chat_history(
    project_id: Optional[UUID] = None,
    db=Depends(get_db),
):
    """Clear chat history."""
    await crud.ChatMessageCRUD.clear_history(db, str(project_id) if project_id else None)
    return None
