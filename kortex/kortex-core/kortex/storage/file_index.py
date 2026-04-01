"""
KORTEX File Index System
Full-system file memory for complete knowledge of all drives.
"""

import os
import asyncio
import hashlib
import mimetypes
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any, AsyncGenerator
import logging

from sqlalchemy import select, update, delete, func, or_, and_
from sqlalchemy.ext.asyncio import AsyncSession

from .models import IndexedFile, FileScanJob
from .database import get_session

logger = logging.getLogger(__name__)

# File categories based on extension
CATEGORY_MAP = {
    # Code
    'code': {'.py', '.js', '.ts', '.jsx', '.tsx', '.java', '.c', '.cpp', '.h', '.hpp',
             '.cs', '.go', '.rs', '.rb', '.php', '.swift', '.kt', '.scala', '.r',
             '.sql', '.sh', '.bash', '.ps1', '.bat', '.cmd', '.vue', '.svelte'},
    # Documents
    'document': {'.txt', '.md', '.rst', '.doc', '.docx', '.pdf', '.odt', '.rtf',
                 '.tex', '.epub', '.mobi'},
    # Images
    'image': {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.svg', '.ico', '.webp',
              '.tiff', '.psd', '.ai', '.raw', '.heic'},
    # Video
    'video': {'.mp4', '.avi', '.mkv', '.mov', '.wmv', '.flv', '.webm', '.m4v',
              '.mpeg', '.mpg', '.3gp'},
    # Audio
    'audio': {'.mp3', '.wav', '.flac', '.aac', '.ogg', '.wma', '.m4a', '.opus'},
    # Archives
    'archive': {'.zip', '.rar', '.7z', '.tar', '.gz', '.bz2', '.xz', '.iso'},
    # Data
    'data': {'.json', '.xml', '.yaml', '.yml', '.csv', '.tsv', '.parquet',
             '.sqlite', '.db', '.xlsx', '.xls'},
    # Config
    'config': {'.ini', '.cfg', '.conf', '.env', '.toml', '.properties',
               '.gitignore', '.dockerignore', '.editorconfig'},
}

# Directories to skip during scanning
SKIP_DIRECTORIES = {
    # System directories
    '$Recycle.Bin', '$RECYCLE.BIN', 'System Volume Information',
    'Windows', 'Program Files', 'Program Files (x86)', 'ProgramData',
    'Recovery', 'PerfLogs',
    # Development artifacts
    'node_modules', '__pycache__', '.git', '.svn', '.hg',
    'venv', '.venv', 'env', '.env', 'virtualenv',
    '.tox', '.nox', '.pytest_cache', '.mypy_cache',
    'dist', 'build', 'target', 'out', 'bin', 'obj',
    '.next', '.nuxt', '.output',
    # IDE/Editor
    '.idea', '.vscode', '.vs',
    # Package managers
    '.npm', '.yarn', '.pnpm-store',
    # Cache directories
    '.cache', 'Cache', 'CachedData',
}

# File extensions to skip
SKIP_EXTENSIONS = {
    '.tmp', '.temp', '.swp', '.swo', '.bak', '.log',
    '.pyc', '.pyo', '.class', '.o', '.obj', '.dll', '.exe', '.so',
    '.lock', '.pid',
}


def get_file_category(extension: str) -> str:
    """Determine file category from extension."""
    ext_lower = extension.lower()
    for category, extensions in CATEGORY_MAP.items():
        if ext_lower in extensions:
            return category
    return 'other'


def should_skip_directory(dir_name: str) -> bool:
    """Check if directory should be skipped."""
    return dir_name in SKIP_DIRECTORIES or dir_name.startswith('.')


def should_skip_file(filename: str, extension: str) -> bool:
    """Check if file should be skipped."""
    if extension.lower() in SKIP_EXTENSIONS:
        return True
    if filename.startswith('.'):
        return True
    return False


async def hash_file_content(filepath: Path, chunk_size: int = 65536) -> Optional[str]:
    """
    Compute SHA-256 hash of file content.
    Only hash first 1MB for large files to save time.
    """
    try:
        hasher = hashlib.sha256()
        bytes_read = 0
        max_bytes = 1024 * 1024  # 1MB limit
        
        with open(filepath, 'rb') as f:
            while chunk := f.read(chunk_size):
                hasher.update(chunk)
                bytes_read += len(chunk)
                if bytes_read >= max_bytes:
                    break
        
        return hasher.hexdigest()
    except Exception:
        return None


class FileIndexer:
    """
    Indexes files across all drives for full system memory.
    """
    
    def __init__(self, session: AsyncSession):
        self.session = session
        self._cancelled = False
        
    async def get_available_drives(self) -> List[str]:
        """Get list of available drives on Windows."""
        drives = []
        if os.name == 'nt':  # Windows
            import string
            for letter in string.ascii_uppercase:
                drive = f"{letter}:\\"
                if os.path.exists(drive):
                    drives.append(drive)
        else:  # Linux/Mac
            drives = ['/']
            # Add common mount points
            for mount in ['/home', '/mnt', '/media']:
                if os.path.exists(mount):
                    drives.append(mount)
        return drives
    
    async def create_scan_job(self, target_path: str) -> FileScanJob:
        """Create a new scan job."""
        job = FileScanJob(
            target_path=target_path,
            status='pending'
        )
        self.session.add(job)
        await self.session.commit()
        await self.session.refresh(job)
        return job
    
    async def scan_directory(
        self,
        root_path: str,
        job_id: Optional[str] = None,
        compute_hash: bool = False,
        batch_size: int = 100
    ) -> Dict[str, int]:
        """
        Scan a directory and index all files.
        
        Args:
            root_path: Root directory to scan
            job_id: Optional scan job ID for progress tracking
            compute_hash: Whether to compute content hashes
            batch_size: Number of files to batch before commit
            
        Returns:
            Stats dict with counts
        """
        stats = {
            'files_found': 0,
            'files_indexed': 0,
            'files_skipped': 0,
            'errors': 0
        }
        
        root = Path(root_path)
        if not root.exists():
            logger.error(f"Path does not exist: {root_path}")
            return stats
        
        # Determine drive letter
        drive = root.drive if root.drive else str(root.parts[0])
        
        # Update job status
        if job_id:
            await self.session.execute(
                update(FileScanJob)
                .where(FileScanJob.id == job_id)
                .values(status='running', started_at=datetime.utcnow())
            )
            await self.session.commit()
        
        batch = []
        
        try:
            for dirpath, dirnames, filenames in os.walk(root_path):
                if self._cancelled:
                    break
                    
                # Filter out directories to skip
                dirnames[:] = [d for d in dirnames if not should_skip_directory(d)]
                
                for filename in filenames:
                    if self._cancelled:
                        break
                        
                    stats['files_found'] += 1
                    
                    try:
                        filepath = Path(dirpath) / filename
                        extension = filepath.suffix
                        
                        # Skip certain files
                        if should_skip_file(filename, extension):
                            stats['files_skipped'] += 1
                            continue
                        
                        # Get file stats
                        try:
                            file_stat = filepath.stat()
                        except (PermissionError, OSError):
                            stats['files_skipped'] += 1
                            continue
                        
                        # Build indexed file record
                        indexed_file = IndexedFile(
                            filepath=str(filepath),
                            filename=filename,
                            extension=extension.lower(),
                            drive=drive,
                            parent_dir=dirpath,
                            size_bytes=file_stat.st_size,
                            file_created=datetime.fromtimestamp(file_stat.st_ctime),
                            file_modified=datetime.fromtimestamp(file_stat.st_mtime),
                            mime_type=mimetypes.guess_type(str(filepath))[0],
                            file_category=get_file_category(extension),
                            is_hidden=filename.startswith('.'),
                            is_system=False,
                            exists=True
                        )
                        
                        # Optionally compute hash
                        if compute_hash and file_stat.st_size < 10 * 1024 * 1024:  # < 10MB
                            indexed_file.content_hash = await hash_file_content(filepath)
                        
                        batch.append(indexed_file)
                        stats['files_indexed'] += 1
                        
                        # Batch insert
                        if len(batch) >= batch_size:
                            await self._batch_upsert(batch)
                            batch = []
                            
                            # Update job progress
                            if job_id:
                                await self.session.execute(
                                    update(FileScanJob)
                                    .where(FileScanJob.id == job_id)
                                    .values(
                                        files_found=stats['files_found'],
                                        files_indexed=stats['files_indexed'],
                                        files_skipped=stats['files_skipped']
                                    )
                                )
                                await self.session.commit()
                                
                    except Exception as e:
                        stats['errors'] += 1
                        logger.debug(f"Error indexing {filename}: {e}")
            
            # Final batch
            if batch:
                await self._batch_upsert(batch)
                
            # Update job completion
            if job_id:
                await self.session.execute(
                    update(FileScanJob)
                    .where(FileScanJob.id == job_id)
                    .values(
                        status='completed',
                        completed_at=datetime.utcnow(),
                        files_found=stats['files_found'],
                        files_indexed=stats['files_indexed'],
                        files_skipped=stats['files_skipped'],
                        errors_count=stats['errors']
                    )
                )
                await self.session.commit()
                
        except Exception as e:
            logger.error(f"Scan failed: {e}")
            if job_id:
                await self.session.execute(
                    update(FileScanJob)
                    .where(FileScanJob.id == job_id)
                    .values(status='failed', error_message=str(e))
                )
                await self.session.commit()
            raise
        
        return stats
    
    async def _batch_upsert(self, files: List[IndexedFile]):
        """Upsert a batch of files (insert or update on conflict)."""
        for f in files:
            # Check if exists
            existing = await self.session.execute(
                select(IndexedFile).where(IndexedFile.filepath == f.filepath)
            )
            existing_file = existing.scalar_one_or_none()
            
            if existing_file:
                # Update existing
                existing_file.filename = f.filename
                existing_file.extension = f.extension
                existing_file.size_bytes = f.size_bytes
                existing_file.file_modified = f.file_modified
                existing_file.last_seen = datetime.utcnow()
                existing_file.exists = True
                existing_file.mime_type = f.mime_type
                existing_file.file_category = f.file_category
                if f.content_hash:
                    existing_file.content_hash = f.content_hash
            else:
                # Insert new
                self.session.add(f)
        
        await self.session.commit()
    
    async def scan_all_drives(
        self,
        compute_hash: bool = False
    ) -> Dict[str, Dict[str, int]]:
        """Scan all available drives."""
        drives = await self.get_available_drives()
        results = {}
        
        for drive in drives:
            logger.info(f"Scanning drive: {drive}")
            job = await self.create_scan_job(drive)
            try:
                stats = await self.scan_directory(
                    drive,
                    job_id=job.id,
                    compute_hash=compute_hash
                )
                results[drive] = stats
            except Exception as e:
                logger.error(f"Failed to scan {drive}: {e}")
                results[drive] = {'error': str(e)}
        
        return results
    
    def cancel(self):
        """Cancel ongoing scan."""
        self._cancelled = True


class FileSearcher:
    """
    Search indexed files.
    """
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def search(
        self,
        query: Optional[str] = None,
        extension: Optional[str] = None,
        category: Optional[str] = None,
        drive: Optional[str] = None,
        min_size: Optional[int] = None,
        max_size: Optional[int] = None,
        modified_after: Optional[datetime] = None,
        modified_before: Optional[datetime] = None,
        limit: int = 100,
        offset: int = 0,
        include_deleted: bool = False
    ) -> List[IndexedFile]:
        """
        Search indexed files with filters.
        
        Args:
            query: Search in filename (partial match)
            extension: Filter by extension (e.g., '.py')
            category: Filter by category (code, document, etc.)
            drive: Filter by drive letter
            min_size: Minimum file size in bytes
            max_size: Maximum file size in bytes
            modified_after: Files modified after this date
            modified_before: Files modified before this date
            limit: Maximum results to return
            offset: Pagination offset
            include_deleted: Include files marked as deleted
            
        Returns:
            List of matching IndexedFile records
        """
        stmt = select(IndexedFile)
        
        conditions = []
        
        if not include_deleted:
            conditions.append(IndexedFile.exists == True)
        
        if query:
            conditions.append(IndexedFile.filename.ilike(f'%{query}%'))
        
        if extension:
            ext = extension if extension.startswith('.') else f'.{extension}'
            conditions.append(IndexedFile.extension == ext.lower())
        
        if category:
            conditions.append(IndexedFile.file_category == category)
        
        if drive:
            conditions.append(IndexedFile.drive == drive)
        
        if min_size is not None:
            conditions.append(IndexedFile.size_bytes >= min_size)
        
        if max_size is not None:
            conditions.append(IndexedFile.size_bytes <= max_size)
        
        if modified_after:
            conditions.append(IndexedFile.file_modified >= modified_after)
        
        if modified_before:
            conditions.append(IndexedFile.file_modified <= modified_before)
        
        if conditions:
            stmt = stmt.where(and_(*conditions))
        
        stmt = stmt.order_by(IndexedFile.file_modified.desc())
        stmt = stmt.limit(limit).offset(offset)
        
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
    
    async def search_by_content_hash(self, content_hash: str) -> List[IndexedFile]:
        """Find files with the same content hash (duplicates)."""
        stmt = select(IndexedFile).where(
            IndexedFile.content_hash == content_hash,
            IndexedFile.exists == True
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
    
    async def get_stats(self) -> Dict[str, Any]:
        """Get file index statistics."""
        # Total files
        total = await self.session.execute(
            select(func.count(IndexedFile.id)).where(IndexedFile.exists == True)
        )
        total_count = total.scalar()
        
        # By category
        category_stats = await self.session.execute(
            select(
                IndexedFile.file_category,
                func.count(IndexedFile.id)
            )
            .where(IndexedFile.exists == True)
            .group_by(IndexedFile.file_category)
        )
        
        # By drive
        drive_stats = await self.session.execute(
            select(
                IndexedFile.drive,
                func.count(IndexedFile.id),
                func.sum(IndexedFile.size_bytes)
            )
            .where(IndexedFile.exists == True)
            .group_by(IndexedFile.drive)
        )
        
        # By extension (top 20)
        ext_stats = await self.session.execute(
            select(
                IndexedFile.extension,
                func.count(IndexedFile.id)
            )
            .where(IndexedFile.exists == True)
            .group_by(IndexedFile.extension)
            .order_by(func.count(IndexedFile.id).desc())
            .limit(20)
        )
        
        return {
            'total_files': total_count,
            'by_category': {row[0]: row[1] for row in category_stats},
            'by_drive': {row[0]: {'count': row[1], 'size_bytes': row[2] or 0} for row in drive_stats},
            'top_extensions': {row[0]: row[1] for row in ext_stats}
        }
    
    async def find_recent(self, days: int = 7, limit: int = 100) -> List[IndexedFile]:
        """Find recently modified files."""
        from datetime import timedelta
        cutoff = datetime.utcnow() - timedelta(days=days)
        
        stmt = select(IndexedFile).where(
            IndexedFile.exists == True,
            IndexedFile.file_modified >= cutoff
        ).order_by(IndexedFile.file_modified.desc()).limit(limit)
        
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
    
    async def find_large_files(self, min_size_mb: int = 100, limit: int = 100) -> List[IndexedFile]:
        """Find large files."""
        min_bytes = min_size_mb * 1024 * 1024
        
        stmt = select(IndexedFile).where(
            IndexedFile.exists == True,
            IndexedFile.size_bytes >= min_bytes
        ).order_by(IndexedFile.size_bytes.desc()).limit(limit)
        
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


# Singleton for easy access
_file_indexer: Optional[FileIndexer] = None
_file_searcher: Optional[FileSearcher] = None


async def get_file_indexer() -> FileIndexer:
    """Get file indexer instance."""
    global _file_indexer
    async with get_session() as session:
        return FileIndexer(session)


async def get_file_searcher() -> FileSearcher:
    """Get file searcher instance."""
    global _file_searcher
    async with get_session() as session:
        return FileSearcher(session)
