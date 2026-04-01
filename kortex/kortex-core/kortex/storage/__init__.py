"""
Kortex Storage Module
Handles persistence, brain.md generation, personality system, and SQLite database.
"""

from .personalities import (
    PersonalityPreset,
    PRESETS,
    get_personality,
    format_response,
    get_time_of_day,
)
from .brain_writer import BrainWriter
from .brain_reader import BrainReader
from .database import (
    get_engine,
    get_session_factory,
    get_session,
    init_database,
    DatabaseManager,
)
from .models import (
    Base,
    Project,
    Problem,
    Workflow,
    Decision,
    Task,
    Document,
    UndoOperation,
    AuditLog,
    Personality,
    IndexedFile,
    FileScanJob,
)
from .crud import (
    RestrictDeleteError,
    ProjectCRUD,
    ProblemCRUD,
    WorkflowCRUD,
    DecisionCRUD,
    TaskCRUD,
    DocumentCRUD,
    UndoOperationCRUD,
    AuditLogCRUD,
    PersonalityCRUD,
)
from .chroma import ChromaClient, chroma_client
from .file_index import FileIndexer, FileSearcher
from .file_watcher import FileWatcher, get_file_watcher, start_file_watcher, stop_file_watcher

__all__ = [
    # Legacy personality system
    'PersonalityPreset',
    'PRESETS',
    'get_personality',
    'format_response',
    'get_time_of_day',
    'BrainWriter',
    'BrainReader',
    # Database
    'get_engine',
    'get_session_factory',
    'get_session',
    'init_database',
    'DatabaseManager',
    # Models
    'Base',
    'Project',
    'Problem',
    'Workflow',
    'Decision',
    'Task',
    'Document',
    'UndoOperation',
    'AuditLog',
    'Personality',
    'IndexedFile',
    'FileScanJob',
    # CRUD
    'RestrictDeleteError',
    'ProjectCRUD',
    'ProblemCRUD',
    'WorkflowCRUD',
    'DecisionCRUD',
    'TaskCRUD',
    'DocumentCRUD',
    'UndoOperationCRUD',
    'AuditLogCRUD',
    'PersonalityCRUD',
    # ChromaDB
    'ChromaClient',
    'chroma_client',
    # File Index
    'FileIndexer',
    'FileSearcher',
    'FileWatcher',
    'get_file_watcher',
    'start_file_watcher',
    'stop_file_watcher',
]
