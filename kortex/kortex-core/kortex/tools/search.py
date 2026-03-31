"""Search tools for KORTEX - file search and vector retrieval."""

import asyncio
import os
import subprocess
from typing import Optional

from .registry import tool


@tool(
    id="everything_search",
    name="Everything Search",
    description="Fast file search using Everything SDK (Windows). Falls back to glob search on other platforms.",
    tier=1,
    schema={
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Search query (supports wildcards, regex)"
            },
            "path": {
                "type": "string",
                "description": "Limit search to this directory"
            },
            "max_results": {
                "type": "integer",
                "default": 50,
                "description": "Maximum results to return"
            },
            "match_case": {
                "type": "boolean",
                "default": False,
                "description": "Case-sensitive search"
            },
            "match_whole_word": {
                "type": "boolean",
                "default": False,
                "description": "Match whole words only"
            },
            "match_path": {
                "type": "boolean",
                "default": False,
                "description": "Search in path instead of filename"
            }
        },
        "required": ["query"]
    },
    returns={
        "type": "object",
        "properties": {
            "results": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "name": {"type": "string"},
                        "is_dir": {"type": "boolean"},
                        "size": {"type": "integer"}
                    }
                }
            },
            "count": {"type": "integer"},
            "method": {"type": "string"}
        }
    }
)
async def everything_search(params: dict) -> dict:
    """Search for files using Everything or fallback to glob.
    
    Args:
        params: Dict with 'query', optional 'path', 'max_results', etc.
        
    Returns:
        Dict with results list, count, and search method used
    """
    query = params["query"]
    search_path = params.get("path")
    max_results = params.get("max_results", 50)
    match_case = params.get("match_case", False)
    match_whole_word = params.get("match_whole_word", False)
    match_path = params.get("match_path", False)
    
    # Try Everything CLI first (Windows)
    if os.name == 'nt':
        try:
            result = await _everything_search(
                query, search_path, max_results,
                match_case, match_whole_word, match_path
            )
            if result["results"]:
                return result
        except Exception:
            pass  # Fall through to glob search
    
    # Fallback to glob search
    return await _glob_search(query, search_path, max_results)


async def _everything_search(
    query: str,
    search_path: Optional[str],
    max_results: int,
    match_case: bool,
    match_whole_word: bool,
    match_path: bool
) -> dict:
    """Search using Everything CLI (es.exe).
    
    Everything must be installed and es.exe in PATH.
    """
    # Build command
    cmd = ['es', '-n', str(max_results)]
    
    if match_case:
        cmd.append('-i')
    if match_whole_word:
        cmd.append('-w')
    if match_path:
        cmd.append('-p')
    if search_path:
        cmd.extend(['-path', search_path])
    
    cmd.append(query)
    
    try:
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, stderr = await process.communicate()
        
        if process.returncode != 0:
            return {"results": [], "count": 0, "method": "everything", "error": stderr.decode()}
        
        results = []
        for line in stdout.decode('utf-8', errors='replace').strip().split('\n'):
            if line:
                path = line.strip()
                try:
                    is_dir = os.path.isdir(path)
                    size = 0 if is_dir else os.path.getsize(path)
                    results.append({
                        "path": path,
                        "name": os.path.basename(path),
                        "is_dir": is_dir,
                        "size": size
                    })
                except OSError:
                    continue
        
        return {
            "results": results,
            "count": len(results),
            "method": "everything"
        }
        
    except FileNotFoundError:
        return {"results": [], "count": 0, "method": "everything", "error": "es.exe not found"}


async def _glob_search(
    query: str,
    search_path: Optional[str],
    max_results: int
) -> dict:
    """Fallback search using glob patterns."""
    from pathlib import Path
    
    base_path = Path(search_path) if search_path else Path.cwd()
    
    # Convert query to glob pattern if it isn't already
    if '*' not in query and '?' not in query:
        pattern = f'**/*{query}*'
    else:
        pattern = f'**/{query}'
    
    results = []
    try:
        for path in base_path.glob(pattern):
            if len(results) >= max_results:
                break
            try:
                is_dir = path.is_dir()
                size = 0 if is_dir else path.stat().st_size
                results.append({
                    "path": str(path),
                    "name": path.name,
                    "is_dir": is_dir,
                    "size": size
                })
            except OSError:
                continue
    except Exception as e:
        return {"results": [], "count": 0, "method": "glob", "error": str(e)}
    
    return {
        "results": results,
        "count": len(results),
        "method": "glob"
    }


@tool(
    id="chromadb_retrieval",
    name="ChromaDB Retrieval",
    description="Semantic search using ChromaDB vector database.",
    tier=1,
    schema={
        "type": "object",
        "properties": {
            "collection": {
                "type": "string",
                "description": "ChromaDB collection name"
            },
            "query": {
                "type": "string",
                "description": "Search query text"
            },
            "n_results": {
                "type": "integer",
                "default": 5,
                "description": "Number of results to return"
            },
            "where": {
                "type": "object",
                "description": "Metadata filter"
            },
            "include": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Fields to include (documents, embeddings, metadatas, distances)"
            }
        },
        "required": ["collection", "query"]
    },
    returns={
        "type": "object",
        "properties": {
            "results": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "document": {"type": "string"},
                        "metadata": {"type": "object"},
                        "distance": {"type": "number"}
                    }
                }
            },
            "count": {"type": "integer"}
        }
    }
)
async def chromadb_retrieval(params: dict) -> dict:
    """Perform semantic search in ChromaDB.
    
    Args:
        params: Dict with 'collection', 'query', optional 'n_results', 'where', 'include'
        
    Returns:
        Dict with results list and count
    """
    collection_name = params["collection"]
    query = params["query"]
    n_results = params.get("n_results", 5)
    where = params.get("where")
    include = params.get("include", ["documents", "metadatas", "distances"])
    
    try:
        import chromadb
        from chromadb.config import Settings
        
        # Get or create client with persistent storage
        # This will use the KORTEX data directory
        data_dir = os.environ.get("KORTEX_DATA_DIR", os.path.expanduser("~/.kortex/data"))
        chroma_dir = os.path.join(data_dir, "chroma")
        
        client = chromadb.PersistentClient(path=chroma_dir)
        
        # Get collection
        try:
            collection = client.get_collection(collection_name)
        except Exception:
            return {
                "results": [],
                "count": 0,
                "error": f"Collection '{collection_name}' not found"
            }
        
        # Query
        query_kwargs = {
            "query_texts": [query],
            "n_results": n_results,
            "include": include
        }
        if where:
            query_kwargs["where"] = where
        
        result = collection.query(**query_kwargs)
        
        # Format results
        results = []
        ids = result.get("ids", [[]])[0]
        documents = result.get("documents", [[]])[0] if "documents" in include else [None] * len(ids)
        metadatas = result.get("metadatas", [[]])[0] if "metadatas" in include else [None] * len(ids)
        distances = result.get("distances", [[]])[0] if "distances" in include else [None] * len(ids)
        
        for i, id_ in enumerate(ids):
            results.append({
                "id": id_,
                "document": documents[i] if documents[i] else "",
                "metadata": metadatas[i] if metadatas[i] else {},
                "distance": distances[i] if distances[i] is not None else 0
            })
        
        return {
            "results": results,
            "count": len(results)
        }
        
    except ImportError:
        return {
            "results": [],
            "count": 0,
            "error": "ChromaDB not installed. Run: pip install chromadb"
        }
    except Exception as e:
        return {
            "results": [],
            "count": 0,
            "error": str(e)
        }


@tool(
    id="grep_search",
    name="Grep Search",
    description="Search file contents using ripgrep or grep.",
    tier=1,
    schema={
        "type": "object",
        "properties": {
            "pattern": {
                "type": "string",
                "description": "Search pattern (regex supported)"
            },
            "path": {
                "type": "string",
                "description": "Directory to search in"
            },
            "file_pattern": {
                "type": "string",
                "description": "Glob pattern to filter files (e.g., *.py)"
            },
            "max_results": {
                "type": "integer",
                "default": 50,
                "description": "Maximum results to return"
            },
            "ignore_case": {
                "type": "boolean",
                "default": False,
                "description": "Case-insensitive search"
            },
            "context_lines": {
                "type": "integer",
                "default": 0,
                "description": "Lines of context around matches"
            }
        },
        "required": ["pattern"]
    },
    returns={
        "type": "object",
        "properties": {
            "matches": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "file": {"type": "string"},
                        "line_number": {"type": "integer"},
                        "content": {"type": "string"}
                    }
                }
            },
            "count": {"type": "integer"},
            "method": {"type": "string"}
        }
    }
)
async def grep_search(params: dict) -> dict:
    """Search file contents using ripgrep or grep.
    
    Args:
        params: Dict with 'pattern', optional 'path', 'file_pattern', etc.
        
    Returns:
        Dict with matches list, count, and method used
    """
    pattern = params["pattern"]
    search_path = params.get("path", ".")
    file_pattern = params.get("file_pattern")
    max_results = params.get("max_results", 50)
    ignore_case = params.get("ignore_case", False)
    context_lines = params.get("context_lines", 0)
    
    # Try ripgrep first
    for cmd_name in ['rg', 'ripgrep']:
        try:
            cmd = [cmd_name, '--line-number', f'--max-count={max_results}']
            
            if ignore_case:
                cmd.append('--ignore-case')
            if context_lines > 0:
                cmd.append(f'--context={context_lines}')
            if file_pattern:
                cmd.extend(['--glob', file_pattern])
            
            cmd.extend([pattern, search_path])
            
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await process.communicate()
            
            if process.returncode in (0, 1):  # 0=found, 1=not found
                return _parse_grep_output(stdout.decode('utf-8', errors='replace'), 'ripgrep')
                
        except FileNotFoundError:
            continue
    
    # Fallback to grep
    try:
        cmd = ['grep', '-rn']
        
        if ignore_case:
            cmd.append('-i')
        if context_lines > 0:
            cmd.append(f'-C{context_lines}')
        if file_pattern:
            cmd.extend(['--include', file_pattern])
        
        cmd.extend([pattern, search_path])
        
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, stderr = await process.communicate()
        
        return _parse_grep_output(stdout.decode('utf-8', errors='replace'), 'grep')
        
    except FileNotFoundError:
        return {
            "matches": [],
            "count": 0,
            "method": "none",
            "error": "Neither ripgrep nor grep found"
        }


def _parse_grep_output(output: str, method: str) -> dict:
    """Parse grep/ripgrep output into structured results."""
    matches = []
    
    for line in output.strip().split('\n'):
        if not line:
            continue
        
        # Parse format: file:line:content
        parts = line.split(':', 2)
        if len(parts) >= 3:
            matches.append({
                "file": parts[0],
                "line_number": int(parts[1]) if parts[1].isdigit() else 0,
                "content": parts[2]
            })
        elif len(parts) == 2:
            matches.append({
                "file": parts[0],
                "line_number": int(parts[1]) if parts[1].isdigit() else 0,
                "content": ""
            })
    
    return {
        "matches": matches,
        "count": len(matches),
        "method": method
    }
