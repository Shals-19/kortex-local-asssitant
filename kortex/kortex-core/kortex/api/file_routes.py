"""
KORTEX File Index API Routes
RESTful endpoints for file indexing and search.
"""

from fastapi import APIRouter, HTTPException, Query, BackgroundTasks
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
import logging

from ..storage.database import get_session
from ..storage.file_index import FileIndexer, FileSearcher
from ..storage.models import FileScanJob

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/files", tags=["files"])


# ======================== Request/Response Models ========================

class ScanRequest(BaseModel):
    """Request to start a file scan."""
    path: str = Field(..., description="Directory path to scan")
    compute_hash: bool = Field(False, description="Compute content hashes for deduplication")


class ScanResponse(BaseModel):
    """Response for scan initiation."""
    job_id: str
    status: str
    target_path: str


class ScanJobStatus(BaseModel):
    """Status of a scan job."""
    id: str
    target_path: str
    status: str
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    files_found: int
    files_indexed: int
    files_skipped: int
    errors_count: int
    error_message: Optional[str]


class FileSearchRequest(BaseModel):
    """Search request parameters."""
    query: Optional[str] = Field(None, description="Search in filename")
    extension: Optional[str] = Field(None, description="Filter by extension (e.g., '.py')")
    category: Optional[str] = Field(None, description="Filter by category")
    drive: Optional[str] = Field(None, description="Filter by drive")
    min_size: Optional[int] = Field(None, description="Minimum file size in bytes")
    max_size: Optional[int] = Field(None, description="Maximum file size in bytes")
    days_ago: Optional[int] = Field(None, description="Files modified within N days")


class IndexedFileResponse(BaseModel):
    """Response for an indexed file."""
    id: str
    filepath: str
    filename: str
    extension: str
    drive: str
    parent_dir: str
    size_bytes: int
    file_created: Optional[datetime]
    file_modified: Optional[datetime]
    mime_type: Optional[str]
    file_category: str
    content_hash: Optional[str]
    exists: bool


class FileStatsResponse(BaseModel):
    """File index statistics."""
    total_files: int
    by_category: Dict[str, int]
    by_drive: Dict[str, Dict[str, Any]]
    top_extensions: Dict[str, int]


# ======================== Background Task ========================

async def run_scan_task(path: str, job_id: str, compute_hash: bool):
    """Background task to run file scan."""
    async with get_session() as session:
        indexer = FileIndexer(session)
        try:
            await indexer.scan_directory(
                root_path=path,
                job_id=job_id,
                compute_hash=compute_hash
            )
        except Exception as e:
            logger.error(f"Scan failed: {e}")


# ======================== API Endpoints ========================

@router.post("/scan", response_model=ScanResponse)
async def start_scan(request: ScanRequest, background_tasks: BackgroundTasks):
    """
    Start scanning a directory.
    Returns immediately with job ID for progress tracking.
    """
    import os
    if not os.path.exists(request.path):
        raise HTTPException(status_code=404, detail=f"Path not found: {request.path}")
    
    async with get_session() as session:
        indexer = FileIndexer(session)
        job = await indexer.create_scan_job(request.path)
        
        # Start background scan
        background_tasks.add_task(
            run_scan_task,
            request.path,
            job.id,
            request.compute_hash
        )
        
        return ScanResponse(
            job_id=job.id,
            status="started",
            target_path=request.path
        )


@router.post("/scan/all", response_model=List[ScanResponse])
async def start_full_scan(background_tasks: BackgroundTasks, compute_hash: bool = False):
    """
    Start scanning all available drives.
    Returns list of scan jobs for each drive.
    """
    async with get_session() as session:
        indexer = FileIndexer(session)
        drives = await indexer.get_available_drives()
        
        jobs = []
        for drive in drives:
            job = await indexer.create_scan_job(drive)
            background_tasks.add_task(
                run_scan_task,
                drive,
                job.id,
                compute_hash
            )
            jobs.append(ScanResponse(
                job_id=job.id,
                status="started",
                target_path=drive
            ))
        
        return jobs


@router.get("/scan/{job_id}", response_model=ScanJobStatus)
async def get_scan_status(job_id: str):
    """Get status of a scan job."""
    from sqlalchemy import select
    
    async with get_session() as session:
        result = await session.execute(
            select(FileScanJob).where(FileScanJob.id == job_id)
        )
        job = result.scalar_one_or_none()
        
        if not job:
            raise HTTPException(status_code=404, detail="Scan job not found")
        
        return ScanJobStatus(
            id=job.id,
            target_path=job.target_path,
            status=job.status,
            started_at=job.started_at,
            completed_at=job.completed_at,
            files_found=job.files_found or 0,
            files_indexed=job.files_indexed or 0,
            files_skipped=job.files_skipped or 0,
            errors_count=job.errors_count or 0,
            error_message=job.error_message
        )


@router.get("/search", response_model=List[IndexedFileResponse])
async def search_files(
    query: Optional[str] = Query(None, description="Search in filename"),
    extension: Optional[str] = Query(None, description="Filter by extension"),
    category: Optional[str] = Query(None, description="Filter by category"),
    drive: Optional[str] = Query(None, description="Filter by drive"),
    min_size: Optional[int] = Query(None, description="Min size in bytes"),
    max_size: Optional[int] = Query(None, description="Max size in bytes"),
    days_ago: Optional[int] = Query(None, description="Modified within N days"),
    limit: int = Query(100, le=1000, description="Max results"),
    offset: int = Query(0, ge=0, description="Pagination offset")
):
    """
    Search indexed files with various filters.
    """
    modified_after = None
    if days_ago:
        modified_after = datetime.utcnow() - timedelta(days=days_ago)
    
    async with get_session() as session:
        searcher = FileSearcher(session)
        files = await searcher.search(
            query=query,
            extension=extension,
            category=category,
            drive=drive,
            min_size=min_size,
            max_size=max_size,
            modified_after=modified_after,
            limit=limit,
            offset=offset
        )
        
        return [
            IndexedFileResponse(
                id=f.id,
                filepath=f.filepath,
                filename=f.filename,
                extension=f.extension,
                drive=f.drive,
                parent_dir=f.parent_dir,
                size_bytes=f.size_bytes,
                file_created=f.file_created,
                file_modified=f.file_modified,
                mime_type=f.mime_type,
                file_category=f.file_category,
                content_hash=f.content_hash,
                exists=f.exists
            )
            for f in files
        ]


@router.get("/stats", response_model=FileStatsResponse)
async def get_file_stats():
    """Get file index statistics."""
    async with get_session() as session:
        searcher = FileSearcher(session)
        stats = await searcher.get_stats()
        
        return FileStatsResponse(
            total_files=stats['total_files'] or 0,
            by_category=stats['by_category'],
            by_drive=stats['by_drive'],
            top_extensions=stats['top_extensions']
        )


@router.get("/recent", response_model=List[IndexedFileResponse])
async def get_recent_files(
    days: int = Query(7, le=365, description="Number of days"),
    limit: int = Query(100, le=1000, description="Max results")
):
    """Get recently modified files."""
    async with get_session() as session:
        searcher = FileSearcher(session)
        files = await searcher.find_recent(days=days, limit=limit)
        
        return [
            IndexedFileResponse(
                id=f.id,
                filepath=f.filepath,
                filename=f.filename,
                extension=f.extension,
                drive=f.drive,
                parent_dir=f.parent_dir,
                size_bytes=f.size_bytes,
                file_created=f.file_created,
                file_modified=f.file_modified,
                mime_type=f.mime_type,
                file_category=f.file_category,
                content_hash=f.content_hash,
                exists=f.exists
            )
            for f in files
        ]


@router.get("/large", response_model=List[IndexedFileResponse])
async def get_large_files(
    min_size_mb: int = Query(100, description="Minimum size in MB"),
    limit: int = Query(100, le=1000, description="Max results")
):
    """Find large files."""
    async with get_session() as session:
        searcher = FileSearcher(session)
        files = await searcher.find_large_files(min_size_mb=min_size_mb, limit=limit)
        
        return [
            IndexedFileResponse(
                id=f.id,
                filepath=f.filepath,
                filename=f.filename,
                extension=f.extension,
                drive=f.drive,
                parent_dir=f.parent_dir,
                size_bytes=f.size_bytes,
                file_created=f.file_created,
                file_modified=f.file_modified,
                mime_type=f.mime_type,
                file_category=f.file_category,
                content_hash=f.content_hash,
                exists=f.exists
            )
            for f in files
        ]


@router.get("/duplicates/{content_hash}", response_model=List[IndexedFileResponse])
async def find_duplicates(content_hash: str):
    """Find files with the same content hash (potential duplicates)."""
    async with get_session() as session:
        searcher = FileSearcher(session)
        files = await searcher.search_by_content_hash(content_hash)
        
        return [
            IndexedFileResponse(
                id=f.id,
                filepath=f.filepath,
                filename=f.filename,
                extension=f.extension,
                drive=f.drive,
                parent_dir=f.parent_dir,
                size_bytes=f.size_bytes,
                file_created=f.file_created,
                file_modified=f.file_modified,
                mime_type=f.mime_type,
                file_category=f.file_category,
                content_hash=f.content_hash,
                exists=f.exists
            )
            for f in files
        ]


@router.get("/drives")
async def get_available_drives():
    """Get list of available drives/mount points."""
    async with get_session() as session:
        indexer = FileIndexer(session)
        drives = await indexer.get_available_drives()
        return {"drives": drives}


# ======================== Everything Integration (Fast Search) ========================

@router.get("/everything/status")
async def get_everything_status():
    """
    Check if Everything search engine is available.
    Everything is the OPTIMAL solution for Windows - 100-1000x faster than os.walk.
    """
    from ..storage.everything_client import is_everything_available, get_everything_client
    
    available = await is_everything_available()
    client = await get_everything_client()
    
    return {
        "available": available,
        "http_mode": client._http_available,
        "sdk_mode": client._sdk_available,
        "recommendation": (
            "Everything is active! Using instant NTFS MFT search."
            if available else
            "Install Everything from https://www.voidtools.com/ and enable HTTP Server for instant search."
        )
    }


@router.get("/everything/search")
async def everything_search(
    query: str = Query("", description="Search query (Everything syntax supported)"),
    ext: Optional[str] = Query(None, description="Filter by extension(s), e.g., 'py' or 'py;js;ts'"),
    path: Optional[str] = Query(None, description="Filter by path prefix"),
    max_results: int = Query(100, le=1000),
    sort: str = Query("date_modified", description="Sort by: name, path, size, date_modified, date_created"),
    file_only: bool = Query(False, description="Only return files"),
    folder_only: bool = Query(False, description="Only return folders"),
):
    """
    Fast file search using Everything (if available).
    Falls back to SQLite index if Everything is not installed.
    
    Everything search syntax examples:
    - `report` - files containing 'report'
    - `*.py` - all Python files
    - `ext:py;js` - Python and JavaScript files
    - `size:>10mb` - files larger than 10MB
    - `dm:today` - modified today
    - `path:C:\\Projects` - in specific path
    """
    from ..storage.everything_client import is_everything_available, get_everything_client
    
    if await is_everything_available():
        client = await get_everything_client()
        results = await client.search(
            query=query,
            max_results=max_results,
            sort_by=sort,
            ext=ext,
            path_filter=path,
            file_only=file_only,
            folder_only=folder_only,
        )
        return {
            "source": "everything",
            "count": len(results),
            "results": results
        }
    else:
        # Fallback to SQLite index
        async with get_session() as session:
            searcher = FileSearcher(session)
            files = await searcher.search(
                query=query if query else None,
                extension=f".{ext}" if ext and not ext.startswith('.') else ext,
                limit=max_results
            )
            return {
                "source": "sqlite_index",
                "count": len(files),
                "results": [
                    {
                        "name": f.filename,
                        "path": f.parent_dir,
                        "full_path": f.filepath,
                        "size": f.size_bytes,
                        "date_modified": f.file_modified.isoformat() if f.file_modified else None,
                    }
                    for f in files
                ]
            }


@router.get("/everything/code")
async def search_code_files(
    query: str = Query("", description="Search query"),
    max_results: int = Query(100, le=500)
):
    """Search for code files (py, js, ts, java, c, cpp, go, rs, etc.)."""
    from ..storage.everything_client import is_everything_available, get_everything_client
    
    if await is_everything_available():
        client = await get_everything_client()
        results = await client.search_code_files(query, max_results)
        return {"source": "everything", "count": len(results), "results": results}
    else:
        return {"source": "sqlite_index", "count": 0, "results": [], "note": "Install Everything for instant search"}


@router.get("/everything/recent")
async def search_recent_files(
    days: int = Query(7, le=365, description="Files modified within N days"),
    max_results: int = Query(100, le=500)
):
    """Search for recently modified files."""
    from ..storage.everything_client import is_everything_available, get_everything_client
    
    if await is_everything_available():
        client = await get_everything_client()
        results = await client.search_recent(days, max_results)
        return {"source": "everything", "count": len(results), "results": results}
    else:
        # Fallback to SQLite
        async with get_session() as session:
            searcher = FileSearcher(session)
            files = await searcher.find_recent(days=days, limit=max_results)
            return {
                "source": "sqlite_index",
                "count": len(files),
                "results": [
                    {
                        "name": f.filename,
                        "path": f.parent_dir,
                        "full_path": f.filepath,
                        "size": f.size_bytes,
                        "date_modified": f.file_modified.isoformat() if f.file_modified else None,
                    }
                    for f in files
                ]
            }


@router.get("/everything/large")
async def search_large_files_everything(
    min_mb: int = Query(100, description="Minimum size in MB"),
    max_results: int = Query(100, le=500)
):
    """Search for large files using Everything."""
    from ..storage.everything_client import is_everything_available, get_everything_client
    
    if await is_everything_available():
        client = await get_everything_client()
        results = await client.search_large_files(min_mb, max_results)
        return {"source": "everything", "count": len(results), "results": results}
    else:
        return {"source": "sqlite_index", "count": 0, "results": [], "note": "Install Everything for instant search"}
