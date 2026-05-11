from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class PersonalityBase(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    system_prompt: str = Field(min_length=1, max_length=2000)
    verbosity: Literal["terse", "medium", "verbose"] = "medium"
    response_format: Literal["prose", "markdown", "bullet_points"] = "prose"
    tone_tags: list[str] = Field(default_factory=list)


class PersonalityCreate(PersonalityBase):
    pass


class PersonalityUpdate(BaseModel):
    name: str | None = None
    system_prompt: str | None = None
    verbosity: Literal["terse", "medium", "verbose"] | None = None
    response_format: Literal["prose", "markdown", "bullet_points"] | None = None
    tone_tags: list[str] | None = None


class PersonalityOut(PersonalityBase):
    id: str
    is_default: bool
    created_at: datetime
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    personality_id: str | None = None


class ProjectUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    status: Literal["active", "archived"] | None = None
    personality_id: str | None = None


class ProjectOut(BaseModel):
    id: str
    name: str
    description: str
    status: str
    brain: dict[str, Any]
    personality_id: str | None
    created_at: datetime
    updated_at: datetime | None = None
    file_count: int = 0
    workflow_count: int = 0
    task_count: int = 0

    model_config = {"from_attributes": True}


class MessageCreate(BaseModel):
    content: str = Field(min_length=1)
    source: Literal["text", "voice"] = "text"


class MessageOut(BaseModel):
    id: str
    project_id: str
    role: str
    content: str
    source: str
    token_count: int
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime

    model_config = {"from_attributes": True}


class ChatResponse(BaseModel):
    message: MessageOut
    sources: list[str] = Field(default_factory=list)


class TaskCreate(BaseModel):
    title: str = Field(min_length=1)
    description: str = ""
    priority: Literal["low", "medium", "high"] = "medium"


class TaskUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    priority: Literal["low", "medium", "high"] | None = None
    status: Literal["open", "in_progress", "resolved", "deferred"] | None = None


class TaskOut(BaseModel):
    id: str
    project_id: str
    title: str
    description: str
    status: str
    priority: str
    created_at: datetime
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class WorkflowCommand(BaseModel):
    step: int = 1
    cmd: str
    on_fail: Literal["abort", "continue", "report"] = "abort"


class WorkflowCreate(BaseModel):
    instruction: str = Field(min_length=1)


class WorkflowUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    commands: list[WorkflowCommand] | None = None
    status: Literal["active", "archived"] | None = None


class WorkflowOut(BaseModel):
    id: str
    project_id: str
    name: str
    description: str
    version: int
    commands: list[WorkflowCommand]
    status: str
    run_count: int
    last_run: datetime | None = None
    created_at: datetime
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class WorkflowRunRequest(BaseModel):
    dry_run: bool = True
    confirmed: bool = False


class FileOut(BaseModel):
    id: str
    project_id: str
    filename: str
    file_type: str
    file_size: int
    chunk_count: int
    indexed: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class CognitionReportOut(BaseModel):
    id: str
    project_id: str
    report: dict[str, Any]
    created_at: datetime


class ProjectSettingsOut(BaseModel):
    id: str
    project_id: str
    tts_enabled: bool
    tts_voice: str
    stt_enabled: bool
    vad_silence_ms: int
    voice_input_mode: str
    retrieval_top_k: int
    similarity_threshold: int

    model_config = {"from_attributes": True}


class ProjectSettingsUpdate(BaseModel):
    tts_enabled: bool | None = None
    tts_voice: str | None = None
    stt_enabled: bool | None = None
    vad_silence_ms: int | None = None
    voice_input_mode: Literal["push_to_talk", "continuous"] | None = None
    retrieval_top_k: int | None = Field(default=None, ge=1, le=20)
    similarity_threshold: int | None = Field(default=None, ge=0, le=100)


class PreviewRequest(BaseModel):
    system_prompt: str
    sample_prompt: str = "Explain what a binary search tree is in one paragraph."
    verbosity: Literal["terse", "medium", "verbose"] = "medium"
    response_format: Literal["prose", "markdown", "bullet_points"] = "prose"
    tone_tags: list[str] = Field(default_factory=list)


class PreviewResponse(BaseModel):
    response: str
