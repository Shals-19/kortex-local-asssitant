import asyncio
import json
from pathlib import Path
from typing import Any

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import SessionLocal, get_session
from app.models import CognitionReport, FileRecord, Message, Personality, Project, ProjectSettings, Task, Workflow, now
from app.schemas import (
    ChatResponse,
    CognitionReportOut,
    FileOut,
    MessageCreate,
    MessageOut,
    PersonalityCreate,
    PersonalityOut,
    PersonalityUpdate,
    PreviewRequest,
    PreviewResponse,
    ProjectCreate,
    ProjectOut,
    ProjectSettingsOut,
    ProjectSettingsUpdate,
    ProjectUpdate,
    TaskCreate,
    TaskOut,
    TaskUpdate,
    WorkflowCreate,
    WorkflowOut,
    WorkflowRunRequest,
    WorkflowUpdate,
)
from app.services.ai import ai_service
from app.services.audit import audit
from app.services.chroma import chroma_service
from app.services.files import chunk_text, extract_text
from app.services.util import dumps, loads, new_id, rough_tokens

router = APIRouter(prefix="/api/v1")
settings = get_settings()


async def require_project(session: AsyncSession, project_id: str) -> Project:
    project = await session.get(Project, project_id)
    if project is None or project.status == "deleted":
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def personality_out(row: Personality) -> PersonalityOut:
    return PersonalityOut(
        id=row.id,
        name=row.name,
        system_prompt=row.system_prompt,
        verbosity=row.verbosity,
        response_format=row.response_format,
        tone_tags=loads(row.tone_tags, []),
        is_default=row.is_default,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def project_out(session: AsyncSession, row: Project) -> ProjectOut:
    file_count = await session.scalar(select(func.count(FileRecord.id)).where(FileRecord.project_id == row.id))
    workflow_count = await session.scalar(select(func.count(Workflow.id)).where(Workflow.project_id == row.id, Workflow.status == "active"))
    task_count = await session.scalar(select(func.count(Task.id)).where(Task.project_id == row.id, Task.status != "resolved"))
    return ProjectOut(
        id=row.id,
        name=row.name,
        description=row.description,
        status=row.status,
        brain=loads(row.brain, {}),
        personality_id=row.personality_id,
        created_at=row.created_at,
        updated_at=row.updated_at,
        file_count=file_count or 0,
        workflow_count=workflow_count or 0,
        task_count=task_count or 0,
    )


def message_out(row: Message) -> MessageOut:
    return MessageOut(
        id=row.id,
        project_id=row.project_id,
        role=row.role,
        content=row.content,
        source=row.source,
        token_count=row.token_count,
        metadata=loads(row.metadata_json, {}),
        created_at=row.created_at,
    )


def workflow_out(row: Workflow) -> WorkflowOut:
    return WorkflowOut(
        id=row.id,
        project_id=row.project_id,
        name=row.name,
        description=row.description,
        version=row.version,
        commands=loads(row.commands, []),
        status=row.status,
        run_count=row.run_count,
        last_run=row.last_run,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def project_context(session: AsyncSession, project: Project) -> str:
    tasks = (await session.scalars(select(Task).where(Task.project_id == project.id).order_by(Task.created_at.desc()).limit(10))).all()
    files = (await session.scalars(select(FileRecord).where(FileRecord.project_id == project.id).order_by(FileRecord.created_at.desc()).limit(20))).all()
    workflows = (await session.scalars(select(Workflow).where(Workflow.project_id == project.id, Workflow.status == "active").limit(10))).all()
    return "\n".join(
        [
            f"Project: {project.name}",
            f"Description: {project.description}",
            f"Memory: {project.brain}",
            "Files: " + ", ".join(file.filename for file in files) if files else "Files: none",
            "Tasks: " + "; ".join(f"{task.title} [{task.status}/{task.priority}]" for task in tasks) if tasks else "Tasks: none",
            "Workflows: " + "; ".join(workflow.name for workflow in workflows) if workflows else "Workflows: none",
        ]
    )


async def recent_history(session: AsyncSession, project_id: str) -> str:
    rows = (
        await session.scalars(select(Message).where(Message.project_id == project_id).order_by(Message.created_at.desc()).limit(20))
    ).all()
    ordered = list(reversed(rows))
    return "\n".join(f"{row.role}: {row.content}" for row in ordered)


async def perform_chat(session: AsyncSession, project: Project, request: MessageCreate) -> ChatResponse:
    user = Message(
        id=new_id(),
        project_id=project.id,
        role="user",
        content=request.content,
        source=request.source,
        token_count=rough_tokens(request.content),
    )
    session.add(user)

    personality = await session.get(Personality, project.personality_id) if project.personality_id else None
    system_prompt = personality.system_prompt if personality else "You are KORTEX, a local-first AI developer assistant."
    query_embedding = await ai_service.embed(request.content)
    chunks = await chroma_service.query(project.id, request.content, query_embedding, top_k=16)
    retrieved = "\n\n".join(f"Source: {chunk.source}\n{chunk.text}" for chunk in chunks)
    context = await project_context(session, project)
    history = await recent_history(session, project.id)
    answer = await ai_service.chat(system_prompt, context, retrieved, history, request.content)
    metadata = {"sources": [chunk.source for chunk in chunks]}
    assistant = Message(
        id=new_id(),
        project_id=project.id,
        role="assistant",
        content=answer,
        source="text",
        token_count=rough_tokens(answer),
        metadata_json=dumps(metadata),
    )
    session.add(assistant)
    project.updated_at = now()
    await audit(session, "chat.message", 1, project.id, {"source": request.source})
    await session.commit()
    return ChatResponse(message=message_out(assistant), sources=metadata["sources"])


@router.get("/health")
async def health() -> dict[str, Any]:
    ollama = False
    voice = False
    try:
        async with httpx.AsyncClient(timeout=2) as client:
            ollama = (await client.get(f"{settings.ollama_base_url}/api/tags")).is_success
    except Exception:
        pass
    try:
        async with httpx.AsyncClient(timeout=2) as client:
            voice = (await client.get(f"{settings.voice_service_url}/health")).is_success
    except Exception:
        pass
    return {"status": "ok", "database": True, "ollama": ollama, "voice": voice}


@router.get("/models")
async def models() -> dict[str, Any]:
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.get(f"{settings.ollama_base_url}/api/tags")
            response.raise_for_status()
            return response.json()
    except Exception:
        return {"models": [], "offline": True}


@router.get("/personalities", response_model=list[PersonalityOut])
async def list_personalities(session: AsyncSession = Depends(get_session)) -> list[PersonalityOut]:
    rows = (await session.scalars(select(Personality).order_by(Personality.name))).all()
    return [personality_out(row) for row in rows]


@router.post("/personalities", response_model=PersonalityOut, status_code=201)
async def create_personality(payload: PersonalityCreate, session: AsyncSession = Depends(get_session)) -> PersonalityOut:
    row = Personality(
        id=new_id(),
        name=payload.name,
        system_prompt=payload.system_prompt,
        verbosity=payload.verbosity,
        response_format=payload.response_format,
        tone_tags=dumps(payload.tone_tags),
    )
    session.add(row)
    await audit(session, "personality.create", 2, payload={"name": payload.name})
    await session.commit()
    return personality_out(row)


@router.patch("/personalities/{personality_id}", response_model=PersonalityOut)
async def update_personality(personality_id: str, payload: PersonalityUpdate, session: AsyncSession = Depends(get_session)) -> PersonalityOut:
    row = await session.get(Personality, personality_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Personality not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, "tone_tags" if field == "tone_tags" else field, dumps(value) if field == "tone_tags" else value)
    row.updated_at = now()
    await audit(session, "personality.update", 2, payload={"id": personality_id})
    await session.commit()
    return personality_out(row)


@router.delete("/personalities/{personality_id}", status_code=204)
async def delete_personality(personality_id: str, session: AsyncSession = Depends(get_session)) -> Response:
    row = await session.get(Personality, personality_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Personality not found")
    if row.is_default:
        raise HTTPException(status_code=400, detail="Default personalities are editable but cannot be deleted")
    await session.delete(row)
    await audit(session, "personality.delete", 3, payload={"id": personality_id})
    await session.commit()
    return Response(status_code=204)


@router.post("/personalities/preview", response_model=PreviewResponse)
async def preview_personality(payload: PreviewRequest) -> PreviewResponse:
    prompt = f"Tone tags: {payload.tone_tags}\nVerbosity: {payload.verbosity}\nFormat: {payload.response_format}\nSample: {payload.sample_prompt}"
    return PreviewResponse(response=await ai_service.generate(prompt, payload.system_prompt, temperature=0.4))


@router.get("/projects", response_model=list[ProjectOut])
async def list_projects(status: str | None = None, session: AsyncSession = Depends(get_session)) -> list[ProjectOut]:
    query = select(Project).order_by(Project.created_at.desc())
    if status:
        query = query.where(Project.status == status)
    rows = (await session.scalars(query)).all()
    return [await project_out(session, row) for row in rows]


@router.post("/projects", response_model=ProjectOut, status_code=201)
async def create_project(payload: ProjectCreate, session: AsyncSession = Depends(get_session)) -> ProjectOut:
    personality_id = payload.personality_id
    if not personality_id:
        personality_id = await session.scalar(select(Personality.id).where(Personality.name == "FRIDAY"))
    row = Project(id=new_id(), name=payload.name, description=payload.description, personality_id=personality_id, brain=dumps({"notes": []}))
    session.add(row)
    session.add(ProjectSettings(id=new_id(), project_id=row.id))
    await chroma_service.ensure_project_collection(row.id)
    await audit(session, "project.create", 2, row.id, {"name": row.name})
    await session.commit()
    return await project_out(session, row)


@router.get("/projects/{project_id}", response_model=ProjectOut)
async def get_project(project_id: str, session: AsyncSession = Depends(get_session)) -> ProjectOut:
    return await project_out(session, await require_project(session, project_id))


@router.patch("/projects/{project_id}", response_model=ProjectOut)
async def update_project(project_id: str, payload: ProjectUpdate, session: AsyncSession = Depends(get_session)) -> ProjectOut:
    row = await require_project(session, project_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    row.updated_at = now()
    await audit(session, "project.update", 2, project_id, payload.model_dump(exclude_unset=True))
    await session.commit()
    return await project_out(session, row)


@router.delete("/projects/{project_id}", response_model=ProjectOut)
async def archive_project(project_id: str, session: AsyncSession = Depends(get_session)) -> ProjectOut:
    row = await require_project(session, project_id)
    row.status = "archived"
    row.updated_at = now()
    await audit(session, "project.archive", 3, project_id)
    await session.commit()
    return await project_out(session, row)


@router.get("/projects/{project_id}/messages", response_model=list[MessageOut])
async def list_messages(project_id: str, session: AsyncSession = Depends(get_session)) -> list[MessageOut]:
    await require_project(session, project_id)
    rows = (await session.scalars(select(Message).where(Message.project_id == project_id).order_by(Message.created_at))).all()
    return [message_out(row) for row in rows]


@router.post("/projects/{project_id}/chat", response_model=ChatResponse)
async def chat(project_id: str, payload: MessageCreate, session: AsyncSession = Depends(get_session)) -> ChatResponse:
    return await perform_chat(session, await require_project(session, project_id), payload)


@router.delete("/projects/{project_id}/messages", status_code=204)
async def clear_messages(project_id: str, session: AsyncSession = Depends(get_session)) -> Response:
    await require_project(session, project_id)
    rows = (await session.scalars(select(Message).where(Message.project_id == project_id))).all()
    for row in rows:
        await session.delete(row)
    await audit(session, "messages.clear", 2, project_id, {"count": len(rows)})
    await session.commit()
    return Response(status_code=204)


async def index_file(project_id: str, file_id: str, path: str) -> None:
    async with SessionLocal() as session:
        record = await session.get(FileRecord, file_id)
        if record is None:
            return
        text = extract_text(Path(path))
        chunks = chunk_text(text)
        embeddings = await ai_service.embed_many(chunks)
        await chroma_service.upsert_chunks(project_id, file_id, record.filename, chunks, embeddings)
        record.chunk_count = len(chunks)
        record.indexed = True
        await audit(session, "file.index", 2, project_id, {"file_id": file_id, "chunks": len(chunks)})
        await session.commit()


@router.post("/projects/{project_id}/files", response_model=FileOut, status_code=202)
async def upload_file(
    project_id: str,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_session),
) -> FileOut:
    await require_project(session, project_id)
    data = await file.read()
    max_bytes = settings.max_file_size_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_file_size_mb} MB")
    safe_name = Path(file.filename or "upload.txt").name
    project_dir = settings.uploads_dir / project_id
    project_dir.mkdir(parents=True, exist_ok=True)
    path = project_dir / safe_name
    path.write_bytes(data)
    row = FileRecord(
        id=new_id(),
        project_id=project_id,
        filename=safe_name,
        file_type=Path(safe_name).suffix.lower(),
        file_size=len(data),
        storage_path=str(path),
    )
    session.add(row)
    await audit(session, "file.upload", 2, project_id, {"filename": safe_name})
    await session.commit()
    background_tasks.add_task(index_file, project_id, row.id, str(path))
    return row


@router.get("/projects/{project_id}/files", response_model=list[FileOut])
async def list_files(project_id: str, session: AsyncSession = Depends(get_session)) -> list[FileOut]:
    await require_project(session, project_id)
    rows = (await session.scalars(select(FileRecord).where(FileRecord.project_id == project_id).order_by(FileRecord.created_at.desc()))).all()
    return list(rows)


@router.delete("/projects/{project_id}/files/{file_id}", status_code=204)
async def delete_file(project_id: str, file_id: str, session: AsyncSession = Depends(get_session)) -> Response:
    await require_project(session, project_id)
    row = await session.get(FileRecord, file_id)
    if row is None or row.project_id != project_id:
        raise HTTPException(status_code=404, detail="File not found")
    await session.delete(row)
    await audit(session, "file.delete", 3, project_id, {"file_id": file_id})
    await session.commit()
    return Response(status_code=204)


@router.post("/projects/{project_id}/query", response_model=ChatResponse)
async def rag_query(project_id: str, payload: MessageCreate, session: AsyncSession = Depends(get_session)) -> ChatResponse:
    return await perform_chat(session, await require_project(session, project_id), payload)


@router.get("/projects/{project_id}/tasks", response_model=list[TaskOut])
async def list_tasks(project_id: str, session: AsyncSession = Depends(get_session)) -> list[TaskOut]:
    await require_project(session, project_id)
    return list((await session.scalars(select(Task).where(Task.project_id == project_id).order_by(Task.created_at.desc()))).all())


@router.post("/projects/{project_id}/tasks", response_model=TaskOut, status_code=201)
async def create_task(project_id: str, payload: TaskCreate, session: AsyncSession = Depends(get_session)) -> Task:
    await require_project(session, project_id)
    row = Task(id=new_id(), project_id=project_id, title=payload.title, description=payload.description, priority=payload.priority)
    session.add(row)
    await audit(session, "task.create", 2, project_id, payload.model_dump())
    await session.commit()
    return row


@router.patch("/projects/{project_id}/tasks/{task_id}", response_model=TaskOut)
async def update_task(project_id: str, task_id: str, payload: TaskUpdate, session: AsyncSession = Depends(get_session)) -> Task:
    await require_project(session, project_id)
    row = await session.get(Task, task_id)
    if row is None or row.project_id != project_id:
        raise HTTPException(status_code=404, detail="Task not found")
    before = {"status": row.status, "title": row.title, "priority": row.priority}
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    row.updated_at = now()
    await audit(session, "task.update", 2, project_id, {"before": before, "after": payload.model_dump(exclude_unset=True)})
    await session.commit()
    return row


@router.get("/projects/{project_id}/workflows", response_model=list[WorkflowOut])
async def list_workflows(project_id: str, session: AsyncSession = Depends(get_session)) -> list[WorkflowOut]:
    await require_project(session, project_id)
    rows = (await session.scalars(select(Workflow).where(Workflow.project_id == project_id).order_by(Workflow.created_at.desc()))).all()
    return [workflow_out(row) for row in rows]


@router.post("/projects/{project_id}/workflows", response_model=WorkflowOut, status_code=201)
async def generate_workflow(project_id: str, payload: WorkflowCreate, session: AsyncSession = Depends(get_session)) -> WorkflowOut:
    project = await require_project(session, project_id)
    data = await ai_service.workflow(await project_context(session, project), payload.instruction)
    row = Workflow(
        id=new_id(),
        project_id=project_id,
        name=data.get("name", "Generated workflow"),
        description=data.get("description", payload.instruction),
        commands=dumps(data.get("commands", [])),
    )
    session.add(row)
    await audit(session, "workflow.generate", 2, project_id, {"instruction": payload.instruction})
    await session.commit()
    return workflow_out(row)


@router.patch("/projects/{project_id}/workflows/{workflow_id}", response_model=WorkflowOut)
async def update_workflow(project_id: str, workflow_id: str, payload: WorkflowUpdate, session: AsyncSession = Depends(get_session)) -> WorkflowOut:
    await require_project(session, project_id)
    row = await session.get(Workflow, workflow_id)
    if row is None or row.project_id != project_id:
        raise HTTPException(status_code=404, detail="Workflow not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, "commands" if field == "commands" else field, dumps(value) if field == "commands" else value)
    row.version += 1
    row.updated_at = now()
    await audit(session, "workflow.update", 2, project_id, {"workflow_id": workflow_id})
    await session.commit()
    return workflow_out(row)


@router.delete("/projects/{project_id}/workflows/{workflow_id}", response_model=WorkflowOut)
async def archive_workflow(project_id: str, workflow_id: str, session: AsyncSession = Depends(get_session)) -> WorkflowOut:
    await require_project(session, project_id)
    row = await session.get(Workflow, workflow_id)
    if row is None or row.project_id != project_id:
        raise HTTPException(status_code=404, detail="Workflow not found")
    row.status = "archived"
    row.updated_at = now()
    await audit(session, "workflow.archive", 2, project_id, {"workflow_id": workflow_id})
    await session.commit()
    return workflow_out(row)


@router.post("/projects/{project_id}/workflows/{workflow_id}/run")
async def run_workflow(project_id: str, workflow_id: str, payload: WorkflowRunRequest, session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    await require_project(session, project_id)
    row = await session.get(Workflow, workflow_id)
    if row is None or row.project_id != project_id:
        raise HTTPException(status_code=404, detail="Workflow not found")
    commands = loads(row.commands, [])
    if payload.dry_run:
        return {"dry_run": True, "commands": commands}
    if not payload.confirmed:
        raise HTTPException(status_code=409, detail="Tier 3 confirmation required")
    results = []
    for command in commands:
        cmd_str = command.get("cmd", command.get("command", ""))
        on_fail = command.get("on_fail", "abort")
        process = await asyncio.create_subprocess_shell(
            cmd_str,
            cwd=".",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        output, _ = await process.communicate()
        results.append({"step": command.get("step", 0), "cmd": cmd_str, "exit_code": process.returncode, "output": output.decode(errors="ignore")[-4000:]})
        if process.returncode != 0 and on_fail == "abort":
            break
    row.run_count += 1
    row.last_run = now()
    await audit(session, "workflow.run", 3, project_id, {"workflow_id": workflow_id})
    await session.commit()
    return {"dry_run": False, "results": results}


@router.get("/projects/{project_id}/cognition", response_model=CognitionReportOut | None)
async def latest_cognition(project_id: str, session: AsyncSession = Depends(get_session)) -> CognitionReportOut | None:
    await require_project(session, project_id)
    row = await session.scalar(
        select(CognitionReport).where(CognitionReport.project_id == project_id).order_by(CognitionReport.created_at.desc()).limit(1)
    )
    if row is None:
        return None
    return CognitionReportOut(id=row.id, project_id=project_id, report=loads(row.report_json, {}), created_at=row.created_at)


@router.post("/projects/{project_id}/cognition", response_model=CognitionReportOut, status_code=201)
async def create_cognition(project_id: str, session: AsyncSession = Depends(get_session)) -> CognitionReportOut:
    project = await require_project(session, project_id)
    report = await ai_service.cognition(await project_context(session, project))
    row = CognitionReport(id=new_id(), project_id=project_id, report_json=dumps(report))
    session.add(row)
    await audit(session, "cognition.create", 2, project_id)
    await session.commit()
    return CognitionReportOut(id=row.id, project_id=project_id, report=report, created_at=row.created_at)


@router.get("/projects/{project_id}/settings", response_model=ProjectSettingsOut)
async def get_project_settings(project_id: str, session: AsyncSession = Depends(get_session)) -> ProjectSettings:
    await require_project(session, project_id)
    row = await session.scalar(select(ProjectSettings).where(ProjectSettings.project_id == project_id))
    if row is None:
        row = ProjectSettings(id=new_id(), project_id=project_id)
        session.add(row)
        await session.commit()
    return row


@router.patch("/projects/{project_id}/settings", response_model=ProjectSettingsOut)
async def update_project_settings(project_id: str, payload: ProjectSettingsUpdate, session: AsyncSession = Depends(get_session)) -> ProjectSettings:
    await require_project(session, project_id)
    row = await session.scalar(select(ProjectSettings).where(ProjectSettings.project_id == project_id))
    if row is None:
        row = ProjectSettings(id=new_id(), project_id=project_id)
        session.add(row)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    row.updated_at = now()
    await audit(session, "settings.update", 2, project_id, payload.model_dump(exclude_unset=True))
    await session.commit()
    return row


@router.post("/projects/{project_id}/voice/stt")
async def stt(project_id: str, audio: UploadFile = File(...), session: AsyncSession = Depends(get_session)) -> dict[str, str]:
    await require_project(session, project_id)
    try:
        data = await audio.read()
        files = {"audio": (audio.filename or "audio.wav", data, audio.content_type or "audio/wav")}
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(f"{settings.voice_service_url}/stt", files=files)
            response.raise_for_status()
            return response.json()
    except Exception:
        return {"transcript": ""}


@router.post("/projects/{project_id}/voice/tts")
async def tts(project_id: str, payload: dict[str, str], session: AsyncSession = Depends(get_session)) -> Response:
    await require_project(session, project_id)
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(f"{settings.voice_service_url}/tts", json=payload)
            response.raise_for_status()
            return Response(content=response.content, media_type=response.headers.get("content-type", "audio/wav"))
    except Exception:
        return Response(content=b"", media_type="audio/wav")


@router.get("/voice/voices")
async def voices() -> dict[str, Any]:
    return {"voices": ["af_heart", "af_bella", "am_adam", "bf_emma"]}


@router.websocket("/projects/{project_id}/ws")
async def project_ws(websocket: WebSocket, project_id: str) -> None:
    await websocket.accept()
    try:
        while True:
            payload = json.loads(await websocket.receive_text())
            if payload.get("type") != "chat":
                continue
            async with SessionLocal() as session:
                project = await require_project(session, project_id)
                response = await perform_chat(
                    session,
                    project,
                    MessageCreate(content=payload.get("content", ""), source=payload.get("source", "text")),
                )
            await websocket.send_json({"type": "chunk", "content": response.message.content, "done": False})
            await websocket.send_json({"type": "done", "sources": response.sources, "tokens_used": response.message.token_count, "done": True})
    except WebSocketDisconnect:
        return
