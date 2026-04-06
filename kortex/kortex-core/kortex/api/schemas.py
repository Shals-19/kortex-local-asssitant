"""
Pydantic models for Kortex API request/response schemas.
"""

from datetime import datetime
from enum import Enum
from typing import Optional, Any
from pydantic import BaseModel, Field
from uuid import UUID


# ============================================================================
# Enums
# ============================================================================

class ProjectStatus(str, Enum):
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class ProblemSeverity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ProblemStatus(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    WONT_FIX = "wont_fix"


class TaskStatus(str, Enum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    DONE = "done"


class TaskPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class DecisionStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    SUPERSEDED = "superseded"


class WorkflowStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"


class PermissionType(str, Enum):
    FILE_WRITE = "file_write"
    FILE_DELETE = "file_delete"
    SHELL_EXECUTE = "shell_execute"
    NETWORK_REQUEST = "network_request"
    WORKFLOW_RUN = "workflow_run"


# ============================================================================
# Project Schemas
# ============================================================================

class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    path: str = Field(..., description="Filesystem path to project root")
    personality_id: Optional[UUID] = None
    metadata: Optional[dict[str, Any]] = None


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    path: Optional[str] = None
    status: Optional[ProjectStatus] = None
    personality_id: Optional[UUID] = None
    metadata: Optional[dict[str, Any]] = None


class ProjectResponse(BaseModel):
    id: UUID
    name: str
    description: Optional[str]
    path: str
    status: ProjectStatus
    personality_id: Optional[UUID]
    metadata: Optional[dict[str, Any]]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ============================================================================
# Problem Schemas
# ============================================================================

class ProblemCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = None
    severity: ProblemSeverity = ProblemSeverity.MEDIUM
    source: Optional[str] = Field(None, description="Where problem was detected (lint, test, user)")
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    suggested_fix: Optional[str] = None
    metadata: Optional[dict[str, Any]] = None


class ProblemResponse(BaseModel):
    id: UUID
    project_id: UUID
    title: str
    description: Optional[str]
    severity: ProblemSeverity
    status: ProblemStatus
    source: Optional[str]
    file_path: Optional[str]
    line_number: Optional[int]
    suggested_fix: Optional[str]
    resolved_at: Optional[datetime]
    resolved_by: Optional[str]
    metadata: Optional[dict[str, Any]]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ProblemResolve(BaseModel):
    resolution_notes: Optional[str] = None
    resolved_by: Optional[str] = "user"


# ============================================================================
# Workflow Schemas
# ============================================================================

class WorkflowStep(BaseModel):
    id: str
    name: str
    action: str
    params: Optional[dict[str, Any]] = None
    depends_on: Optional[list[str]] = None
    on_failure: Optional[str] = Field(None, description="continue, stop, or step_id to jump to")


class WorkflowCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    trigger: Optional[str] = Field(None, description="manual, schedule, event")
    steps: list[WorkflowStep]
    metadata: Optional[dict[str, Any]] = None


class WorkflowResponse(BaseModel):
    id: UUID
    project_id: UUID
    name: str
    description: Optional[str]
    trigger: Optional[str]
    steps: list[WorkflowStep]
    status: WorkflowStatus
    last_run_at: Optional[datetime]
    metadata: Optional[dict[str, Any]]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class WorkflowRunRequest(BaseModel):
    params: Optional[dict[str, Any]] = None
    dry_run: bool = False


class WorkflowRunResponse(BaseModel):
    run_id: UUID
    workflow_id: UUID
    status: WorkflowStatus
    started_at: datetime
    completed_at: Optional[datetime]
    current_step: Optional[str]
    results: Optional[dict[str, Any]]
    error: Optional[str]


# ============================================================================
# Decision Schemas
# ============================================================================

class DecisionOption(BaseModel):
    id: str
    label: str
    description: Optional[str] = None
    impact: Optional[str] = None


class DecisionCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = None
    context: Optional[str] = Field(None, description="Background info for decision")
    options: list[DecisionOption]
    recommended_option: Optional[str] = None
    deadline: Optional[datetime] = None
    metadata: Optional[dict[str, Any]] = None


class DecisionResponse(BaseModel):
    id: UUID
    project_id: UUID
    title: str
    description: Optional[str]
    context: Optional[str]
    options: list[DecisionOption]
    recommended_option: Optional[str]
    selected_option: Optional[str]
    status: DecisionStatus
    decided_at: Optional[datetime]
    decided_by: Optional[str]
    rationale: Optional[str]
    deadline: Optional[datetime]
    metadata: Optional[dict[str, Any]]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DecisionMake(BaseModel):
    selected_option: str
    rationale: Optional[str] = None
    decided_by: Optional[str] = "user"


# ============================================================================
# Task Schemas
# ============================================================================

class TaskCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = None
    priority: TaskPriority = TaskPriority.MEDIUM
    due_date: Optional[datetime] = None
    tags: Optional[list[str]] = None
    parent_task_id: Optional[UUID] = None
    metadata: Optional[dict[str, Any]] = None


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=500)
    description: Optional[str] = None
    status: Optional[TaskStatus] = None
    priority: Optional[TaskPriority] = None
    due_date: Optional[datetime] = None
    tags: Optional[list[str]] = None
    metadata: Optional[dict[str, Any]] = None


class TaskResponse(BaseModel):
    id: UUID
    project_id: UUID
    title: str
    description: Optional[str]
    status: TaskStatus
    priority: TaskPriority
    due_date: Optional[datetime]
    completed_at: Optional[datetime]
    tags: Optional[list[str]]
    parent_task_id: Optional[UUID]
    metadata: Optional[dict[str, Any]]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ============================================================================
# RAG (Retrieval Augmented Generation) Schemas
# ============================================================================

class RAGQuery(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    project_id: Optional[UUID] = None
    context_type: Optional[str] = Field(None, description="code, docs, all")
    max_results: int = Field(5, ge=1, le=20)
    include_sources: bool = True


class RAGSource(BaseModel):
    file_path: str
    chunk_id: str
    relevance_score: float
    content_preview: str


class RAGResponse(BaseModel):
    answer: str
    sources: Optional[list[RAGSource]] = None
    model_used: str
    tokens_used: int
    query_time_ms: int


# ============================================================================
# Undo Stack Schemas
# ============================================================================

class UndoOperation(BaseModel):
    id: UUID
    operation_type: str
    target_type: str
    target_id: UUID
    description: str
    reversible: bool
    created_at: datetime
    metadata: Optional[dict[str, Any]]


class UndoStackResponse(BaseModel):
    operations: list[UndoOperation]
    can_undo: bool
    stack_size: int


class UndoRequest(BaseModel):
    confirm: bool = True
    reason: Optional[str] = None


class UndoResponse(BaseModel):
    success: bool
    operation_id: UUID
    message: str
    restored_data: Optional[dict[str, Any]] = None


# ============================================================================
# Permission Schemas
# ============================================================================

class AssistantCommandRequest(BaseModel):
    command: str = Field(..., min_length=1, max_length=2000)
    project_id: Optional[UUID] = None
    confirm: bool = False


class AssistantCommandResponse(BaseModel):
    status: str
    message: str
    action: Optional[str] = None
    project_id: Optional[UUID] = None
    workflow_id: Optional[UUID] = None
    request_id: Optional[str] = None
    details: Optional[dict[str, Any]] = None


class PermissionRequest(BaseModel):
    id: UUID
    permission_type: PermissionType
    resource: str
    action: str
    reason: str
    risk_level: str
    requested_at: datetime
    expires_at: Optional[datetime]
    metadata: Optional[dict[str, Any]]


class PermissionApproval(BaseModel):
    request_id: UUID
    approved: bool
    scope: Optional[str] = Field(None, description="once, session, always")
    reason: Optional[str] = None


class PermissionResponse(BaseModel):
    request_id: UUID
    approved: bool
    scope: str
    approved_at: datetime
    approved_by: str


# ============================================================================
# Personality Schemas
# ============================================================================

class PersonalityConfig(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    tone: str = Field("professional", description="professional, casual, technical, friendly")
    verbosity: str = Field("balanced", description="minimal, balanced, detailed")
    proactivity: str = Field("medium", description="low, medium, high")
    emoji_usage: bool = False
    custom_instructions: Optional[str] = None
    specializations: Optional[list[str]] = None


class PersonalityResponse(BaseModel):
    id: UUID
    name: str
    description: Optional[str]
    tone: str
    verbosity: str
    proactivity: str
    emoji_usage: bool
    custom_instructions: Optional[str]
    specializations: Optional[list[str]]
    is_default: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ============================================================================
# Audit Schemas
# ============================================================================

class AuditEntry(BaseModel):
    id: UUID
    timestamp: datetime
    action: str
    target_type: str
    target_id: Optional[UUID]
    actor: str
    details: Optional[dict[str, Any]]
    ip_address: Optional[str]


class AuditLogResponse(BaseModel):
    entries: list[AuditEntry]
    total_count: int
    page: int
    page_size: int


class AuditQueryParams(BaseModel):
    action: Optional[str] = None
    target_type: Optional[str] = None
    actor: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    page: int = 1
    page_size: int = 50


# ============================================================================
# System Schemas
# ============================================================================

class HealthResponse(BaseModel):
    status: str
    version: str
    uptime_seconds: float
    database: str
    ollama: str


class StatusResponse(BaseModel):
    active_projects: int
    open_problems: int
    pending_decisions: int
    running_workflows: int
    pending_permissions: int
    undo_stack_size: int

# ============================================================================
# Chat Schemas
# ============================================================================

class ChatRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"


class ChatMessageCreate(BaseModel):
    role: ChatRole
    content: str
    project_id: Optional[UUID] = None


class ChatMessageResponse(BaseModel):
    id: UUID
    role: ChatRole
    content: str
    project_id: Optional[UUID] = None
    timestamp: datetime

    class Config:
        from_attributes = True


class ChatHistoryResponse(BaseModel):
    messages: list[ChatMessageResponse]
    count: int
