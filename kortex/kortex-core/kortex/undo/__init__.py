"""
KORTEX Undo Stack System

Provides comprehensive undo capabilities for all mutating operations:
- Database operations (create, update, delete)
- File operations (write, delete, move)
- Git operations
- Command execution

Features:
- 24-hour retention with max 100 operations per session
- Selective undo (not just LIFO)
- File backups before writes
- Preview before undo
"""

from .models import OperationType, UndoEntry
from .snapshots import SnapshotManager
from .stack import UndoStack
from .rollback import RollbackEngine, UndoPreview

__all__ = [
    "OperationType",
    "UndoEntry",
    "SnapshotManager",
    "UndoStack",
    "RollbackEngine",
    "UndoPreview",
]
