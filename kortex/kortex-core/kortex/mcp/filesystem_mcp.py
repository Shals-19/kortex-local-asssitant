"""
Filesystem MCP Integration - Extended file operations

Provides file system operations through MCP protocol.
Reference: https://github.com/modelcontextprotocol/servers/tree/main/src/filesystem

Security:
- All operations routed through Permission Engine
- Sandboxed to allowed directories (configurable per project)
- Read operations: Tier 1 (within project)
- Write operations: Tier 2 (within project), Tier 3 (outside project)
"""

from typing import Dict, List, Any, Optional
from pathlib import Path
from .gateway import MCPServer, gateway

# Filesystem MCP server configuration
# Uses the official ModelContextProtocol filesystem server
filesystem_mcp = MCPServer(
    name="filesystem",
    command=["npx", "-y", "@modelcontextprotocol/server-filesystem"],
    args=["--allowed-directories", "."],  # Default: project directory only
    default_tier=1,
    allowed_scopes=["project"]  # Filesystem MCP is project-scoped
)

# Register with gateway
gateway.register(filesystem_mcp)


def configure_allowed_directories(directories: List[str]) -> None:
    """
    Configure allowed directories for filesystem operations.
    
    Args:
        directories: List of directory paths to allow
    """
    filesystem_mcp.args = ["--allowed-directories"] + directories


# =============================================================================
# File Reading (Tier 1)
# =============================================================================

async def read_file(path: str, encoding: str = "utf-8") -> str:
    """
    Read file contents.
    
    Args:
        path: Path to file (relative to project root)
        encoding: File encoding (default: utf-8)
        
    Returns:
        File contents as string
    """
    result = await gateway.call("filesystem", "read_file", {
        "path": path,
        "encoding": encoding
    })
    return result.get("content", "")


async def read_file_binary(path: str) -> bytes:
    """
    Read file as binary.
    
    Args:
        path: Path to file
        
    Returns:
        File contents as bytes
    """
    result = await gateway.call("filesystem", "read_file", {
        "path": path,
        "binary": True
    })
    return result.get("content", b"")


async def get_file_info(path: str) -> Dict[str, Any]:
    """
    Get file metadata.
    
    Args:
        path: Path to file
        
    Returns:
        Dict containing:
        - path: Absolute path
        - size: Size in bytes
        - created: Creation timestamp
        - modified: Last modified timestamp
        - is_directory: Whether path is a directory
        - permissions: File permissions
    """
    return await gateway.call("filesystem", "file_info", {"path": path})


async def file_exists(path: str) -> bool:
    """
    Check if file exists.
    
    Args:
        path: Path to check
        
    Returns:
        True if file exists
    """
    result = await gateway.call("filesystem", "exists", {"path": path})
    return result.get("exists", False)


# =============================================================================
# Directory Operations (Tier 1 for read, Tier 2 for write)
# =============================================================================

async def list_directory(
    path: str = ".",
    recursive: bool = False,
    include_hidden: bool = False
) -> List[Dict[str, Any]]:
    """
    List directory contents.
    
    Args:
        path: Directory path
        recursive: Include subdirectories
        include_hidden: Include hidden files
        
    Returns:
        List of file/directory info dicts
    """
    return await gateway.call("filesystem", "list_directory", {
        "path": path,
        "recursive": recursive,
        "include_hidden": include_hidden
    })


async def create_directory(path: str, parents: bool = True) -> bool:
    """
    Create a directory.
    
    Args:
        path: Directory path to create
        parents: Create parent directories if needed
        
    Returns:
        True if directory was created
    """
    return await gateway.call("filesystem", "create_directory", {
        "path": path,
        "parents": parents
    })


async def get_directory_tree(
    path: str = ".",
    max_depth: int = 3,
    include_files: bool = True
) -> Dict[str, Any]:
    """
    Get directory tree structure.
    
    Args:
        path: Root directory
        max_depth: Maximum depth to traverse
        include_files: Include files (not just directories)
        
    Returns:
        Nested dict representing directory structure
    """
    return await gateway.call("filesystem", "directory_tree", {
        "path": path,
        "max_depth": max_depth,
        "include_files": include_files
    })


# =============================================================================
# File Writing (Tier 2)
# =============================================================================

async def write_file(
    path: str,
    content: str,
    encoding: str = "utf-8",
    create_parents: bool = True
) -> bool:
    """
    Write content to file.
    
    Args:
        path: Path to file
        content: Content to write
        encoding: File encoding
        create_parents: Create parent directories if needed
        
    Returns:
        True if write succeeded
    """
    return await gateway.call("filesystem", "write_file", {
        "path": path,
        "content": content,
        "encoding": encoding,
        "create_parents": create_parents
    })


async def write_file_binary(path: str, content: bytes) -> bool:
    """
    Write binary content to file.
    
    Args:
        path: Path to file
        content: Binary content
        
    Returns:
        True if write succeeded
    """
    return await gateway.call("filesystem", "write_file", {
        "path": path,
        "content": content,
        "binary": True
    })


async def append_file(path: str, content: str, encoding: str = "utf-8") -> bool:
    """
    Append content to file.
    
    Args:
        path: Path to file
        content: Content to append
        encoding: File encoding
        
    Returns:
        True if append succeeded
    """
    return await gateway.call("filesystem", "append_file", {
        "path": path,
        "content": content,
        "encoding": encoding
    })


# =============================================================================
# File Operations (Tier 2-3)
# =============================================================================

async def delete_file(path: str) -> bool:
    """
    Delete a file.
    
    WARNING: This is typically a Tier 2-3 operation.
    
    Args:
        path: Path to file to delete
        
    Returns:
        True if file was deleted
    """
    return await gateway.call("filesystem", "delete", {"path": path})


async def delete_directory(path: str, recursive: bool = False) -> bool:
    """
    Delete a directory.
    
    WARNING: This is a Tier 3 operation if recursive.
    
    Args:
        path: Path to directory
        recursive: Delete contents recursively
        
    Returns:
        True if directory was deleted
    """
    return await gateway.call("filesystem", "delete_directory", {
        "path": path,
        "recursive": recursive
    })


async def move_file(source: str, destination: str) -> bool:
    """
    Move or rename a file.
    
    Args:
        source: Source path
        destination: Destination path
        
    Returns:
        True if move succeeded
    """
    return await gateway.call("filesystem", "move", {
        "source": source,
        "destination": destination
    })


async def copy_file(source: str, destination: str) -> bool:
    """
    Copy a file.
    
    Args:
        source: Source path
        destination: Destination path
        
    Returns:
        True if copy succeeded
    """
    return await gateway.call("filesystem", "copy", {
        "source": source,
        "destination": destination
    })


async def copy_directory(
    source: str,
    destination: str,
    recursive: bool = True
) -> bool:
    """
    Copy a directory.
    
    Args:
        source: Source directory
        destination: Destination directory
        recursive: Copy contents recursively
        
    Returns:
        True if copy succeeded
    """
    return await gateway.call("filesystem", "copy_directory", {
        "source": source,
        "destination": destination,
        "recursive": recursive
    })


# =============================================================================
# Search Operations (Tier 1)
# =============================================================================

async def search_files(
    pattern: str,
    path: str = ".",
    recursive: bool = True,
    file_type: str = None
) -> List[str]:
    """
    Search for files matching a pattern.
    
    Args:
        pattern: Glob pattern (e.g., "*.py", "**/*.txt")
        path: Base directory to search from
        recursive: Search subdirectories
        file_type: Filter by type ("file" or "directory")
        
    Returns:
        List of matching file paths
    """
    params = {
        "pattern": pattern,
        "path": path,
        "recursive": recursive
    }
    if file_type:
        params["type"] = file_type
    result = await gateway.call("filesystem", "search", params)
    return result.get("files", [])


async def search_content(
    query: str,
    path: str = ".",
    file_pattern: str = "*",
    max_results: int = 100
) -> List[Dict[str, Any]]:
    """
    Search file contents for a string.
    
    Args:
        query: Text to search for
        path: Base directory
        file_pattern: File pattern to search in
        max_results: Maximum results to return
        
    Returns:
        List of matches with file path, line number, and context
    """
    return await gateway.call("filesystem", "search_content", {
        "query": query,
        "path": path,
        "file_pattern": file_pattern,
        "max_results": max_results
    })


# =============================================================================
# Watch Operations (Tier 1)
# =============================================================================

async def watch_path(
    path: str,
    recursive: bool = True,
    events: List[str] = None
) -> str:
    """
    Start watching a path for changes.
    
    Args:
        path: Path to watch
        recursive: Watch subdirectories
        events: Event types to watch ("create", "modify", "delete")
        
    Returns:
        Watch ID for later reference
    """
    params = {
        "path": path,
        "recursive": recursive
    }
    if events:
        params["events"] = events
    result = await gateway.call("filesystem", "watch", params)
    return result.get("watch_id")


async def unwatch_path(watch_id: str) -> bool:
    """
    Stop watching a path.
    
    Args:
        watch_id: ID from watch_path()
        
    Returns:
        True if watch was removed
    """
    return await gateway.call("filesystem", "unwatch", {"watch_id": watch_id})
