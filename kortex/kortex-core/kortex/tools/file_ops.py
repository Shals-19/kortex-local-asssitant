"""File operation tools for KORTEX."""

import os
import shutil
import aiofiles
from pathlib import Path
from typing import Optional

from .registry import tool


def _is_within_project(path: str, project_root: Optional[str] = None) -> bool:
    """Check if a path is within the project directory.
    
    Args:
        path: Path to check
        project_root: Project root directory (defaults to cwd)
        
    Returns:
        True if path is within project, False otherwise
    """
    if project_root is None:
        project_root = os.getcwd()
    
    try:
        resolved_path = Path(path).resolve()
        resolved_root = Path(project_root).resolve()
        return resolved_root in resolved_path.parents or resolved_path == resolved_root
    except (ValueError, OSError):
        return False


@tool(
    id="file_reader",
    name="File Reader",
    description="Read contents of a file. Supports text files with optional encoding.",
    tier=1,
    schema={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to file to read"
            },
            "encoding": {
                "type": "string",
                "default": "utf-8",
                "description": "File encoding"
            },
            "start_line": {
                "type": "integer",
                "description": "Start reading from this line (1-indexed)"
            },
            "end_line": {
                "type": "integer",
                "description": "Stop reading at this line (inclusive)"
            }
        },
        "required": ["path"]
    },
    returns={
        "type": "object",
        "properties": {
            "content": {"type": "string"},
            "lines": {"type": "integer"},
            "size": {"type": "integer"},
            "exists": {"type": "boolean"}
        }
    }
)
async def file_reader(params: dict) -> dict:
    """Read a file's contents.
    
    Args:
        params: Dict with 'path', optional 'encoding', 'start_line', 'end_line'
        
    Returns:
        Dict with content, line count, size, and exists flag
    """
    path = params["path"]
    encoding = params.get("encoding", "utf-8")
    start_line = params.get("start_line")
    end_line = params.get("end_line")
    
    if not os.path.exists(path):
        return {
            "content": "",
            "lines": 0,
            "size": 0,
            "exists": False
        }
    
    try:
        async with aiofiles.open(path, 'r', encoding=encoding) as f:
            content = await f.read()
        
        # Handle line range if specified
        if start_line is not None or end_line is not None:
            lines = content.splitlines(keepends=True)
            start_idx = (start_line - 1) if start_line else 0
            end_idx = end_line if end_line else len(lines)
            content = ''.join(lines[start_idx:end_idx])
        
        return {
            "content": content,
            "lines": content.count('\n') + (1 if content and not content.endswith('\n') else 0),
            "size": os.path.getsize(path),
            "exists": True
        }
    except Exception as e:
        return {
            "content": "",
            "lines": 0,
            "size": 0,
            "exists": True,
            "error": str(e)
        }


@tool(
    id="file_writer",
    name="File Writer",
    description="Write content to a file. Creates parent directories if needed. Tier elevated if outside project.",
    tier=1,
    schema={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to file to write"
            },
            "content": {
                "type": "string",
                "description": "Content to write"
            },
            "encoding": {
                "type": "string",
                "default": "utf-8",
                "description": "File encoding"
            },
            "mode": {
                "type": "string",
                "enum": ["write", "append"],
                "default": "write",
                "description": "Write mode: 'write' (overwrite) or 'append'"
            },
            "create_dirs": {
                "type": "boolean",
                "default": True,
                "description": "Create parent directories if they don't exist"
            }
        },
        "required": ["path", "content"]
    },
    returns={
        "type": "object",
        "properties": {
            "success": {"type": "boolean"},
            "bytes_written": {"type": "integer"},
            "path": {"type": "string"}
        }
    },
    requires_project=False
)
async def file_writer(params: dict) -> dict:
    """Write content to a file.
    
    Args:
        params: Dict with 'path', 'content', optional 'encoding', 'mode', 'create_dirs'
        
    Returns:
        Dict with success status, bytes written, and final path
    """
    path = params["path"]
    content = params["content"]
    encoding = params.get("encoding", "utf-8")
    mode = params.get("mode", "write")
    create_dirs = params.get("create_dirs", True)
    
    try:
        # Create parent directories if needed
        if create_dirs:
            os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
        
        file_mode = 'w' if mode == 'write' else 'a'
        async with aiofiles.open(path, file_mode, encoding=encoding) as f:
            await f.write(content)
        
        return {
            "success": True,
            "bytes_written": len(content.encode(encoding)),
            "path": os.path.abspath(path)
        }
    except Exception as e:
        return {
            "success": False,
            "bytes_written": 0,
            "path": path,
            "error": str(e)
        }


@tool(
    id="directory_creator",
    name="Directory Creator",
    description="Create a directory and any necessary parent directories.",
    tier=1,
    schema={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to directory to create"
            },
            "exist_ok": {
                "type": "boolean",
                "default": True,
                "description": "Don't raise error if directory exists"
            }
        },
        "required": ["path"]
    },
    returns={
        "type": "object",
        "properties": {
            "success": {"type": "boolean"},
            "path": {"type": "string"},
            "created": {"type": "boolean"}
        }
    }
)
async def directory_creator(params: dict) -> dict:
    """Create a directory.
    
    Args:
        params: Dict with 'path', optional 'exist_ok'
        
    Returns:
        Dict with success status, path, and whether it was newly created
    """
    path = params["path"]
    exist_ok = params.get("exist_ok", True)
    
    already_exists = os.path.exists(path)
    
    try:
        os.makedirs(path, exist_ok=exist_ok)
        return {
            "success": True,
            "path": os.path.abspath(path),
            "created": not already_exists
        }
    except Exception as e:
        return {
            "success": False,
            "path": path,
            "created": False,
            "error": str(e)
        }


@tool(
    id="file_mover",
    name="File Mover",
    description="Move or rename a file or directory.",
    tier=2,
    schema={
        "type": "object",
        "properties": {
            "source": {
                "type": "string",
                "description": "Source path"
            },
            "destination": {
                "type": "string",
                "description": "Destination path"
            },
            "overwrite": {
                "type": "boolean",
                "default": False,
                "description": "Overwrite destination if exists"
            }
        },
        "required": ["source", "destination"]
    },
    returns={
        "type": "object",
        "properties": {
            "success": {"type": "boolean"},
            "source": {"type": "string"},
            "destination": {"type": "string"}
        }
    }
)
async def file_mover(params: dict) -> dict:
    """Move or rename a file/directory.
    
    Args:
        params: Dict with 'source', 'destination', optional 'overwrite'
        
    Returns:
        Dict with success status, source, and destination paths
    """
    source = params["source"]
    destination = params["destination"]
    overwrite = params.get("overwrite", False)
    
    if not os.path.exists(source):
        return {
            "success": False,
            "source": source,
            "destination": destination,
            "error": "Source does not exist"
        }
    
    if os.path.exists(destination) and not overwrite:
        return {
            "success": False,
            "source": source,
            "destination": destination,
            "error": "Destination exists and overwrite=False"
        }
    
    try:
        shutil.move(source, destination)
        return {
            "success": True,
            "source": source,
            "destination": os.path.abspath(destination)
        }
    except Exception as e:
        return {
            "success": False,
            "source": source,
            "destination": destination,
            "error": str(e)
        }


@tool(
    id="file_deleter",
    name="File Deleter",
    description="Delete a file or directory. USE WITH CAUTION - this is irreversible.",
    tier=3,
    schema={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to file or directory to delete"
            },
            "recursive": {
                "type": "boolean",
                "default": False,
                "description": "Recursively delete directory contents"
            }
        },
        "required": ["path"]
    },
    returns={
        "type": "object",
        "properties": {
            "success": {"type": "boolean"},
            "path": {"type": "string"},
            "was_directory": {"type": "boolean"}
        }
    }
)
async def file_deleter(params: dict) -> dict:
    """Delete a file or directory.
    
    Args:
        params: Dict with 'path', optional 'recursive'
        
    Returns:
        Dict with success status, path, and whether it was a directory
    """
    path = params["path"]
    recursive = params.get("recursive", False)
    
    if not os.path.exists(path):
        return {
            "success": False,
            "path": path,
            "was_directory": False,
            "error": "Path does not exist"
        }
    
    is_dir = os.path.isdir(path)
    
    try:
        if is_dir:
            if recursive:
                shutil.rmtree(path)
            else:
                os.rmdir(path)  # Only works on empty directories
        else:
            os.remove(path)
        
        return {
            "success": True,
            "path": path,
            "was_directory": is_dir
        }
    except Exception as e:
        return {
            "success": False,
            "path": path,
            "was_directory": is_dir,
            "error": str(e)
        }


@tool(
    id="directory_lister",
    name="Directory Lister",
    description="List contents of a directory.",
    tier=1,
    schema={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to directory"
            },
            "recursive": {
                "type": "boolean",
                "default": False,
                "description": "List recursively"
            },
            "pattern": {
                "type": "string",
                "description": "Glob pattern to filter results"
            },
            "include_hidden": {
                "type": "boolean",
                "default": False,
                "description": "Include hidden files"
            }
        },
        "required": ["path"]
    },
    returns={
        "type": "object",
        "properties": {
            "entries": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "path": {"type": "string"},
                        "is_dir": {"type": "boolean"},
                        "size": {"type": "integer"}
                    }
                }
            },
            "count": {"type": "integer"}
        }
    }
)
async def directory_lister(params: dict) -> dict:
    """List directory contents.
    
    Args:
        params: Dict with 'path', optional 'recursive', 'pattern', 'include_hidden'
        
    Returns:
        Dict with entries list and count
    """
    path = params["path"]
    recursive = params.get("recursive", False)
    pattern = params.get("pattern", "*")
    include_hidden = params.get("include_hidden", False)
    
    if not os.path.exists(path):
        return {
            "entries": [],
            "count": 0,
            "error": "Path does not exist"
        }
    
    if not os.path.isdir(path):
        return {
            "entries": [],
            "count": 0,
            "error": "Path is not a directory"
        }
    
    try:
        from pathlib import Path as PathLib
        
        base = PathLib(path)
        if recursive:
            matches = list(base.rglob(pattern))
        else:
            matches = list(base.glob(pattern))
        
        entries = []
        for p in matches:
            # Skip hidden files if not requested
            if not include_hidden and p.name.startswith('.'):
                continue
            
            try:
                entries.append({
                    "name": p.name,
                    "path": str(p),
                    "is_dir": p.is_dir(),
                    "size": p.stat().st_size if p.is_file() else 0
                })
            except (OSError, PermissionError):
                continue
        
        return {
            "entries": entries,
            "count": len(entries)
        }
    except Exception as e:
        return {
            "entries": [],
            "count": 0,
            "error": str(e)
        }
