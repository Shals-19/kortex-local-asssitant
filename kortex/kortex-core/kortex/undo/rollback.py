"""
Rollback engine for complex multi-step operations.

Provides higher-level rollback capabilities including:
- Rolling back to a specific point in time
- Rolling back all operations in a session
- Preview of undo operations before execution
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Any

from .models import OperationType, UndoEntry
from .stack import UndoStack

logger = logging.getLogger(__name__)


@dataclass
class UndoPreview:
    """
    Preview of what an undo operation would do.
    
    Shows the effects without actually executing them.
    """
    
    entry_id: str
    operation_type: OperationType
    description: str
    timestamp: datetime
    
    # What will be affected
    affected_files: list[str] = field(default_factory=list)
    affected_tables: list[str] = field(default_factory=list)
    affected_records: list[str] = field(default_factory=list)
    
    # Preview of changes
    will_restore_file: Optional[str] = None
    will_restore_data: Optional[dict[str, Any]] = None
    will_delete_record: Optional[str] = None
    will_revert_git: Optional[str] = None
    
    # Warnings
    warnings: list[str] = field(default_factory=list)
    is_safe: bool = True
    
    # Dependencies - other entries that might be affected
    dependent_entries: list[str] = field(default_factory=list)
    
    def add_warning(self, warning: str) -> None:
        """Add a warning message."""
        self.warnings.append(warning)
        
    def mark_unsafe(self, reason: str) -> None:
        """Mark the preview as potentially unsafe."""
        self.is_safe = False
        self.add_warning(f"UNSAFE: {reason}")


@dataclass
class RollbackResult:
    """Result of a rollback operation."""
    
    success: bool
    entries_rolled_back: int
    entries_failed: int
    failed_entry_ids: list[str] = field(default_factory=list)
    error_messages: list[str] = field(default_factory=list)
    
    @property
    def partial_success(self) -> bool:
        """Check if rollback was partially successful."""
        return self.entries_rolled_back > 0 and self.entries_failed > 0


class RollbackEngine:
    """
    Handles complex multi-step rollbacks.
    
    Provides higher-level rollback operations that may involve
    multiple undo entries and dependency tracking.
    """
    
    def __init__(self, undo_stack: UndoStack):
        """
        Initialize the rollback engine.
        
        Args:
            undo_stack: The undo stack to operate on
        """
        self.undo_stack = undo_stack
    
    async def rollback_to_point(self, timestamp: datetime) -> RollbackResult:
        """
        Undo all operations after a specific timestamp.
        
        Args:
            timestamp: The point in time to rollback to
            
        Returns:
            Result of the rollback operation
        """
        logger.info(f"Rolling back to {timestamp}")
        
        # Get all entries after timestamp
        entries = await self.undo_stack.get_stack(limit=100)
        entries_to_undo = [
            e for e in entries 
            if e.timestamp > timestamp and not e.undone
        ]
        
        # Sort by timestamp descending (newest first)
        entries_to_undo.sort(key=lambda e: e.timestamp, reverse=True)
        
        rolled_back = 0
        failed = 0
        failed_ids = []
        errors = []
        
        for entry in entries_to_undo:
            success = await self.undo_stack.undo(entry.id)
            if success:
                rolled_back += 1
            else:
                failed += 1
                failed_ids.append(entry.id)
                errors.append(f"Failed to undo {entry.id}: {entry.description}")
        
        result = RollbackResult(
            success=(failed == 0),
            entries_rolled_back=rolled_back,
            entries_failed=failed,
            failed_entry_ids=failed_ids,
            error_messages=errors
        )
        
        logger.info(
            f"Rollback complete: {rolled_back} succeeded, {failed} failed"
        )
        
        return result
    
    async def rollback_session(self, session_id: str) -> RollbackResult:
        """
        Undo all operations in a specific session.
        
        Args:
            session_id: The session to rollback
            
        Returns:
            Result of the rollback operation
        """
        logger.info(f"Rolling back session {session_id}")
        
        # Get all entries for the session
        entries = await self.undo_stack.get_stack(limit=100)
        session_entries = [
            e for e in entries 
            if e.session_id == session_id and not e.undone
        ]
        
        # Sort by timestamp descending
        session_entries.sort(key=lambda e: e.timestamp, reverse=True)
        
        rolled_back = 0
        failed = 0
        failed_ids = []
        errors = []
        
        for entry in session_entries:
            success = await self.undo_stack.undo(entry.id)
            if success:
                rolled_back += 1
            else:
                failed += 1
                failed_ids.append(entry.id)
                errors.append(f"Failed to undo {entry.id}: {entry.description}")
        
        return RollbackResult(
            success=(failed == 0),
            entries_rolled_back=rolled_back,
            entries_failed=failed,
            failed_entry_ids=failed_ids,
            error_messages=errors
        )
    
    async def rollback_operation_type(
        self, 
        operation_type: OperationType,
        limit: int = 10
    ) -> RollbackResult:
        """
        Undo all operations of a specific type.
        
        Args:
            operation_type: Type of operations to undo
            limit: Maximum number of operations to undo
            
        Returns:
            Result of the rollback operation
        """
        logger.info(f"Rolling back {limit} {operation_type.value} operations")
        
        entries = await self.undo_stack.get_stack(limit=100)
        type_entries = [
            e for e in entries 
            if e.operation_type == operation_type and not e.undone
        ][:limit]
        
        rolled_back = 0
        failed = 0
        failed_ids = []
        errors = []
        
        for entry in type_entries:
            success = await self.undo_stack.undo(entry.id)
            if success:
                rolled_back += 1
            else:
                failed += 1
                failed_ids.append(entry.id)
                errors.append(f"Failed to undo {entry.id}")
        
        return RollbackResult(
            success=(failed == 0),
            entries_rolled_back=rolled_back,
            entries_failed=failed,
            failed_entry_ids=failed_ids,
            error_messages=errors
        )
    
    async def preview_undo(self, entry_id: str) -> Optional[UndoPreview]:
        """
        Show what would be undone without doing it.
        
        Args:
            entry_id: ID of the entry to preview
            
        Returns:
            Preview of the undo operation, or None if entry not found
        """
        entry = await self.undo_stack.get_entry(entry_id)
        
        if not entry:
            return None
        
        preview = UndoPreview(
            entry_id=entry.id,
            operation_type=entry.operation_type,
            description=entry.description,
            timestamp=entry.timestamp
        )
        
        # Check if already undone
        if entry.undone:
            preview.mark_unsafe("This operation has already been undone")
            return preview
        
        # Build preview based on operation type
        if entry.operation_type == OperationType.FILE_WRITE:
            preview.affected_files.append(entry.file_path or "unknown")
            if entry.backup_path:
                preview.will_restore_file = entry.backup_path
            else:
                preview.mark_unsafe("No backup available for file restoration")
                
        elif entry.operation_type == OperationType.FILE_DELETE:
            preview.affected_files.append(entry.file_path or "unknown")
            if entry.backup_path:
                preview.will_restore_file = entry.backup_path
            else:
                preview.mark_unsafe("No backup available - file cannot be restored")
                
        elif entry.operation_type == OperationType.FILE_MOVE:
            if entry.original_path:
                preview.affected_files.append(entry.original_path)
            if entry.destination_path:
                preview.affected_files.append(entry.destination_path)
            preview.add_warning("File will be moved back to original location")
            
        elif entry.operation_type == OperationType.DB_CREATE:
            if entry.table_name:
                preview.affected_tables.append(entry.table_name)
            if entry.record_id:
                preview.will_delete_record = entry.record_id
                preview.affected_records.append(entry.record_id)
                
        elif entry.operation_type == OperationType.DB_UPDATE:
            if entry.table_name:
                preview.affected_tables.append(entry.table_name)
            if entry.record_id:
                preview.affected_records.append(entry.record_id)
            if entry.old_data:
                preview.will_restore_data = entry.old_data
            else:
                preview.mark_unsafe("No previous data snapshot available")
                
        elif entry.operation_type == OperationType.DB_DELETE:
            if entry.table_name:
                preview.affected_tables.append(entry.table_name)
            if entry.old_data:
                preview.will_restore_data = entry.old_data
            else:
                preview.mark_unsafe("No record snapshot available for recreation")
                
        elif entry.operation_type == OperationType.GIT_COMMIT:
            if entry.git_ref:
                preview.will_revert_git = entry.git_ref
                preview.add_warning(
                    f"Will create a revert commit for {entry.git_ref}"
                )
            else:
                preview.mark_unsafe("No git reference available for revert")
                
        elif entry.operation_type == OperationType.COMMAND_EXEC:
            preview.mark_unsafe("Command execution cannot be automatically undone")
        
        # Check for dependent entries
        await self._check_dependencies(entry, preview)
        
        return preview
    
    async def preview_rollback_to_point(
        self, 
        timestamp: datetime
    ) -> list[UndoPreview]:
        """
        Preview all operations that would be undone in a rollback to point.
        
        Args:
            timestamp: The point to rollback to
            
        Returns:
            List of previews for all affected operations
        """
        entries = await self.undo_stack.get_stack(limit=100)
        entries_to_undo = [
            e for e in entries 
            if e.timestamp > timestamp and not e.undone
        ]
        
        entries_to_undo.sort(key=lambda e: e.timestamp, reverse=True)
        
        previews = []
        for entry in entries_to_undo:
            preview = await self.preview_undo(entry.id)
            if preview:
                previews.append(preview)
        
        return previews
    
    async def _check_dependencies(
        self, 
        entry: UndoEntry, 
        preview: UndoPreview
    ) -> None:
        """
        Check for entries that depend on this one.
        
        If other operations were performed after this one on the same
        resource, undoing this operation might cause inconsistencies.
        """
        entries = await self.undo_stack.get_stack(limit=100)
        
        for other in entries:
            if other.id == entry.id or other.undone:
                continue
                
            # Check for overlapping file operations
            if entry.file_path and other.file_path == entry.file_path:
                if other.timestamp > entry.timestamp:
                    preview.dependent_entries.append(other.id)
                    preview.add_warning(
                        f"Later operation {other.id} also affects {entry.file_path}"
                    )
            
            # Check for overlapping record operations
            if (entry.table_name and entry.record_id and 
                other.table_name == entry.table_name and 
                other.record_id == entry.record_id):
                if other.timestamp > entry.timestamp:
                    preview.dependent_entries.append(other.id)
                    preview.add_warning(
                        f"Later operation {other.id} also affects "
                        f"{entry.table_name}.{entry.record_id}"
                    )
        
        if preview.dependent_entries:
            preview.add_warning(
                "Consider undoing dependent operations first (newest to oldest)"
            )
