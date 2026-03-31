"""
Pydantic Schemas for KORTEX Constrained Decoding

Defines structured output schemas for:
- Task planning and routing
- RAG answers with citations
- Reflection and learning summaries
- Tool execution results
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from enum import Enum


class RoutingPath(str, Enum):
    """Routing tier for request complexity."""
    FAST = "fast"      # Simple, cached, or direct responses
    MEDIUM = "medium"  # Single tool use or moderate complexity
    FULL = "full"      # Multi-step planning or complex reasoning


class ConfidenceLevel(str, Enum):
    """Confidence level for responses."""
    HIGH = "high"      # >0.8 confidence
    MEDIUM = "medium"  # 0.5-0.8 confidence
    LOW = "low"        # <0.5 confidence


class TaskStep(BaseModel):
    """Single step in a task execution plan."""
    tool_id: str = Field(description="Tool identifier to execute")
    description: str = Field(description="Human-readable step description")
    params: Dict[str, Any] = Field(default_factory=dict, description="Tool parameters")
    tier: int = Field(ge=1, le=3, description="Execution tier (1=fast, 2=medium, 3=full)")
    depends_on: Optional[List[str]] = Field(
        default=None, 
        description="List of step IDs this step depends on"
    )
    estimated_time_ms: Optional[int] = Field(
        default=None,
        description="Estimated execution time in milliseconds"
    )
    
    
class TaskPlan(BaseModel):
    """Complete task execution plan from intent analysis."""
    intent: str = Field(description="User's interpreted intent")
    confidence: float = Field(ge=0, le=1, description="Confidence score 0-1")
    routing_path: RoutingPath = Field(description="Recommended routing tier")
    tasks: List[TaskStep] = Field(
        default_factory=list, 
        description="Ordered list of task steps"
    )
    requires_api: bool = Field(
        default=False, 
        description="Whether external API access is needed"
    )
    requires_confirmation: bool = Field(
        default=False,
        description="Whether user confirmation is needed before execution"
    )
    clarification_needed: Optional[str] = Field(
        default=None,
        description="Question to ask user if intent is unclear"
    )
    estimated_total_time_ms: Optional[int] = Field(
        default=None,
        description="Total estimated execution time"
    )


class RAGSource(BaseModel):
    """Source reference for RAG answer."""
    file_path: str = Field(description="Path to source file")
    chunk_id: Optional[str] = Field(default=None, description="Chunk identifier")
    relevance_score: float = Field(ge=0, le=1, description="Relevance score 0-1")
    excerpt: Optional[str] = Field(default=None, description="Relevant excerpt")


class RAGAnswer(BaseModel):
    """RAG-enhanced answer with source attribution."""
    answer: str = Field(description="Generated answer text")
    confidence: float = Field(ge=0, le=1, description="Answer confidence 0-1")
    sources: List[RAGSource] = Field(
        default_factory=list,
        description="Source documents used"
    )
    requires_more_context: bool = Field(
        default=False,
        description="Whether more context would improve answer"
    )
    suggested_queries: Optional[List[str]] = Field(
        default=None,
        description="Follow-up queries to explore"
    )


class ToolResult(BaseModel):
    """Result from tool execution."""
    tool_id: str = Field(description="Executed tool ID")
    success: bool = Field(description="Whether execution succeeded")
    output: Any = Field(description="Tool output data")
    error: Optional[str] = Field(default=None, description="Error message if failed")
    execution_time_ms: int = Field(description="Execution time in milliseconds")
    side_effects: Optional[List[str]] = Field(
        default=None,
        description="List of side effects (file changes, etc.)"
    )


class ReflectionSummary(BaseModel):
    """Summary from reflection/learning after task completion."""
    success: bool = Field(description="Overall task success")
    quality_score: float = Field(ge=0, le=1, description="Quality assessment 0-1")
    learnings: List[str] = Field(
        default_factory=list,
        description="Key learnings from this execution"
    )
    suggested_workflow: Optional[str] = Field(
        default=None,
        description="Suggested workflow improvement"
    )
    should_cache: bool = Field(
        default=False,
        description="Whether result should be cached"
    )
    cache_key: Optional[str] = Field(
        default=None,
        description="Key for caching if should_cache is True"
    )


class IntentClassification(BaseModel):
    """Classification of user intent for routing."""
    primary_intent: str = Field(description="Main user intent category")
    sub_intent: Optional[str] = Field(default=None, description="Sub-category")
    entities: Dict[str, Any] = Field(
        default_factory=dict,
        description="Extracted entities (files, commands, etc.)"
    )
    sentiment: Optional[str] = Field(
        default=None,
        description="User sentiment (positive/neutral/negative)"
    )
    urgency: Optional[str] = Field(
        default=None,
        description="Urgency level (low/medium/high)"
    )


class ConversationContext(BaseModel):
    """Context summary for multi-turn conversations."""
    topic: str = Field(description="Current conversation topic")
    key_entities: List[str] = Field(
        default_factory=list,
        description="Important entities mentioned"
    )
    pending_tasks: List[str] = Field(
        default_factory=list,
        description="Tasks mentioned but not completed"
    )
    user_preferences: Dict[str, Any] = Field(
        default_factory=dict,
        description="Inferred user preferences"
    )
    turn_count: int = Field(default=0, description="Number of conversation turns")


class ErrorRecovery(BaseModel):
    """Error recovery suggestion."""
    error_type: str = Field(description="Type of error encountered")
    recovery_strategy: str = Field(description="Suggested recovery approach")
    alternative_tools: List[str] = Field(
        default_factory=list,
        description="Alternative tools to try"
    )
    user_action_needed: bool = Field(
        default=False,
        description="Whether user intervention is required"
    )
    message_to_user: Optional[str] = Field(
        default=None,
        description="Message to display to user"
    )
