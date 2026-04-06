"""
KORTEX File Watcher
Real-time file system monitoring using watchdog.

⚠️ NOTE: Watchdog can be resource-intensive on large directories.
   For system-wide file search, consider using Everything (voidtools.com).
"""

import os
import asyncio
import logging
from pathlib import Path
from typing import Optional, List, Set, Dict, Any
from datetime import datetime
import threading
import queue

try:
    from watchdog.observers import Observer
    from watchdog.events import (
        FileSystemEventHandler,
        FileCreatedEvent,
        FileDeletedEvent,
        FileModifiedEvent,
        FileMovedEvent,
        DirCreatedEvent,
        DirDeletedEvent,
        DirMovedEvent
    )
    WATCHDOG_AVAILABLE = True
except ImportError:
    WATCHDOG_AVAILABLE = False
    # Provide dummy classes to avoid NameErrors if watchdog is missing
    class FileSystemEventHandler: pass
    class FileCreatedEvent: pass
    class FileDeletedEvent: pass
    class FileModifiedEvent: pass
    class FileMovedEvent: pass
    class DirCreatedEvent: pass
    class DirDeletedEvent: pass
    class DirMovedEvent: pass

from sqlalchemy import select, update, delete

from .models import IndexedFile
from .database import get_session
from .file_index import (
    get_file_category,
    should_skip_directory,
    should_skip_file,
    hash_file_content
)

logger = logging.getLogger(__name__)

# Configuration - can be overridden via environment or settings
MAX_WATCHED_PATHS = int(os.environ.get('KORTEX_MAX_WATCH_PATHS', 10))
ALLOW_ROOT_WATCH = os.environ.get('KORTEX_ALLOW_ROOT_WATCH', 'true').lower() == 'true'


class FileEventHandler(FileSystemEventHandler):
    """
    Handler for file system events.
    Queues events for async processing.
    """
    
    def __init__(self, event_queue: queue.Queue, watched_path: str):
        super().__init__()
        self.event_queue = event_queue
        self.watched_path = watched_path
        self._debounce_events: Dict[str, datetime] = {}
        self._debounce_interval = 1.0  # seconds
        
    def _should_process(self, path: str) -> bool:
        """Check if we should process this path (debounce)."""
        now = datetime.utcnow()
        last_seen = self._debounce_events.get(path)
        
        if last_seen and (now - last_seen).total_seconds() < self._debounce_interval:
            return False
        
        self._debounce_events[path] = now
        
        # Cleanup old entries periodically
        if len(self._debounce_events) > 10000:
            cutoff = now.timestamp() - 60  # Keep last minute
            self._debounce_events = {
                k: v for k, v in self._debounce_events.items()
                if v.timestamp() > cutoff
            }
        
        return True
    
    def _is_valid_path(self, path: str) -> bool:
        """Check if path should be indexed."""
        p = Path(path)
        
        # Skip directories we don't want
        for part in p.parts:
            if should_skip_directory(part):
                return False
        
        # Skip certain files
        if p.is_file():
            if should_skip_file(p.name, p.suffix):
                return False
        
        return True
    
    def on_created(self, event):
        """Handle file/directory creation."""
        if not self._is_valid_path(event.src_path):
            return
        if not self._should_process(event.src_path):
            return
            
        self.event_queue.put({
            'type': 'created',
            'path': event.src_path,
            'is_directory': event.is_directory,
            'timestamp': datetime.utcnow()
        })
    
    def on_deleted(self, event):
        """Handle file/directory deletion."""
        if not self._is_valid_path(event.src_path):
            return
        if not self._should_process(event.src_path):
            return
            
        self.event_queue.put({
            'type': 'deleted',
            'path': event.src_path,
            'is_directory': event.is_directory,
            'timestamp': datetime.utcnow()
        })
    
    def on_modified(self, event):
        """Handle file modification."""
        if event.is_directory:
            return  # Skip directory modifications
        if not self._is_valid_path(event.src_path):
            return
        if not self._should_process(event.src_path):
            return
            
        self.event_queue.put({
            'type': 'modified',
            'path': event.src_path,
            'is_directory': False,
            'timestamp': datetime.utcnow()
        })
    
    def on_moved(self, event):
        """Handle file/directory move/rename."""
        # Handle as delete + create
        if self._is_valid_path(event.src_path) and self._should_process(event.src_path):
            self.event_queue.put({
                'type': 'deleted',
                'path': event.src_path,
                'is_directory': event.is_directory,
                'timestamp': datetime.utcnow()
            })
        
        if self._is_valid_path(event.dest_path) and self._should_process(event.dest_path):
            self.event_queue.put({
                'type': 'created',
                'path': event.dest_path,
                'is_directory': event.is_directory,
                'timestamp': datetime.utcnow()
            })


class FileWatcher:
    """
    Watches directories for file changes and updates the index.
    
    ⚠️ WARNING: Watchdog is resource-intensive!
    - Only use for PROJECT directories, not entire drives
    - Maximum 5 paths allowed
    - For system-wide search, use Everything instead
    """
    
    def __init__(self, allow_root_watch: bool = None):
        """
        Initialize FileWatcher.
        
        Args:
            allow_root_watch: Allow watching drive roots. 
                              Defaults to KORTEX_ALLOW_ROOT_WATCH env var (true by default).
        """
        if not WATCHDOG_AVAILABLE:
            raise RuntimeError("watchdog library not installed. Run: pip install watchdog")
        
        self._observer: Optional[Observer] = None
        self._event_queue: queue.Queue = queue.Queue()
        self._handlers: Dict[str, FileEventHandler] = {}
        self._running = False
        self._process_task: Optional[asyncio.Task] = None
        self._allow_root_watch = allow_root_watch if allow_root_watch is not None else ALLOW_ROOT_WATCH
    
    def _is_safe_to_watch(self, path: str, force: bool = False) -> tuple[bool, str]:
        """
        Check if a path is safe to watch.
        Returns (is_safe, reason).
        
        Args:
            path: Path to check
            force: If True, skip safety checks (user explicitly wants this)
        """
        p = Path(path)
        
        # Check drive roots - warn but allow if configured
        is_root = len(p.parts) <= 1 or (len(p.parts) == 2 and p.parts[1] == '')
        if is_root:
            if force or self._allow_root_watch:
                logger.warning(f"Watching drive root '{path}' - this may use significant resources")
                return True, f"Watching root (resource warning)"
            else:
                return False, f"Root watching disabled. Set KORTEX_ALLOW_ROOT_WATCH=true or use force=True."
        
        # Warn about system directories but allow if forced
        system_paths = ['Windows', 'Program Files', 'Program Files (x86)', 
                       'ProgramData', '$Recycle.Bin', 'System Volume Information']
        for part in p.parts:
            if part in system_paths:
                if force:
                    logger.warning(f"Watching system directory '{path}'")
                    return True, "Watching system directory (forced)"
                else:
                    return False, f"System directory '{part}'. Use force=True to override."
        
        # Check capacity
        if len(self._handlers) >= MAX_WATCHED_PATHS:
            return False, f"Maximum {MAX_WATCHED_PATHS} watched paths reached. Set KORTEX_MAX_WATCH_PATHS to increase."
        
        return True, "OK"
        
    async def start(self, paths: List[str] = None, force: bool = False):
        """
        Start watching paths.
        
        Args:
            paths: List of paths to watch. If None, starts with no paths (add later).
            force: If True, allow watching any path including roots and system dirs.
        """
        if self._running:
            logger.warning("FileWatcher already running")
            return
        
        if paths is None:
            logger.info("FileWatcher started with no paths. Use add_watch() to add directories.")
            self._observer = Observer()
            self._observer.start()
            self._running = True
            self._process_task = asyncio.create_task(self._process_events())
            return
        
        self._observer = Observer()
        
        for path in paths:
            is_safe, reason = self._is_safe_to_watch(path, force=force)
            if not is_safe:
                logger.warning(f"Skipping {path}: {reason}")
                continue
                
            if not Path(path).exists():
                logger.warning(f"Path does not exist, skipping: {path}")
                continue
                
            try:
                handler = FileEventHandler(self._event_queue, path)
                self._handlers[path] = handler
                self._observer.schedule(handler, path, recursive=True)
                logger.info(f"Watching: {path}")
            except Exception as e:
                logger.error(f"Failed to watch {path}: {e}")
        
        self._observer.start()
        self._running = True
        
        # Start the event processor
        self._process_task = asyncio.create_task(self._process_events())
        
        logger.info(f"FileWatcher started, watching {len(self._handlers)} paths")
    
    async def stop(self):
        """Stop watching."""
        self._running = False
        
        if self._process_task:
            self._process_task.cancel()
            try:
                await self._process_task
            except asyncio.CancelledError:
                pass
        
        if self._observer:
            self._observer.stop()
            self._observer.join(timeout=5)
            self._observer = None
        
        self._handlers.clear()
        logger.info("FileWatcher stopped")
    
    def add_watch(self, path: str, force: bool = False) -> tuple[bool, str]:
        """
        Add a path to watch.
        
        Args:
            path: Directory path to watch
            force: If True, allow roots and system directories
            
        Returns (success, message).
        """
        if not self._observer:
            return False, "FileWatcher not started"
        
        if path in self._handlers:
            return False, f"Already watching: {path}"
        
        # Safety check
        is_safe, reason = self._is_safe_to_watch(path, force=force)
        if not is_safe:
            return False, reason
        
        if not Path(path).exists():
            return False, f"Path does not exist: {path}"
        
        try:
            handler = FileEventHandler(self._event_queue, path)
            self._handlers[path] = handler
            self._observer.schedule(handler, path, recursive=True)
            logger.info(f"Added watch: {path}")
            return True, f"Now watching: {path}"
        except Exception as e:
            logger.error(f"Failed to add watch {path}: {e}")
            return False, str(e)
    
    def remove_watch(self, path: str) -> bool:
        """Remove a watched path."""
        if path not in self._handlers:
            return False
        
        # Note: watchdog doesn't have a direct unschedule method
        # We'll mark it for ignore
        del self._handlers[path]
        logger.info(f"Removed watch: {path}")
        return True
    
    async def _process_events(self):
        """Process queued file events."""
        batch_timeout = 5.0  # Process batch every 5 seconds
        batch: List[Dict[str, Any]] = []
        
        while self._running:
            try:
                # Collect events
                try:
                    event = self._event_queue.get(timeout=0.1)
                    batch.append(event)
                except queue.Empty:
                    pass
                
                # Process batch if enough time has passed or batch is large
                should_process = (
                    len(batch) >= 100 or  # Large batch
                    (batch and len(batch) > 0)  # Any pending events after timeout
                )
                
                if should_process:
                    await self._process_batch(batch)
                    batch = []
                
                # Small yield to prevent CPU spinning
                await asyncio.sleep(0.01)
                
            except asyncio.CancelledError:
                # Final batch processing
                if batch:
                    await self._process_batch(batch)
                raise
            except Exception as e:
                logger.error(f"Error processing events: {e}")
                await asyncio.sleep(1)
    
    async def _process_batch(self, events: List[Dict[str, Any]]):
        """Process a batch of file events."""
        if not events:
            return
        
        # Deduplicate events
        unique_events = {}
        for event in events:
            key = (event['type'], event['path'])
            unique_events[key] = event
        
        events = list(unique_events.values())
        logger.debug(f"Processing {len(events)} file events")
        
        async with get_session() as session:
            for event in events:
                try:
                    if event['type'] == 'deleted':
                        await self._handle_delete(session, event['path'])
                    elif event['type'] in ('created', 'modified'):
                        if not event['is_directory']:
                            await self._handle_upsert(session, event['path'])
                except Exception as e:
                    logger.debug(f"Error handling {event['type']} for {event['path']}: {e}")
    
    async def _handle_delete(self, session, path: str):
        """Mark file as deleted in index."""
        await session.execute(
            update(IndexedFile)
            .where(IndexedFile.filepath == path)
            .values(exists=False, last_seen=datetime.utcnow())
        )
    
    async def _handle_upsert(self, session, filepath: str):
        """Create or update file in index."""
        import os
        import mimetypes
        
        p = Path(filepath)
        if not p.exists():
            return
        
        try:
            stat = p.stat()
        except (PermissionError, OSError):
            return
        
        # Determine drive
        drive = p.drive if p.drive else str(p.parts[0])
        
        # Build file data
        file_data = {
            'filepath': str(p),
            'filename': p.name,
            'extension': p.suffix.lower(),
            'drive': drive,
            'parent_dir': str(p.parent),
            'size_bytes': stat.st_size,
            'file_created': datetime.fromtimestamp(stat.st_ctime),
            'file_modified': datetime.fromtimestamp(stat.st_mtime),
            'last_seen': datetime.utcnow(),
            'mime_type': mimetypes.guess_type(str(p))[0],
            'file_category': get_file_category(p.suffix),
            'is_hidden': p.name.startswith('.'),
            'is_system': False,
            'exists': True
        }
        
        # Check if exists
        result = await session.execute(
            select(IndexedFile).where(IndexedFile.filepath == str(p))
        )
        existing = result.scalar_one_or_none()
        
        if existing:
            # Update
            for key, value in file_data.items():
                if key != 'filepath':
                    setattr(existing, key, value)
        else:
            # Insert
            session.add(IndexedFile(**file_data))
    
    @property
    def is_running(self) -> bool:
        """Check if watcher is running."""
        return self._running
    
    @property
    def watched_paths(self) -> List[str]:
        """Get list of watched paths."""
        return list(self._handlers.keys())


# Global watcher instance
_file_watcher: Optional[FileWatcher] = None


def get_file_watcher() -> FileWatcher:
    """Get or create the global file watcher."""
    global _file_watcher
    if _file_watcher is None:
        _file_watcher = FileWatcher()
    return _file_watcher


async def start_file_watcher(paths: List[str] = None):
    """Start the global file watcher."""
    watcher = get_file_watcher()
    await watcher.start(paths)


async def stop_file_watcher():
    """Stop the global file watcher."""
    global _file_watcher
    if _file_watcher:
        await _file_watcher.stop()
        _file_watcher = None
