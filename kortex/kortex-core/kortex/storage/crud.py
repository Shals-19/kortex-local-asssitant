"""
KORTEX CRUD Operations
Respects ON DELETE RESTRICT constraints - manual dependency resolution required.
"""

import json
from datetime import datetime, date
from typing import Optional, List, TypeVar, Generic, Type, Any

from sqlalchemy import select, update, delete, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError

from .models import (
    Base,
    Project,
    Problem,
    Workflow,
    WorkflowRun,
    Decision,
    Task,
    Document,
    UndoOperation,
    AuditLog,
    Personality,
    ChatMessage,
)


class RestrictDeleteError(Exception):
    """Raised when deletion is blocked by RESTRICT foreign key constraint."""
    
    def __init__(self, table: str, record_id: str, blocking_table: str, blocking_count: int):
        self.table = table
        self.record_id = record_id
        self.blocking_table = blocking_table
        self.blocking_count = blocking_count
        super().__init__(
            f"Cannot delete {table} '{record_id}': {blocking_count} {blocking_table} "
            f"record(s) reference it. Resolve dependencies first."
        )


ModelT = TypeVar("ModelT", bound=Base)


class BaseCRUD(Generic[ModelT]):
    """Base CRUD operations for all models."""
    
    model: Type[ModelT]
    
    @classmethod
    async def get(cls, session: AsyncSession, id: str) -> Optional[ModelT]:
        """Get a record by ID."""
        result = await session.execute(
            select(cls.model).where(cls.model.id == id)
        )
        return result.scalar_one_or_none()
    
    @classmethod
    async def get_all(
        cls,
        session: AsyncSession,
        limit: int = 100,
        offset: int = 0,
    ) -> List[ModelT]:
        """Get all records with pagination."""
        result = await session.execute(
            select(cls.model).limit(limit).offset(offset)
        )
        return list(result.scalars().all())
    
    @classmethod
    async def create(cls, session: AsyncSession, **kwargs) -> ModelT:
        """Create a new record."""
        instance = cls.model(**kwargs)
        session.add(instance)
        await session.flush()
        return instance
    
    @classmethod
    async def update(
        cls,
        session: AsyncSession,
        id: str,
        **kwargs,
    ) -> Optional[ModelT]:
        """Update a record by ID."""
        instance = await cls.get(session, id)
        if instance is None:
            return None
        
        for key, value in kwargs.items():
            if hasattr(instance, key):
                setattr(instance, key, value)
        
        await session.flush()
        return instance
    
    @classmethod
    async def delete(cls, session: AsyncSession, id: str) -> bool:
        """
        Delete a record by ID.
        Raises RestrictDeleteError if blocked by foreign key constraints.
        """
        instance = await cls.get(session, id)
        if instance is None:
            return False
        
        try:
            await session.delete(instance)
            await session.flush()
            return True
        except IntegrityError as e:
            await session.rollback()
            if "FOREIGN KEY constraint failed" in str(e):
                raise RestrictDeleteError(
                    table=cls.model.__tablename__,
                    record_id=id,
                    blocking_table="dependent records",
                    blocking_count=1,
                )
            raise


class ProjectCRUD(BaseCRUD[Project]):
    """CRUD operations for Projects."""
    
    model = Project
    
    @classmethod
    async def get_by_path(cls, session: AsyncSession, root_path: str) -> Optional[Project]:
        """Get a project by its root path."""
        result = await session.execute(
            select(Project).where(Project.root_path == root_path)
        )
        return result.scalar_one_or_none()
    
    @classmethod
    async def get_active(cls, session: AsyncSession) -> List[Project]:
        """Get all active projects."""
        result = await session.execute(
            select(Project)
            .where(Project.status == "active")
            .order_by(Project.last_active.desc())
        )
        return list(result.scalars().all())
    
    @classmethod
    async def archive(cls, session: AsyncSession, id: str) -> Optional[Project]:
        """Archive a project."""
        return await cls.update(session, id, status="archived")
    
    @classmethod
    async def delete(cls, session: AsyncSession, id: str) -> bool:
        """
        Delete a project. Will fail if it has any dependent records.
        Check dependencies first with get_dependency_counts().
        """
        # Check for dependencies before attempting delete
        deps = await cls.get_dependency_counts(session, id)
        total_deps = sum(deps.values())
        
        if total_deps > 0:
            # Find the first non-zero dependency
            for table, count in deps.items():
                if count > 0:
                    raise RestrictDeleteError(
                        table="projects",
                        record_id=id,
                        blocking_table=table,
                        blocking_count=count,
                    )
        
        return await super().delete(session, id)
    
    @classmethod
    async def get_dependency_counts(
        cls,
        session: AsyncSession,
        id: str,
    ) -> dict[str, int]:
        """Get counts of all records depending on this project."""
        counts = {}
        
        for model, name in [
            (Problem, "problems"),
            (Workflow, "workflows"),
            (Decision, "decisions"),
            (Task, "tasks"),
            (Document, "documents"),
        ]:
            result = await session.execute(
                select(func.count()).select_from(model).where(model.project_id == id)
            )
            counts[name] = result.scalar() or 0
        
        return counts


class ProblemCRUD(BaseCRUD[Problem]):
    """CRUD operations for Problems."""
    
    model = Problem
    
    @classmethod
    async def get_by_project(
        cls,
        session: AsyncSession,
        project_id: str,
        status: Optional[str] = None,
    ) -> List[Problem]:
        """Get problems for a project, optionally filtered by status."""
        query = select(Problem).where(Problem.project_id == project_id)
        if status:
            query = query.where(Problem.status == status)
        query = query.order_by(Problem.priority, Problem.created_at.desc())
        
        result = await session.execute(query)
        return list(result.scalars().all())
    
    @classmethod
    async def get_open_by_priority(
        cls,
        session: AsyncSession,
        project_id: str,
    ) -> dict[str, List[Problem]]:
        """Get open problems grouped by priority."""
        problems = await cls.get_by_project(session, project_id, status="open")
        return {
            "P1": [p for p in problems if p.priority == "P1"],
            "P2": [p for p in problems if p.priority == "P2"],
            "P3": [p for p in problems if p.priority == "P3"],
        }
    
    @classmethod
    async def resolve(cls, session: AsyncSession, id: str) -> Optional[Problem]:
        """Mark a problem as resolved."""
        return await cls.update(
            session, id,
            status="resolved",
            resolved_at=datetime.utcnow(),
        )
    
    @classmethod
    async def add_attempt(
        cls,
        session: AsyncSession,
        id: str,
        attempt: dict,
    ) -> Optional[Problem]:
        """Add an attempt to the problem's attempt history."""
        problem = await cls.get(session, id)
        if problem is None:
            return None
        
        history = json.loads(problem.attempt_history or "[]")
        attempt["timestamp"] = datetime.utcnow().isoformat()
        history.append(attempt)
        
        return await cls.update(session, id, attempt_history=json.dumps(history))
    
    @classmethod
    async def delete(cls, session: AsyncSession, id: str) -> bool:
        """Delete a problem. Fails if other problems reference it as blocking."""
        # Check if any problems reference this as blocking
        result = await session.execute(
            select(func.count())
            .select_from(Problem)
            .where(Problem.blocking_id == id)
        )
        blocking_count = result.scalar() or 0
        
        if blocking_count > 0:
            raise RestrictDeleteError(
                table="problems",
                record_id=id,
                blocking_table="problems (blocking_id)",
                blocking_count=blocking_count,
            )
        
        return await super().delete(session, id)


class WorkflowCRUD(BaseCRUD[Workflow]):
    """CRUD operations for Workflows."""
    
    model = Workflow
    
    @classmethod
    async def get_by_project(
        cls,
        session: AsyncSession,
        project_id: str,
        include_global: bool = True,
    ) -> List[Workflow]:
        """Get workflows for a project, optionally including global ones."""
        if include_global:
            query = select(Workflow).where(
                (Workflow.project_id == project_id) | (Workflow.is_global == True)
            )
        else:
            query = select(Workflow).where(Workflow.project_id == project_id)
        
        result = await session.execute(query)
        return list(result.scalars().all())
    
    @classmethod
    async def get_global(cls, session: AsyncSession) -> List[Workflow]:
        """Get all global workflows."""
        result = await session.execute(
            select(Workflow).where(Workflow.is_global == True)
        )
        return list(result.scalars().all())
    
    @classmethod
    async def increment_run_count(
        cls,
        session: AsyncSession,
        id: str,
    ) -> Optional[Workflow]:
        """Increment the run count of a workflow."""
        workflow = await cls.get(session, id)
        if workflow is None:
            return None
        
        return await cls.update(session, id, run_count=workflow.run_count + 1)


class WorkflowRunCRUD(BaseCRUD[WorkflowRun]):
    """CRUD operations for WorkflowRuns."""
    
    model = WorkflowRun
    
    @classmethod
    async def get_by_workflow(
        cls,
        session: AsyncSession,
        workflow_id: str,
        limit: int = 50,
    ) -> List[WorkflowRun]:
        """Get runs for a specific workflow."""
        result = await session.execute(
            select(WorkflowRun)
            .where(WorkflowRun.workflow_id == workflow_id)
            .order_by(WorkflowRun.started_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
    
    @classmethod
    async def get_recent(
        cls,
        session: AsyncSession,
        limit: int = 50,
    ) -> List[WorkflowRun]:
        """Get most recent runs across all workflows."""
        result = await session.execute(
            select(WorkflowRun)
            .order_by(WorkflowRun.started_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    @classmethod
    async def start(cls, session: AsyncSession, workflow_id: str) -> WorkflowRun:
        """Record the start of a workflow run."""
        return await cls.create(session, workflow_id=workflow_id, status="running")

    @classmethod
    async def complete(cls, session: AsyncSession, id: str, results: dict = None) -> Optional[WorkflowRun]:
        """Mark a workflow run as completed."""
        return await cls.update(
            session, id,
            status="completed",
            completed_at=datetime.utcnow(),
            results=json.dumps(results) if results else "{}",
        )

    @classmethod
    async def fail(cls, session: AsyncSession, id: str, error: str) -> Optional[WorkflowRun]:
        """Mark a workflow run as failed."""
        return await cls.update(
            session, id,
            status="failed",
            completed_at=datetime.utcnow(),
            error=error,
        )


class DecisionCRUD(BaseCRUD[Decision]):
    """CRUD operations for Decisions."""
    
    model = Decision
    
    @classmethod
    async def get_by_project(
        cls,
        session: AsyncSession,
        project_id: str,
    ) -> List[Decision]:
        """Get all decisions for a project."""
        result = await session.execute(
            select(Decision)
            .where(Decision.project_id == project_id)
            .order_by(Decision.created_at.desc())
        )
        return list(result.scalars().all())
    
    @classmethod
    async def get_active(
        cls,
        session: AsyncSession,
        project_id: str,
    ) -> List[Decision]:
        """Get active (not superseded) decisions for a project."""
        result = await session.execute(
            select(Decision)
            .where(
                and_(
                    Decision.project_id == project_id,
                    Decision.superseded_by == None,
                )
            )
            .order_by(Decision.created_at.desc())
        )
        return list(result.scalars().all())
    
    @classmethod
    async def supersede(
        cls,
        session: AsyncSession,
        old_id: str,
        new_decision_data: dict,
    ) -> tuple[Optional[Decision], Optional[Decision]]:
        """Create a new decision that supersedes an old one."""
        old_decision = await cls.get(session, old_id)
        if old_decision is None:
            return None, None
        
        # Create new decision
        new_decision = await cls.create(
            session,
            project_id=old_decision.project_id,
            **new_decision_data,
        )
        
        # Update old decision to point to new one
        old_decision = await cls.update(session, old_id, superseded_by=new_decision.id)
        
        return old_decision, new_decision
    
    @classmethod
    async def make(
        cls,
        session: AsyncSession,
        id: str,
        selected_option: str,
        rationale: Optional[str] = None,
        decided_by: str = "user",
    ) -> Optional[Decision]:
        """Record a final decision."""
        return await cls.update(
            session, id,
            selected_option=selected_option,
            rationale=rationale,
            decided_at=datetime.utcnow(),
            decided_by=decided_by,
        )
    
    @classmethod
    async def delete(cls, session: AsyncSession, id: str) -> bool:
        """Delete a decision. Fails if other decisions reference it as superseded_by."""
        result = await session.execute(
            select(func.count())
            .select_from(Decision)
            .where(Decision.superseded_by == id)
        )
        superseding_count = result.scalar() or 0
        
        if superseding_count > 0:
            raise RestrictDeleteError(
                table="decisions",
                record_id=id,
                blocking_table="decisions (superseded_by)",
                blocking_count=superseding_count,
            )
        
        return await super().delete(session, id)


class TaskCRUD(BaseCRUD[Task]):
    """CRUD operations for Tasks."""
    
    model = Task
    
    @classmethod
    async def get_by_project(
        cls,
        session: AsyncSession,
        project_id: str,
        status: Optional[str] = None,
    ) -> List[Task]:
        """Get tasks for a project, optionally filtered by status."""
        query = select(Task).where(Task.project_id == project_id)
        if status:
            query = query.where(Task.status == status)
        query = query.order_by(Task.priority, Task.deadline, Task.created_at)
        
        result = await session.execute(query)
        return list(result.scalars().all())
    
    @classmethod
    async def get_pending(
        cls,
        session: AsyncSession,
        project_id: str,
    ) -> List[Task]:
        """Get all pending tasks for a project."""
        return await cls.get_by_project(session, project_id, status="pending")
    
    @classmethod
    async def get_blocked(
        cls,
        session: AsyncSession,
        project_id: str,
    ) -> List[Task]:
        """Get all blocked tasks for a project."""
        return await cls.get_by_project(session, project_id, status="blocked")
    
    @classmethod
    async def start(cls, session: AsyncSession, id: str) -> Optional[Task]:
        """Mark a task as in progress."""
        return await cls.update(session, id, status="in_progress")
    
    @classmethod
    async def complete(cls, session: AsyncSession, id: str) -> Optional[Task]:
        """Mark a task as done."""
        return await cls.update(
            session, id,
            status="done",
            completed_at=datetime.utcnow(),
        )
    
    @classmethod
    async def block(
        cls,
        session: AsyncSession,
        id: str,
        blocked_by: str,
    ) -> Optional[Task]:
        """Mark a task as blocked by another task."""
        return await cls.update(session, id, status="blocked", blocked_by=blocked_by)
    
    @classmethod
    async def unblock(cls, session: AsyncSession, id: str) -> Optional[Task]:
        """Remove blocking from a task."""
        return await cls.update(session, id, status="pending", blocked_by=None)
    
    @classmethod
    async def delete(cls, session: AsyncSession, id: str) -> bool:
        """Delete a task. Fails if other tasks reference it as blocked_by."""
        result = await session.execute(
            select(func.count())
            .select_from(Task)
            .where(Task.blocked_by == id)
        )
        blocking_count = result.scalar() or 0
        
        if blocking_count > 0:
            raise RestrictDeleteError(
                table="tasks",
                record_id=id,
                blocking_table="tasks (blocked_by)",
                blocking_count=blocking_count,
            )
        
        return await super().delete(session, id)


class DocumentCRUD(BaseCRUD[Document]):
    """CRUD operations for Documents."""
    
    model = Document
    
    @classmethod
    async def get_by_project(
        cls,
        session: AsyncSession,
        project_id: str,
        doc_type: Optional[str] = None,
    ) -> List[Document]:
        """Get documents for a project, optionally filtered by type."""
        query = select(Document).where(Document.project_id == project_id)
        if doc_type:
            query = query.where(Document.doc_type == doc_type)
        query = query.order_by(Document.indexed_at.desc())
        
        result = await session.execute(query)
        return list(result.scalars().all())
    
    @classmethod
    async def get_by_filepath(
        cls,
        session: AsyncSession,
        project_id: str,
        filepath: str,
    ) -> Optional[Document]:
        """Get a document by its filepath within a project."""
        result = await session.execute(
            select(Document).where(
                and_(
                    Document.project_id == project_id,
                    Document.filepath == filepath,
                )
            )
        )
        return result.scalar_one_or_none()
    
    @classmethod
    async def upsert(
        cls,
        session: AsyncSession,
        project_id: str,
        filepath: str,
        **kwargs,
    ) -> Document:
        """Create or update a document by filepath."""
        existing = await cls.get_by_filepath(session, project_id, filepath)
        
        if existing:
            for key, value in kwargs.items():
                if hasattr(existing, key):
                    setattr(existing, key, value)
            existing.indexed_at = datetime.utcnow()
            await session.flush()
            return existing
        
        return await cls.create(
            session,
            project_id=project_id,
            filepath=filepath,
            **kwargs,
        )
    
    @classmethod
    async def update_chunk_count(
        cls,
        session: AsyncSession,
        id: str,
        chunk_count: int,
    ) -> Optional[Document]:
        """Update the chunk count for a document."""
        return await cls.update(session, id, chunk_count=chunk_count)


class UndoOperationCRUD(BaseCRUD[UndoOperation]):
    """CRUD operations for UndoOperations."""
    
    model = UndoOperation
    
    @classmethod
    async def get_pending(
        cls,
        session: AsyncSession,
        limit: int = 10,
    ) -> List[UndoOperation]:
        """Get pending (not undone) operations, most recent first."""
        result = await session.execute(
            select(UndoOperation)
            .where(UndoOperation.undone == False)
            .order_by(UndoOperation.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
    
    @classmethod
    async def mark_undone(
        cls,
        session: AsyncSession,
        id: str,
    ) -> Optional[UndoOperation]:
        """Mark an operation as undone."""
        return await cls.update(session, id, undone=True)
    
    @classmethod
    async def record_db_operation(
        cls,
        session: AsyncSession,
        operation_type: str,
        table_name: str,
        record_id: str,
        old_data: Optional[dict] = None,
        new_data: Optional[dict] = None,
    ) -> UndoOperation:
        """Record a database operation for potential undo."""
        return await cls.create(
            session,
            operation_type=operation_type,
            table_name=table_name,
            record_id=record_id,
            old_data=json.dumps(old_data) if old_data else None,
            new_data=json.dumps(new_data) if new_data else None,
        )
    
    @classmethod
    async def record_file_operation(
        cls,
        session: AsyncSession,
        operation_type: str,
        file_path: str,
        file_backup_path: Optional[str] = None,
    ) -> UndoOperation:
        """Record a file operation for potential undo."""
        return await cls.create(
            session,
            operation_type=operation_type,
            file_path=file_path,
            file_backup_path=file_backup_path,
        )


class AuditLogCRUD:
    """CRUD operations for AuditLog (append-only - no update/delete)."""
    
    @classmethod
    async def create(
        cls,
        session: AsyncSession,
        node: str,
        action_type: str,
        project_id: Optional[str] = None,
        action_detail: Optional[str] = None,
        permission_tier: str = "standard",
        result: str = "success",
        user_approved: bool = False,
    ) -> AuditLog:
        """Create an audit log entry."""
        entry = AuditLog(
            node=node,
            action_type=action_type,
            project_id=project_id,
            action_detail=action_detail,
            permission_tier=permission_tier,
            result=result,
            user_approved=user_approved,
        )
        session.add(entry)
        await session.flush()
        return entry
    
    @classmethod
    async def get_by_project(
        cls,
        session: AsyncSession,
        project_id: str,
        limit: int = 100,
    ) -> List[AuditLog]:
        """Get audit logs for a project."""
        result = await session.execute(
            select(AuditLog)
            .where(AuditLog.project_id == project_id)
            .order_by(AuditLog.timestamp.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
    
    @classmethod
    async def get_by_action_type(
        cls,
        session: AsyncSession,
        action_type: str,
        limit: int = 100,
    ) -> List[AuditLog]:
        """Get audit logs by action type."""
        result = await session.execute(
            select(AuditLog)
            .where(AuditLog.action_type == action_type)
            .order_by(AuditLog.timestamp.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
    
    @classmethod
    async def get_recent(
        cls,
        session: AsyncSession,
        limit: int = 100,
    ) -> List[AuditLog]:
        """Get most recent audit logs."""
        result = await session.execute(
            select(AuditLog)
            .order_by(AuditLog.timestamp.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
    
    @classmethod
    async def get_blocked_actions(
        cls,
        session: AsyncSession,
        limit: int = 100,
    ) -> List[AuditLog]:
        """Get audit logs where actions were blocked."""
        result = await session.execute(
            select(AuditLog)
            .where(AuditLog.result == "blocked")
            .order_by(AuditLog.timestamp.desc())
            .limit(limit)
        )
        return list(result.scalars().all())


class PersonalityCRUD(BaseCRUD[Personality]):
    """CRUD operations for Personalities."""
    
    model = Personality
    
    @classmethod
    async def get_by_name(
        cls,
        session: AsyncSession,
        name: str,
    ) -> Optional[Personality]:
        """Get a personality by name."""
        result = await session.execute(
            select(Personality).where(Personality.name == name)
        )
        return result.scalar_one_or_none()


# =============================================================================
# Helper functions for Phase 4 Intelligence Features
# =============================================================================

async def get_terminal_history(
    session: AsyncSession, 
    project_id: str,
    limit: int = 50
) -> List[dict]:
    """Get terminal command history for a project"""
    result = await session.execute(
        select(AuditLog)
        .where(
            and_(
                AuditLog.project_id == project_id,
                AuditLog.node == "execution",
            )
        )
        .order_by(AuditLog.timestamp.desc())
        .limit(limit)
    )
    logs = result.scalars().all()
    
    return [
        {
            "command": log.action_type,
            "timestamp": log.timestamp,
            "result": log.result
        }
        for log in logs
    ]


async def is_pattern_dismissed(
    session: AsyncSession,
    project_id: str,
    pattern_type: str,
    pattern_key: str
) -> bool:
    """Check if a pattern has been dismissed by the user"""
    # Store dismissals in audit_log with special action type
    result = await session.execute(
        select(AuditLog)
        .where(
            and_(
                AuditLog.project_id == project_id,
                AuditLog.action_type == "dismiss_pattern",
                AuditLog.action_detail == f"{pattern_type}:{pattern_key}",
            )
        )
    )
    return result.scalar_one_or_none() is not None


async def find_project_by_path(
    session: AsyncSession,
    path: str
) -> Optional[Project]:
    """Find a project by its root path"""
    return await ProjectCRUD.get_by_path(session, path)


async def get_blocking_problems(
    session: AsyncSession,
    project_id: str
) -> List[Problem]:
    """Get all blocking problems for a project"""
    result = await session.execute(
        select(Problem)
        .where(
            and_(
                Problem.project_id == project_id,
                Problem.blocking_id.isnot(None),
                Problem.status != "resolved"
            )
        )
    )
    return list(result.scalars().all())


async def search_problems_global(
    session: AsyncSession,
    search_text: str,
    limit: int = 5,
    exclude_project_id: Optional[str] = None
) -> List[Problem]:
    """Search for problems across all projects"""
    query = select(Problem).where(Problem.status == "resolved")
    
    if exclude_project_id:
        query = query.where(Problem.project_id != exclude_project_id)
    
    # Filter by text similarity (basic contains search)
    search_lower = search_text.lower()
    result = await session.execute(query)
    problems = result.scalars().all()
    
    # Filter and score by relevance
    scored = []
    for p in problems:
        score = 0
        if search_lower in p.title.lower():
            score += 10
        if p.description and search_lower in p.description.lower():
            score += 5
        if score > 0:
            scored.append((score, p))
    
    # Sort by score and return top results
    scored.sort(key=lambda x: x[0], reverse=True)
    return [p for _, p in scored[:limit]]


async def get_all_projects(session: AsyncSession) -> List[Project]:
    """Get all projects"""
    result = await session.execute(select(Project))
    return list(result.scalars().all())


async def get_projects_with_deadlines(
    session: AsyncSession,
    cutoff_date: datetime.date
) -> List[Project]:
    """Get projects with deadlines before cutoff date"""
    result = await session.execute(
        select(Project)
        .where(
            and_(
                Project.deadline.isnot(None),
                Project.deadline <= cutoff_date
            )
        )
        .order_by(Project.deadline.asc())
    )
    return list(result.scalars().all())


async def get_inactive_projects(
    session: AsyncSession,
    cutoff_datetime: datetime
) -> List[Project]:
    """Get projects not updated since cutoff"""
    result = await session.execute(
        select(Project)
        .where(Project.last_active < cutoff_datetime)
        .order_by(Project.last_active.asc())
    )
    return list(result.scalars().all())


async def search_decisions(
    session: AsyncSession,
    project_id: str,
    query: str
) -> List[Decision]:
    """Search decisions by title or rationale"""
    result = await session.execute(
        select(Decision)
        .where(Decision.project_id == project_id)
    )
    decisions = result.scalars().all()
    
    # Filter by query
    query_lower = query.lower()
    return [
        d for d in decisions
        if query_lower in d.title.lower() or 
           (d.rationale and query_lower in d.rationale.lower())
    ]


async def get_all_problems(session: AsyncSession) -> List[Problem]:
    """Get all problems across all projects"""
    result = await session.execute(select(Problem))
    return list(result.scalars().all())


async def get_problems_by_project(
    session: AsyncSession,
    project_id: str
) -> List[Problem]:
    """Get all problems for a project"""
    result = await session.execute(
        select(Problem).where(Problem.project_id == project_id)
    )
    return list(result.scalars().all())


async def get_decisions(
    session: AsyncSession,
    project_id: str
) -> List[Decision]:
    """Get all decisions for a project"""
    result = await session.execute(
        select(Decision).where(Decision.project_id == project_id)
    )
    return list(result.scalars().all())


async def get_decision(
    session: AsyncSession,
    decision_id: str
) -> Optional[Decision]:
    """Get a decision by ID"""
    return await DecisionCRUD.get(session, decision_id)


async def create_decision(
    session: AsyncSession,
    project_id: str,
    title: str,
    rationale: str,
    **kwargs
) -> Decision:
    """Create a new decision"""
    return await DecisionCRUD.create(
        session,
        project_id=project_id,
        title=title,
        rationale=rationale,
        **kwargs
    )


async def update_decision(
    session: AsyncSession,
    decision_id: str,
    **kwargs
) -> Optional[Decision]:
    """Update a decision"""
    return await DecisionCRUD.update(session, decision_id, **kwargs)


async def get_all_decisions(session: AsyncSession) -> List[Decision]:
    """Get all decisions across all projects"""
    result = await session.execute(select(Decision))
    return list(result.scalars().all())


async def get_presets(session: AsyncSession) -> List[Personality]:
    """Get all preset personalities."""
    result = await session.execute(
        select(Personality).where(Personality.is_preset == True)
    )
    return list(result.scalars().all())


async def get_custom_personalities(session: AsyncSession) -> List[Personality]:
    """Get all custom (non-preset) personalities."""
    result = await session.execute(
        select(Personality).where(Personality.is_preset == False)
    )
    return list(result.scalars().all())


async def delete_personality(session: AsyncSession, id: str) -> bool:
    """Delete a personality. Presets cannot be deleted."""
    personality = await PersonalityCRUD.get(session, id)
    if personality is None:
        return False
    if personality.is_preset:
        raise ValueError(f"Cannot delete preset personality '{id}'")
    return await PersonalityCRUD.delete(session, id)


# =============================================================================
# Compatibility wrappers used across features/api
# =============================================================================

async def get_projects(session: AsyncSession, status: Optional[str] = None) -> List[Project]:
    if status and status != "all":
        result = await session.execute(select(Project).where(Project.status == status))
        return list(result.scalars().all())
    return await ProjectCRUD.get_all(session, limit=1000)


async def get_project(session: AsyncSession, project_id: str) -> Optional[Project]:
    return await ProjectCRUD.get(session, project_id)


async def create_project(session: AsyncSession, **kwargs) -> Project:
    return await ProjectCRUD.create(session, **kwargs)


async def update_project(session: AsyncSession, project_id: str, **kwargs) -> Optional[Project]:
    return await ProjectCRUD.update(session, project_id, **kwargs)


async def archive_project(session: AsyncSession, project_id: str) -> Optional[Project]:
    return await ProjectCRUD.archive(session, project_id)


async def get_problems(session: AsyncSession, project_id: Optional[str] = None, status: Optional[str] = None) -> List[Problem]:
    if project_id:
        return await ProblemCRUD.get_by_project(session, project_id, status=status)
    query = select(Problem)
    if status:
        query = query.where(Problem.status == status)
    query = query.order_by(Problem.created_at.desc())
    result = await session.execute(query)
    return list(result.scalars().all())


async def get_problem(session: AsyncSession, problem_id: str) -> Optional[Problem]:
    return await ProblemCRUD.get(session, problem_id)


async def create_problem(session: AsyncSession, **kwargs) -> Problem:
    return await ProblemCRUD.create(session, **kwargs)


async def resolve_problem(session: AsyncSession, problem_id: str) -> Optional[Problem]:
    return await ProblemCRUD.resolve(session, problem_id)


async def get_workflows(session: AsyncSession, project_id: Optional[str] = None, global_only: bool = False) -> List[Workflow]:
    if global_only:
        return await WorkflowCRUD.get_global(session)
    if project_id:
        return await WorkflowCRUD.get_by_project(session, project_id, include_global=True)
    return await WorkflowCRUD.get_all(session, limit=1000)


async def get_workflow(session: AsyncSession, workflow_id: str) -> Optional[Workflow]:
    return await WorkflowCRUD.get(session, workflow_id)


async def create_workflow(session: AsyncSession, **kwargs) -> Workflow:
    steps = kwargs.get("steps")
    if isinstance(steps, list):
        kwargs["steps"] = json.dumps(steps)
    return await WorkflowCRUD.create(session, **kwargs)


async def update_workflow(session: AsyncSession, workflow_id: str, **kwargs) -> Optional[Workflow]:
    steps = kwargs.get("steps")
    if isinstance(steps, list):
        kwargs["steps"] = json.dumps(steps)
    return await WorkflowCRUD.update(session, workflow_id, **kwargs)


async def get_tasks(session: AsyncSession, project_id: str, status: Optional[str] = None) -> List[Task]:
    return await TaskCRUD.get_by_project(session, project_id, status=status)


async def get_task(session: AsyncSession, task_id: str) -> Optional[Task]:
    return await TaskCRUD.get(session, task_id)


async def create_task(session: AsyncSession, **kwargs) -> Task:
    return await TaskCRUD.create(session, **kwargs)


async def update_task(session: AsyncSession, task_id: str, **kwargs) -> Optional[Task]:
    return await TaskCRUD.update(session, task_id, **kwargs)


async def upsert_document(
    session: AsyncSession,
    project_id: str,
    filename: str,
    filepath: str,
    doc_type: str,
    chunk_count: int = 0,
) -> Document:
    return await DocumentCRUD.upsert(
        session,
        project_id=project_id,
        filepath=filepath,
        filename=filename,
        doc_type=doc_type,
        chunk_count=chunk_count,
    )


async def append_audit_log(
    session: AsyncSession,
    node: str,
    action_type: str,
    project_id: Optional[str] = None,
    action_detail: Optional[str] = None,
    permission_tier: str = "standard",
    result: str = "success",
    user_approved: bool = False,
) -> AuditLog:
    return await AuditLogCRUD.create(
        session=session,
        node=node,
        action_type=action_type,
        project_id=project_id,
        action_detail=action_detail,
        permission_tier=permission_tier,
        result=result,
        user_approved=user_approved,
    )

class ChatMessageCRUD(BaseCRUD[ChatMessage]):
    """CRUD operations for ChatMessages."""
    
    model = ChatMessage
    
    @classmethod
    async def get_history(
        cls,
        session: AsyncSession,
        project_id: Optional[str] = None,
        limit: int = 50,
    ) -> List[ChatMessage]:
        """Get chat history, optionally filtered by project."""
        query = select(ChatMessage)
        if project_id:
            query = query.where(ChatMessage.project_id == project_id)
        query = query.order_by(ChatMessage.timestamp.asc()).limit(limit)
        
        result = await session.execute(query)
        return list(result.scalars().all())
    
    @classmethod
    async def add_message(
        cls,
        session: AsyncSession,
        role: str,
        content: str,
        project_id: Optional[str] = None,
    ) -> ChatMessage:
        """Add a new message to the chat history."""
        return await cls.create(
            session,
            role=role,
            content=content,
            project_id=project_id,
        )

    @classmethod
    async def clear_history(
        cls,
        session: AsyncSession,
        project_id: Optional[str] = None,
    ) -> int:
        """Clear chat history, optionally filtered by project."""
        query = delete(ChatMessage)
        if project_id:
            query = query.where(ChatMessage.project_id == project_id)
        
        result = await session.execute(query)
        await session.flush()
        return result.rowcount
