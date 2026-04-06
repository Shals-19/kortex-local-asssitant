"""
KORTEX Database Models
All tables with ON DELETE RESTRICT foreign keys - no cascade deletes.
"""

import uuid
from datetime import datetime, date
from typing import Optional, List

from sqlalchemy import (
    String,
    Text,
    Boolean,
    Integer,
    Date,
    DateTime,
    ForeignKey,
    Index,
    UniqueConstraint,
    CheckConstraint,
    func,
)
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
)


def generate_uuid() -> str:
    """Generate a UUID string."""
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    """Base class for all models."""
    pass


class Project(Base):
    """
    Projects table - root entity for organizing work.
    """
    __tablename__ = "projects"
    
    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=generate_uuid
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    root_path: Mapped[str] = mapped_column(String(1024), nullable=False, unique=True)
    stack: Mapped[str] = mapped_column(Text, default="[]")  # JSON array
    status: Mapped[str] = mapped_column(
        String(20), default="active",
        comment="active or archived"
    )
    deadline: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    last_active: Mapped[datetime] = mapped_column(
        DateTime, default=func.now(), onupdate=func.now()
    )
    last_session_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    personality_preset: Mapped[str] = mapped_column(String(50), default="jarvis")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    
    # Relationships (read-only, for convenience)
    problems: Mapped[List["Problem"]] = relationship(
        back_populates="project", passive_deletes=False
    )
    workflows: Mapped[List["Workflow"]] = relationship(
        back_populates="project", passive_deletes=False
    )
    decisions: Mapped[List["Decision"]] = relationship(
        back_populates="project", passive_deletes=False
    )
    tasks: Mapped[List["Task"]] = relationship(
        back_populates="project", passive_deletes=False
    )
    documents: Mapped[List["Document"]] = relationship(
        back_populates="project", passive_deletes=False
    )
    
    __table_args__ = (
        CheckConstraint("status IN ('active', 'archived')", name="ck_project_status"),
        Index("ix_projects_status", "status"),
        Index("ix_projects_last_active", "last_active"),
    )


class Problem(Base):
    """
    Problems table - tracks issues and bugs within projects.
    """
    __tablename__ = "problems"
    
    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=generate_uuid
    )
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("projects.id", ondelete="RESTRICT"),
        nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    priority: Mapped[str] = mapped_column(
        String(10), default="P2",
        comment="P1 (critical), P2 (normal), P3 (low)"
    )
    status: Mapped[str] = mapped_column(
        String(20), default="open",
        comment="open or resolved"
    )
    stack_trace: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    linked_files: Mapped[str] = mapped_column(Text, default="[]")  # JSON array
    attempt_history: Mapped[str] = mapped_column(Text, default="[]")  # JSON array
    blocking_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("problems.id", ondelete="RESTRICT"),
        nullable=True,
        comment="ID of problem this is blocking"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    # Relationships
    project: Mapped["Project"] = relationship(back_populates="problems")
    blocking: Mapped[Optional["Problem"]] = relationship(
        remote_side=[id], foreign_keys=[blocking_id]
    )
    
    __table_args__ = (
        CheckConstraint("priority IN ('P1', 'P2', 'P3')", name="ck_problem_priority"),
        CheckConstraint("status IN ('open', 'resolved')", name="ck_problem_status"),
        Index("ix_problems_project_id", "project_id"),
        Index("ix_problems_status", "status"),
        Index("ix_problems_priority", "priority"),
    )


class Workflow(Base):
    """
    Workflows table - reusable automation sequences.
    """
    __tablename__ = "workflows"
    
    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=generate_uuid
    )
    project_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("projects.id", ondelete="RESTRICT"),
        nullable=True,
        comment="NULL for global workflows"
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    steps: Mapped[str] = mapped_column(Text, default="[]")  # JSON array
    run_count: Mapped[int] = mapped_column(Integer, default=0)
    is_global: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=func.now(), onupdate=func.now()
    )
    
    # Relationships
    project: Mapped[Optional["Project"]] = relationship(back_populates="workflows")
    runs: Mapped[List["WorkflowRun"]] = relationship(
        back_populates="workflow", passive_deletes=False
    )
    
    __table_args__ = (
        Index("ix_workflows_project_id", "project_id"),
        Index("ix_workflows_is_global", "is_global"),
    )


class WorkflowRun(Base):
    """
    WorkflowRuns table - records every execution of a workflow.
    """
    __tablename__ = "workflow_runs"
    
    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=generate_uuid
    )
    workflow_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("workflows.id", ondelete="RESTRICT"),
        nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(20), default="running",
        comment="running, completed, failed"
    )
    started_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    results: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # Relationships
    workflow: Mapped["Workflow"] = relationship(back_populates="runs")
    
    __table_args__ = (
        Index("ix_workflow_runs_workflow_id", "workflow_id"),
        Index("ix_workflow_runs_status", "status"),
    )


class Decision(Base):
    """
    Decisions table - architectural and design decisions.
    """
    __tablename__ = "decisions"
    
    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=generate_uuid
    )
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("projects.id", ondelete="RESTRICT"),
        nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    rationale: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    context: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    alternatives_considered: Mapped[str] = mapped_column(Text, default="[]")  # JSON
    superseded_by: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("decisions.id", ondelete="RESTRICT"),
        nullable=True,
        comment="ID of decision that supersedes this one"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    
    # Relationships
    project: Mapped["Project"] = relationship(back_populates="decisions")
    superseding_decision: Mapped[Optional["Decision"]] = relationship(
        remote_side=[id], foreign_keys=[superseded_by]
    )
    
    __table_args__ = (
        Index("ix_decisions_project_id", "project_id"),
    )


class Task(Base):
    """
    Tasks table - actionable items within projects.
    """
    __tablename__ = "tasks"
    
    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=generate_uuid
    )
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("projects.id", ondelete="RESTRICT"),
        nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    priority: Mapped[str] = mapped_column(
        String(10), default="P2",
        comment="P1 (critical), P2 (normal), P3 (low)"
    )
    status: Mapped[str] = mapped_column(
        String(20), default="pending",
        comment="pending, in_progress, done, blocked"
    )
    deadline: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    blocked_by: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("tasks.id", ondelete="RESTRICT"),
        nullable=True,
        comment="ID of task blocking this one"
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    # Relationships
    project: Mapped["Project"] = relationship(back_populates="tasks")
    blocking_task: Mapped[Optional["Task"]] = relationship(
        remote_side=[id], foreign_keys=[blocked_by]
    )
    
    __table_args__ = (
        CheckConstraint("priority IN ('P1', 'P2', 'P3')", name="ck_task_priority"),
        CheckConstraint(
            "status IN ('pending', 'in_progress', 'done', 'blocked')",
            name="ck_task_status"
        ),
        Index("ix_tasks_project_id", "project_id"),
        Index("ix_tasks_status", "status"),
        Index("ix_tasks_priority", "priority"),
        Index("ix_tasks_deadline", "deadline"),
    )


class Document(Base):
    """
    Documents table - indexed files for RAG retrieval.
    """
    __tablename__ = "documents"
    
    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=generate_uuid
    )
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("projects.id", ondelete="RESTRICT"),
        nullable=False
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    filepath: Mapped[str] = mapped_column(String(1024), nullable=False)
    doc_type: Mapped[str] = mapped_column(
        String(50), default="code",
        comment="code, markdown, config, doc, etc."
    )
    content_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    indexed_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    
    # Relationships
    project: Mapped["Project"] = relationship(back_populates="documents")
    
    __table_args__ = (
        UniqueConstraint("project_id", "filepath", name="uq_document_project_filepath"),
        Index("ix_documents_project_id", "project_id"),
        Index("ix_documents_doc_type", "doc_type"),
    )


class UndoOperation(Base):
    """
    UndoOperations table - tracks operations for potential rollback.
    """
    __tablename__ = "undo_operations"
    
    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=generate_uuid
    )
    operation_type: Mapped[str] = mapped_column(
        String(50), nullable=False,
        comment="create, update, delete, file_modify, file_create, file_delete"
    )
    table_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    record_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    old_data: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON
    new_data: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON
    file_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    file_backup_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    undone: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    
    __table_args__ = (
        Index("ix_undo_operations_undone", "undone"),
        Index("ix_undo_operations_created_at", "created_at"),
    )


class AuditLog(Base):
    """
    AuditLog table - append-only log of all operations (for compliance/debugging).
    """
    __tablename__ = "audit_logs"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    project_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    node: Mapped[str] = mapped_column(
        String(100), nullable=False,
        comment="Which node/component performed the action"
    )
    action_type: Mapped[str] = mapped_column(
        String(50), nullable=False,
        comment="e.g., file_edit, command_run, api_call"
    )
    action_detail: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    permission_tier: Mapped[str] = mapped_column(
        String(20), default="standard",
        comment="safe, standard, sensitive, critical"
    )
    result: Mapped[str] = mapped_column(
        String(20), default="success",
        comment="success, failure, blocked"
    )
    user_approved: Mapped[bool] = mapped_column(Boolean, default=False)
    
    __table_args__ = (
        CheckConstraint(
            "permission_tier IN ('safe', 'standard', 'sensitive', 'critical')",
            name="ck_audit_permission_tier"
        ),
        CheckConstraint(
            "result IN ('success', 'failure', 'blocked')",
            name="ck_audit_result"
        ),
        Index("ix_audit_logs_timestamp", "timestamp"),
        Index("ix_audit_logs_project_id", "project_id"),
        Index("ix_audit_logs_action_type", "action_type"),
    )


class Personality(Base):
    """
    Personalities table - AI assistant personality presets and custom personalities.
    """
    __tablename__ = "personalities"
    
    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    voice_style: Mapped[str] = mapped_column(
        String(50), default="neutral",
        comment="formal_british, casual_professional, warm_professional, minimal, etc."
    )
    formality_level: Mapped[str] = mapped_column(
        String(20), default="medium",
        comment="low, medium, high"
    )
    catchphrases: Mapped[str] = mapped_column(Text, default="[]")  # JSON array
    system_prompt_modifier: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_preset: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    
    __table_args__ = (
        CheckConstraint(
            "formality_level IN ('low', 'medium', 'high')",
            name="ck_personality_formality"
        ),
        Index("ix_personalities_is_preset", "is_preset"),
    )


class IndexedFile(Base):
    """
    Global file index table - indexed files from ALL drives for full memory.
    This is the "file memory" that lets KORTEX know about all files on the system.
    """
    __tablename__ = "indexed_files"
    
    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=generate_uuid
    )
    # File identification
    filepath: Mapped[str] = mapped_column(String(2048), nullable=False, unique=True)
    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    extension: Mapped[str] = mapped_column(String(50), nullable=False, default="")
    
    # File metadata
    drive: Mapped[str] = mapped_column(
        String(10), nullable=False,
        comment="Drive letter (C:, D:, etc.) or mount point"
    )
    parent_dir: Mapped[str] = mapped_column(String(2048), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    
    # Timestamps
    file_created: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    file_modified: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    indexed_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    last_seen: Mapped[datetime] = mapped_column(
        DateTime, default=func.now(), onupdate=func.now()
    )
    
    # Content identification
    content_hash: Mapped[Optional[str]] = mapped_column(
        String(64), nullable=True,
        comment="SHA-256 hash of file content (for duplicates/changes)"
    )
    mime_type: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    
    # Categorization
    file_category: Mapped[str] = mapped_column(
        String(50), default="other",
        comment="code, document, image, video, audio, archive, data, config, other"
    )
    is_hidden: Mapped[bool] = mapped_column(Boolean, default=False)
    is_system: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # Status tracking
    exists: Mapped[bool] = mapped_column(
        Boolean, default=True,
        comment="False if file was deleted but we keep the record"
    )
    scan_error: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True,
        comment="Error message if file couldn't be fully indexed"
    )
    
    # Optional metadata (JSON)
    file_metadata: Mapped[Optional[str]] = mapped_column(
        Text, nullable=True,
        comment="JSON: extra metadata like image dimensions, audio duration, etc."
    )
    
    __table_args__ = (
        # Performance indexes for common queries
        Index("ix_indexed_files_filename", "filename"),
        Index("ix_indexed_files_extension", "extension"),
        Index("ix_indexed_files_drive", "drive"),
        Index("ix_indexed_files_parent_dir", "parent_dir"),
        Index("ix_indexed_files_file_category", "file_category"),
        Index("ix_indexed_files_size_bytes", "size_bytes"),
        Index("ix_indexed_files_file_modified", "file_modified"),
        Index("ix_indexed_files_exists", "exists"),
        Index("ix_indexed_files_content_hash", "content_hash"),
        # Composite indexes for common search patterns
        Index("ix_indexed_files_drive_category", "drive", "file_category"),
        Index("ix_indexed_files_ext_category", "extension", "file_category"),
    )


class FileScanJob(Base):
    """
    Track file scanning jobs for drives/directories.
    """
    __tablename__ = "file_scan_jobs"
    
    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=generate_uuid
    )
    target_path: Mapped[str] = mapped_column(
        String(2048), nullable=False,
        comment="Drive letter or directory path being scanned"
    )
    status: Mapped[str] = mapped_column(
        String(20), default="pending",
        comment="pending, running, completed, failed, cancelled"
    )
    files_found: Mapped[int] = mapped_column(Integer, default=0)
    files_indexed: Mapped[int] = mapped_column(Integer, default=0)
    files_skipped: Mapped[int] = mapped_column(Integer, default=0)
    errors_count: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    __table_args__ = (
        Index("ix_file_scan_jobs_status", "status"),
        Index("ix_file_scan_jobs_target_path", "target_path"),
    )
class ChatMessage(Base):
    """
    ChatMessages table - persistent history of AI assistant conversations.
    Synchronized between CLI and UI.
    """
    __tablename__ = "chat_messages"
    
    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=generate_uuid
    )
    role: Mapped[str] = mapped_column(
        String(20), nullable=False,
        comment="user or assistant"
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    project_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True
    )
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    
    # Relationships
    project: Mapped[Optional["Project"]] = relationship()
    
    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant')", name="ck_chat_role"),
        Index("ix_chat_messages_timestamp", "timestamp"),
        Index("ix_chat_messages_project_id", "project_id"),
    )
