"""
Undo system data models.

Defines the operation types and entry structures for tracking
all mutating operations in KORTEX.
"""

from enum import Enum
from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, Any
from uuid import uuid4


class OperationType(str, Enum):
    """Types of operations that can be undone."""
    
    DB_CREATE = "db_create"
    DB_UPDATE = "db_update"
    DB_DELETE = "db_delete"
    FILE_WRITE = "file_write"
    FILE_DELETE = "file_delete"
    FILE_MOVE = "file_move"
    GIT_COMMIT = "git_commit"
    COMMAND_EXEC = "command_exec"


class UndoEntry(BaseModel):
    """
    Represents a single undoable operation.
    
    Stores all information needed to reverse an operation,
    including backups of original data/files.
    """
    
    id: str = Field(default_factory=lambda: str(uuid4()))
    operation_type: OperationType
    timestamp: datetime = Field(default_factory=datetime.now)
    session_id: Optional[str] = None
    
    # Database operation fields
    table_name: Optional[str] = None
    record_id: Optional[str] = None
    old_data: Optional[dict[str, Any]] = None
    new_data: Optional[dict[str, Any]] = None
    
    # File operation fields
    file_path: Optional[str] = None
    backup_path: Optional[str] = None
    original_path: Optional[str] = None  # For move operations
    destination_path: Optional[str] = None  # For move operations
    
    # Git operation fields
    git_ref: Optional[str] = None
    git_message: Optional[str] = None
    
    # Command execution fields
    command: Optional[str] = None
    command_output: Optional[str] = None
    
    # Status
    undone: bool = False
    undone_at: Optional[datetime] = None
    
    # Human-readable description
    description: str
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
    
    def mark_undone(self) -> None:
        """Mark this entry as undone."""
        self.undone = True
        self.undone_at = datetime.now()
    
    def is_file_operation(self) -> bool:
        """Check if this is a file-related operation."""
        return self.operation_type in [
            OperationType.FILE_WRITE,
            OperationType.FILE_DELETE,
            OperationType.FILE_MOVE,
        ]
    
    def is_db_operation(self) -> bool:
        """Check if this is a database operation."""
        return self.operation_type in [
            OperationType.DB_CREATE,
            OperationType.DB_UPDATE,
            OperationType.DB_DELETE,
        ]
    
    def is_reversible(self) -> bool:
        """
        Check if this operation can be reversed.
        
        Some operations (like command execution) may not be fully reversible.
        """
        if self.undone:
            return False
            
        if self.operation_type == OperationType.COMMAND_EXEC:
            return False  # Commands generally can't be undone
            
        if self.is_file_operation() and not self.backup_path:
            return False  # No backup means can't restore
            
        return True


class UndoOperationDB:
    """
    SQLAlchemy model for persisting undo entries.
    
    This is a schema definition - actual model is created
    when integrated with the database layer.
    """
    
    __tablename__ = "undo_operations"
    
    # Column definitions for reference:
    # id: String, primary_key
    # operation_type: String
    # timestamp: DateTime
    # session_id: String, nullable
    # table_name: String, nullable
    # record_id: String, nullable
    # old_data: JSON, nullable
    # new_data: JSON, nullable
    # file_path: String, nullable
    # backup_path: String, nullable
    # original_path: String, nullable
    # destination_path: String, nullable
    # git_ref: String, nullable
    # git_message: String, nullable
    # command: String, nullable
    # command_output: Text, nullable
    # undone: Boolean, default=False
    # undone_at: DateTime, nullable
    # description: String
