"""
KORTEX Everything Integration
Uses voidtools Everything SDK for ultra-fast Windows file indexing.

Everything is 100-1000x faster than os.walk because it reads NTFS MFT directly.
Memory usage: ~15MB for millions of files vs watchdog's constant CPU drain.

Requirements:
- Everything must be installed: https://www.voidtools.com/
- Everything must be running (background service)
- Enable HTTP Server in Everything > Tools > Options > HTTP Server (port 8980)

Or use the Everything SDK DLL for direct integration.
"""

import os
import logging
import asyncio
from typing import Optional, List, Dict, Any
from pathlib import Path
from datetime import datetime
import json

logger = logging.getLogger(__name__)

# Everything HTTP API (if HTTP server is enabled)
# Use host.docker.internal to reach the host's Windows Everything instance
EVERYTHING_HTTP_URL = "http://host.docker.internal:8980"

# Everything SDK paths
EVERYTHING_SDK_PATHS = [
    r"C:\Program Files\Everything\Everything64.dll",
    r"C:\Program Files (x86)\Everything\Everything32.dll",
    r"C:\Everything\Everything64.dll",
]


class EverythingClient:
    """
    Client for voidtools Everything search engine.
    
    Two modes:
    1. HTTP API (simpler, requires Everything HTTP server enabled)
    2. SDK DLL (faster, requires Everything SDK)
    
    Everything is the OPTIMAL solution for Windows file indexing because:
    - Reads NTFS Master File Table directly (instant)
    - Uses ~15MB RAM for millions of files
    - Indexes in seconds, not hours
    - Real-time updates via NTFS journal
    - No watchdog needed!
    """
    
    def __init__(self, use_sdk: bool = False):
        self.use_sdk = use_sdk
        self._sdk = None
        self._http_available = False
        self._sdk_available = False
        
    async def initialize(self) -> bool:
        """Initialize Everything connection."""
        # Try HTTP first (easier)
        if await self._check_http():
            self._http_available = True
            logger.info("Everything HTTP API available")
            return True
        
        # Try SDK
        if self._load_sdk():
            self._sdk_available = True
            logger.info("Everything SDK loaded")
            return True
        
        logger.warning(
            "Everything not available. Install from https://www.voidtools.com/ "
            "and enable HTTP Server (Tools > Options > HTTP Server)"
        )
        return False
    
    async def _check_http(self) -> bool:
        """Check if Everything HTTP server is available."""
        try:
            import httpx
            async with httpx.AsyncClient(timeout=2.0) as client:
                response = await client.get(f"{EVERYTHING_HTTP_URL}/?j=1&s=test&c=1")
                return response.status_code == 200
        except Exception:
            return False
    
    def _load_sdk(self) -> bool:
        """Try to load Everything SDK DLL."""
        try:
            import ctypes
            for path in EVERYTHING_SDK_PATHS:
                if os.path.exists(path):
                    self._sdk = ctypes.WinDLL(path)
                    return True
        except Exception as e:
            logger.debug(f"Could not load Everything SDK: {e}")
        return False
    
    async def search(
        self,
        query: str = "",
        max_results: int = 1000,
        sort_by: str = "date_modified",
        ascending: bool = False,
        regex: bool = False,
        match_path: bool = False,
        match_case: bool = False,
        match_whole_word: bool = False,
        match_diacritics: bool = False,
        file_only: bool = False,
        folder_only: bool = False,
        ext: Optional[str] = None,
        path_filter: Optional[str] = None,
        size_min: Optional[int] = None,
        size_max: Optional[int] = None,
        date_modified_min: Optional[str] = None,
        date_modified_max: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search files using Everything.
        
        Args:
            query: Search query (supports Everything search syntax)
            max_results: Maximum results to return
            sort_by: Sort field (name, path, size, date_modified, date_created)
            ascending: Sort ascending if True
            regex: Enable regex search
            match_path: Search in full path
            match_case: Case sensitive
            file_only: Only return files
            folder_only: Only return folders
            ext: Filter by extension (e.g., "py" or "py;js;ts")
            path_filter: Filter by path prefix
            size_min: Minimum file size in bytes
            size_max: Maximum file size in bytes
            
        Returns:
            List of file info dicts
        """
        if self._http_available:
            return await self._search_http(
                query, max_results, sort_by, ascending, regex, match_path,
                match_case, match_whole_word, file_only, folder_only,
                ext, path_filter, size_min, size_max,
                date_modified_min, date_modified_max
            )
        elif self._sdk_available:
            return self._search_sdk(query, max_results)
        else:
            logger.warning("Everything not available")
            return []
    
    async def _search_http(
        self,
        query: str,
        max_results: int,
        sort_by: str,
        ascending: bool,
        regex: bool,
        match_path: bool,
        match_case: bool,
        match_whole_word: bool,
        file_only: bool,
        folder_only: bool,
        ext: Optional[str],
        path_filter: Optional[str],
        size_min: Optional[int],
        size_max: Optional[int],
        date_modified_min: Optional[str],
        date_modified_max: Optional[str],
    ) -> List[Dict[str, Any]]:
        """Search via Everything HTTP API."""
        import httpx
        
        # Build search query with Everything syntax
        search_parts = []
        
        if query:
            search_parts.append(query)
        
        if ext:
            search_parts.append(f"ext:{ext}")
        
        if path_filter:
            search_parts.append(f'"{path_filter}"')
        
        if size_min:
            search_parts.append(f"size:>={size_min}")
        
        if size_max:
            search_parts.append(f"size:<={size_max}")
        
        if date_modified_min:
            search_parts.append(f"dm:>={date_modified_min}")
        
        if date_modified_max:
            search_parts.append(f"dm:<={date_modified_max}")
        
        if file_only:
            search_parts.append("file:")
        elif folder_only:
            search_parts.append("folder:")
        
        full_query = " ".join(search_parts) if search_parts else "*"
        
        # Sort mapping
        sort_map = {
            "name": 1,
            "path": 2,
            "size": 3,
            "date_modified": 4,
            "date_created": 5,
        }
        sort_num = sort_map.get(sort_by, 4)
        if not ascending:
            sort_num += 0x00010000  # Descending flag
        
        # Build URL params
        params = {
            "j": 1,  # JSON output
            "s": full_query,
            "c": max_results,
            "sort": sort_num,
            "path_column": 1,
            "size_column": 1,
            "date_modified_column": 1,
            "date_created_column": 1,
        }
        
        if regex:
            params["regex"] = 1
        if match_path:
            params["path"] = 1
        if match_case:
            params["case"] = 1
        if match_whole_word:
            params["wholeword"] = 1
        
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(EVERYTHING_HTTP_URL, params=params)
                response.raise_for_status()
                data = response.json()
                
                results = []
                for item in data.get("results", []):
                    results.append({
                        "name": item.get("name", ""),
                        "path": item.get("path", ""),
                        "full_path": os.path.join(item.get("path", ""), item.get("name", "")),
                        "size": item.get("size", 0),
                        "date_modified": item.get("date_modified"),
                        "date_created": item.get("date_created"),
                        "type": item.get("type", ""),
                    })
                
                return results
                
        except Exception as e:
            logger.error(f"Everything HTTP search failed: {e}")
            return []
    
    def _search_sdk(self, query: str, max_results: int) -> List[Dict[str, Any]]:
        """Search via Everything SDK (placeholder)."""
        # SDK integration would use ctypes calls to Everything64.dll
        # This is more complex but doesn't require HTTP server
        logger.warning("SDK search not fully implemented, use HTTP mode")
        return []
    
    async def get_file_count(self) -> int:
        """Get total indexed file count."""
        if self._http_available:
            results = await self.search("*", max_results=1)
            # Everything doesn't return total easily via HTTP
            # Would need to query for count separately
            return -1  # Unknown
        return 0
    
    async def search_code_files(self, query: str = "", max_results: int = 100) -> List[Dict]:
        """Search for code files only."""
        code_exts = "py;js;ts;jsx;tsx;java;c;cpp;h;hpp;cs;go;rs;rb;php;swift;kt;scala"
        return await self.search(query, max_results, ext=code_exts, file_only=True)
    
    async def search_documents(self, query: str = "", max_results: int = 100) -> List[Dict]:
        """Search for document files only."""
        doc_exts = "txt;md;doc;docx;pdf;odt;rtf;tex"
        return await self.search(query, max_results, ext=doc_exts, file_only=True)
    
    async def search_recent(self, days: int = 7, max_results: int = 100) -> List[Dict]:
        """Search for recently modified files."""
        from datetime import timedelta
        cutoff = datetime.now() - timedelta(days=days)
        date_str = cutoff.strftime("%Y-%m-%d")
        return await self.search(
            f"dm:>={date_str}",
            max_results,
            sort_by="date_modified",
            ascending=False
        )
    
    async def search_large_files(self, min_mb: int = 100, max_results: int = 100) -> List[Dict]:
        """Search for large files."""
        return await self.search(
            "",
            max_results,
            size_min=min_mb * 1024 * 1024,
            sort_by="size",
            ascending=False,
            file_only=True
        )
    
    async def search_duplicates_by_name(self, filename: str) -> List[Dict]:
        """Find files with the same name (potential duplicates)."""
        return await self.search(f'"{filename}"', max_results=100)


# Global singleton
_everything_client: Optional[EverythingClient] = None


async def get_everything_client() -> EverythingClient:
    """Get or create Everything client."""
    global _everything_client
    if _everything_client is None:
        _everything_client = EverythingClient()
        await _everything_client.initialize()
    return _everything_client


async def is_everything_available() -> bool:
    """Check if Everything is available on this system."""
    client = await get_everything_client()
    return client._http_available or client._sdk_available


# ============= HYBRID STRATEGY =============
# 
# The optimal approach for KORTEX file indexing:
#
# 1. PRIMARY: Use Everything (if installed)
#    - Instant search across all drives
#    - Zero maintenance, zero resource usage
#    - Real-time updates via NTFS journal
#
# 2. FALLBACK: Use our SQLite index
#    - For non-Windows systems
#    - For drives Everything doesn't index
#    - For metadata Everything doesn't track (content hashes, categories)
#
# 3. NEVER: Use watchdog for full system
#    - Only use watchdog for specific project directories
#    - Maximum: 2-3 small directories, not entire drives
#
# ============================================
