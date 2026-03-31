"""
Undo stack implementation.

Provides the core undo functionality including:
- Recording operations for potential undo
- Executing undo operations
- Managing the undo stack (pruning, limits)
"""

import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Any, Protocol
from uuid import uuid4

from .models import OperationType, UndoEntry
from .snapshots import SnapshotManager

logger = logging.getLogger(__name__)


class DatabaseSession(Protocol):
    """Protocol for database session operations."""
    
    async def add(self, obj: Any) -> None: ...
    async def commit(self) -> None: ...
    async def get(self, model: type, id: str) -> Optional[Any]: ...
    async def delete(self, obj: Any) -> None: ...
    async def execute(self, query: Any) -> Any: ...


class UndoStack:
    """
    Manages the undo stack for all operations.
    
    Features:
    - Records all mutating operations
    - Supports selective undo (not just LIFO)
    - Maintains max 100 entries per session
    - 24-hour retention
    """
    
    def __init__(
        self, 
        db_session: DatabaseSession, 
        snapshot_manager: SnapshotManager,
        session_id: Optional[str] = None
    ):
        """
        Initialize the undo stack.
        
        Args:
            db_session: Database session for persistence
            snapshot_manager: Manager for file/data snapshots
            session_id: Optional session identifier
        """
        self.db = db_session
        self.snapshots = snapshot_manager
        self.session_id = session_id or str(uuid4())
        self.max_entries = 100
        self.retention_hours = 24
        
        # In-memory cache of recent entries for fast access
        self._cache: list[UndoEntry] = []
        self._cache_dirty = True


    async def record(
        self, 
        operation: OperationType, 
        description: str,
        **kwargs
    ) -> str:
        """
        Record an operation for potential undo.
        
        Args:
            operation: Type of operation being recorded
            description: Human-readable description
            **kwargs: Operation-specific data (file_path, table_name, etc.)
            
        Returns:
            Entry ID for the recorded operation
        """
        entry_id = str(uuid4())
        
        # Handle file operations - create backup first
        if operation in [OperationType.FILE_WRITE, OperationType.FILE_DELETE]:
            file_path = kwargs.get('file_path')
            if file_path and Path(file_path).exists():
                try:
                    kwargs['backup_path'] = await self.snapshots.create_file_backup(
                        Path(file_path)
                    )
                    logger.debug(f"Created backup for {file_path}")
                except Exception as e:
                    logger.warning(f"Failed to create backup for {file_path}: {e}")
        
        # Handle file move - backup source
        if operation == OperationType.FILE_MOVE:
            original_path = kwargs.get('original_path')
            if original_path and Path(original_path).exists():
                try:
                    kwargs['backup_path'] = await self.snapshots.create_file_backup(
                        Path(original_path)
                    )
                except Exception as e:
                    logger.warning(f"Failed to create backup for move: {e}")
        
        # Handle database operations - snapshot current data
        if operation in [OperationType.DB_UPDATE, OperationType.DB_DELETE]:
            table_name = kwargs.get('table_name')
            record_id = kwargs.get('record_id')
            if table_name and record_id:
                try:
                    current_data = await self._get_current_record(table_name, record_id)
                    if current_data:
                        kwargs['old_data'] = current_data
                except Exception as e:
                    logger.warning(f"Failed to snapshot record: {e}")
        
        # Create the undo entry
        entry = UndoEntry(
            id=entry_id,
            operation_type=operation,
            timestamp=datetime.now(),
            session_id=self.session_id,
            description=description,
            **kwargs
        )
        
        # Persist to database
        await self._save_entry(entry)
        
        # Invalidate cache
        self._cache_dirty = True
        
        # Prune old entries
        await self._prune_stack()
        
        logger.info(f"Recorded undo entry: {entry_id} - {description}")
        return entry_id
    
    async def undo(self, entry_id: str) -> bool:
        """
        Undo a specific operation.
        
        Args:
            entry_id: ID of the operation to undo
            
        Returns:
            True if undo succeeded, False otherwise
        """
        entry = await self._get_entry(entry_id)
        
        if not entry:
            logger.warning(f"Undo entry not found: {entry_id}")
            return False
            
        if entry.undone:
            logger.warning(f"Entry already undone: {entry_id}")
            return False
        
        if not entry.is_reversible():
            logger.warning(f"Entry not reversible: {entry_id}")
            return False
        
        try:
            # Execute the appropriate undo action
            if entry.operation_type == OperationType.FILE_WRITE:
                await self._undo_file_write(entry)
                
            elif entry.operation_type == OperationType.FILE_DELETE:
                await self._undo_file_delete(entry)
                
            elif entry.operation_type == OperationType.FILE_MOVE:
                await self._undo_file_move(entry)
                
            elif entry.operation_type == OperationType.DB_CREATE:
                await self._undo_db_create(entry)
                
            elif entry.operation_type == OperationType.DB_UPDATE:
                await self._undo_db_update(entry)
                
            elif entry.operation_type == OperationType.DB_DELETE:
                await self._undo_db_delete(entry)
                
            elif entry.operation_type == OperationType.GIT_COMMIT:
                await self._undo_git_commit(entry)
            
            # Mark as undone
            entry.mark_undone()
            await self._update_entry(entry)
            
            self._cache_dirty = True
            
            logger.info(f"Successfully undone: {entry_id} - {entry.description}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to undo {entry_id}: {e}")
            return False
    
    async def get_stack(
        self, 
        limit: int = 50, 
        include_undone: bool = False
    ) -> list[UndoEntry]:
        """
        Get recent undo-able operations.
        
        Args:
            limit: Maximum number of entries to return
            include_undone: Whether to include already-undone entries
            
        Returns:
            List of undo entries, newest first
        """
        if self._cache_dirty:
            await self._refresh_cache()
        
        entries = self._cache
        
        if not include_undone:
            entries = [e for e in entries if not e.undone]
        
        return entries[:limit]
    
    async def get_entry(self, entry_id: str) -> Optional[UndoEntry]:
        """
        Get a specific undo entry.
        
        Args:
            entry_id: ID of the entry
            
        Returns:
            The entry or None if not found
        """
        return await self._get_entry(entry_id)
    
    async def clear_session(self) -> int:
        """
        Clear all undo entries for current session.
        
        Returns:
            Number of entries cleared
        """
        entries = await self.get_stack(limit=self.max_entries, include_undone=True)
        session_entries = [e for e in entries if e.session_id == self.session_id]
        
        for entry in session_entries:
            await self._delete_entry(entry.id)
            
            # Clean up associated backups
            if entry.backup_path:
                try:
                    await self.snapshots.delete_backup(entry.backup_path)
                except Exception:
                    pass
        
        self._cache_dirty = True
        
        logger.info(f"Cleared {len(session_entries)} entries for session {self.session_id}")
        return len(session_entries)
    
    # ==================== Private Methods ====================
    
    async def _undo_file_write(self, entry: UndoEntry) -> None:
        """Undo a file write by restoring from backup."""
        if entry.backup_path and entry.file_path:
            await self.snapshots.restore_file(entry.backup_path, entry.file_path)
    
    async def _undo_file_delete(self, entry: UndoEntry) -> None:
        """Undo a file delete by restoring from backup."""
        if entry.backup_path and entry.file_path:
            await self.snapshots.restore_file(entry.backup_path, entry.file_path)
    
    async def _undo_file_move(self, entry: UndoEntry) -> None:
        """Undo a file move by moving back and restoring."""
        if entry.destination_path and entry.original_path:
            dest_path = Path(entry.destination_path)
            orig_path = Path(entry.original_path)
            
            # If destination exists, move it back
            if dest_path.exists():
                import shutil
                shutil.move(str(dest_path), str(orig_path))
            elif entry.backup_path:
                # Restore from backup if destination was modified/deleted
                await self.snapshots.restore_file(entry.backup_path, entry.original_path)
    
    async def _undo_db_create(self, entry: UndoEntry) -> None:
        """Undo a database create by deleting the record."""
        if entry.table_name and entry.record_id:
            await self._delete_record(entry.table_name, entry.record_id)
    
    async def _undo_db_update(self, entry: UndoEntry) -> None:
        """Undo a database update by restoring old data."""
        if entry.table_name and entry.record_id and entry.old_data:
            await self._restore_record(entry.table_name, entry.record_id, entry.old_data)
    
    async def _undo_db_delete(self, entry: UndoEntry) -> None:
        """Undo a database delete by recreating the record."""
        if entry.table_name and entry.old_data:
            await self._recreate_record(entry.table_name, entry.old_data)
    
    async def _undo_git_commit(self, entry: UndoEntry) -> None:
        """Undo a git commit by reverting."""
        if entry.git_ref:
            import subprocess
            subprocess.run(
                ["git", "revert", "--no-commit", entry.git_ref],
                check=True,
                capture_output=True
            )
    
    async def _get_current_record(
        self, 
        table_name: str, 
        record_id: str
    ) -> Optional[dict[str, Any]]:
        """Get current record data from database."""
        # This would use the actual database implementation
        # Placeholder for integration with db layer
        try:
            result = await self.db.execute(
                f"SELECT * FROM {table_name} WHERE id = :id",
                {"id": record_id}
            )
            row = result.fetchone()
            if row:
                return dict(row)
        except Exception:
            pass
        return None
    
    async def _delete_record(self, table_name: str, record_id: str) -> None:
        """Delete a record from database."""
        await self.db.execute(
            f"DELETE FROM {table_name} WHERE id = :id",
            {"id": record_id}
        )
        await self.db.commit()
    
    async def _restore_record(
        self, 
        table_name: str, 
        record_id: str, 
        data: dict[str, Any]
    ) -> None:
        """Restore a record to previous state."""
        # Build UPDATE query from data
        columns = [k for k in data.keys() if k != 'id']
        set_clause = ", ".join([f"{c} = :{c}" for c in columns])
        
        await self.db.execute(
            f"UPDATE {table_name} SET {set_clause} WHERE id = :id",
            {**data, "id": record_id}
        )
        await self.db.commit()
    
    async def _recreate_record(self, table_name: str, data: dict[str, Any]) -> None:
        """Recreate a deleted record."""
        columns = list(data.keys())
        placeholders = ", ".join([f":{c}" for c in columns])
        column_names = ", ".join(columns)
        
        await self.db.execute(
            f"INSERT INTO {table_name} ({column_names}) VALUES ({placeholders})",
            data
        )
        await self.db.commit()
    
    async def _save_entry(self, entry: UndoEntry) -> None:
        """Save an undo entry to database."""
        await self.db.add(entry)
        await self.db.commit()
    
    async def _get_entry(self, entry_id: str) -> Optional[UndoEntry]:
        """Get an entry from database."""
        return await self.db.get(UndoEntry, entry_id)
    
    async def _update_entry(self, entry: UndoEntry) -> None:
        """Update an entry in database."""
        await self.db.commit()
    
    async def _delete_entry(self, entry_id: str) -> None:
        """Delete an entry from database."""
        entry = await self._get_entry(entry_id)
        if entry:
            await self.db.delete(entry)
            await self.db.commit()
    
    async def _refresh_cache(self) -> None:
        """Refresh the in-memory cache from database."""
        # Query database for recent entries
        # This is a placeholder - actual implementation depends on ORM
        self._cache = []
        self._cache_dirty = False
    
    async def _prune_stack(self) -> None:
        """
        Prune old entries beyond max limit and retention period.
        
        Maintains:
        - Max 100 entries per session
        - 24-hour retention
        """
        cutoff = datetime.now() - timedelta(hours=self.retention_hours)
        
        # Clean up old backups
        await self.snapshots.cleanup_old_backups(self.retention_hours)
        
        # Get all entries for this session
        entries = await self.get_stack(limit=self.max_entries * 2, include_undone=True)
        session_entries = [e for e in entries if e.session_id == self.session_id]
        
        # Sort by timestamp, newest first
        session_entries.sort(key=lambda e: e.timestamp, reverse=True)
        
        # Remove entries beyond max limit
        for entry in session_entries[self.max_entries:]:
            await self._delete_entry(entry.id)
            if entry.backup_path:
                try:
                    await self.snapshots.delete_backup(entry.backup_path)
                except Exception:
                    pass
        
        # Remove entries beyond retention period
        for entry in session_entries:
            if entry.timestamp < cutoff:
                await self._delete_entry(entry.id)
                if entry.backup_path:
                    try:
                        await self.snapshots.delete_backup(entry.backup_path)
                    except Exception:
                        pass
        
        self._cache_dirty = True


class _NoopUndoStack:
    """Fallback undo stack to keep integrations functional during bootstrap."""

    async def record(self, *args, **kwargs) -> str:
        return str(uuid4())

    async def undo(self, entry_id: str) -> bool:
        return False

    async def get_stack(self, limit: int = 50, include_undone: bool = False) -> list[UndoEntry]:
        return []


# Global fallback used by features/api integrations
undo_stack = _NoopUndoStack()
