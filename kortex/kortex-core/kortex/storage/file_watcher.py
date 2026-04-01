"""
KORTEX File Watcher
Real-time file system monitoring using watchdog.
"""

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
    """
    
    def __init__(self):
        if not WATCHDOG_AVAILABLE:
            raise RuntimeError("watchdog library not installed. Run: pip install watchdog")
        
        self._observer: Optional[Observer] = None
        self._event_queue: queue.Queue = queue.Queue()
        self._handlers: Dict[str, FileEventHandler] = {}
        self._running = False
        self._process_task: Optional[asyncio.Task] = None
        
    async def start(self, paths: List[str] = None):
        """
        Start watching paths.
        
        Args:
            paths: List of paths to watch. If None, watches common user directories.
        """
        if self._running:
            logger.warning("FileWatcher already running")
            return
        
        if paths is None:
            # Default to user directories
            import os
            paths = []
            home = Path.home()
            
            # Add common directories
            for subdir in ['Documents', 'Downloads', 'Desktop', 'Projects', 'Code', 'dev']:
                path = home / subdir
                if path.exists():
                    paths.append(str(path))
            
            # Also try to add the current user's common code directories
            if not paths:
                paths.append(str(home))
        
        self._observer = Observer()
        
        for path in paths:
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
        
        if not self._handlers:
            logger.warning("No valid paths to watch")
            return
        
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
    
    def add_watch(self, path: str) -> bool:
        """Add a path to watch."""
        if not self._observer:
            logger.warning("FileWatcher not started")
            return False
        
        if path in self._handlers:
            logger.warning(f"Already watching: {path}")
            return False
        
        if not Path(path).exists():
            logger.warning(f"Path does not exist: {path}")
            return False
        
        try:
            handler = FileEventHandler(self._event_queue, path)
            self._handlers[path] = handler
            self._observer.schedule(handler, path, recursive=True)
            logger.info(f"Added watch: {path}")
            return True
        except Exception as e:
            logger.error(f"Failed to add watch {path}: {e}")
            return False
    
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
            
            await session.commit()
    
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
