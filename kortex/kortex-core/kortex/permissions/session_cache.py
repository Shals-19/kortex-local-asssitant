"""
Session-based permission cache for TIER 2 (PROJECT) approvals.

Features:
- In-memory storage (cleared on process restart)
- TTL support (configurable, default 1 hour)
- Hash-based parameter matching
- Thread-safe operations
"""

import hashlib
import json
import threading
import time
from dataclasses import dataclass, field
from typing import Dict, Optional, Any, Set


@dataclass
class CacheEntry:
    """A single cached permission approval."""
    tool_id: str
    params_hash: str
    approved_at: float
    expires_at: float
    approval_count: int = 1
    
    def is_expired(self) -> bool:
        """Check if this entry has expired."""
        return time.time() > self.expires_at
    
    def refresh(self, ttl_seconds: float) -> None:
        """Refresh the expiration time."""
        self.expires_at = time.time() + ttl_seconds
        self.approval_count += 1


class SessionCache:
    """
    In-memory cache for session permission approvals.
    
    Used for TIER 2 (PROJECT) permissions that can be cached
    for the duration of a session.
    """
    
    DEFAULT_TTL_SECONDS = 3600  # 1 hour
    CLEANUP_INTERVAL = 300  # 5 minutes
    
    def __init__(self, ttl_seconds: Optional[float] = None):
        """
        Initialize the session cache.
        
        Args:
            ttl_seconds: Time-to-live for cached approvals (default: 1 hour)
        """
        self._ttl = ttl_seconds or self.DEFAULT_TTL_SECONDS
        self._cache: Dict[str, CacheEntry] = {}
        self._lock = threading.RLock()
        self._last_cleanup = time.time()
        
        # Track tools that should never be cached
        self._never_cache: Set[str] = set()
    
    def _make_key(self, tool_id: str, params_hash: str) -> str:
        """Create a cache key from tool_id and params hash."""
        return f"{tool_id}:{params_hash}"
    
    def _hash_params(self, params: Dict[str, Any]) -> str:
        """
        Create a deterministic hash of parameters.
        
        Normalizes the params dict to ensure consistent hashing.
        """
        try:
            # Sort keys for deterministic ordering
            normalized = json.dumps(params, sort_keys=True, default=str)
            return hashlib.sha256(normalized.encode()).hexdigest()[:16]
        except (TypeError, ValueError):
            # Fallback for non-JSON-serializable params
            return hashlib.sha256(str(params).encode()).hexdigest()[:16]
    
    def is_approved(self, tool_id: str, params: Dict[str, Any]) -> bool:
        """
        Check if a tool invocation is already approved in this session.
        
        Args:
            tool_id: The tool identifier
            params: The invocation parameters
            
        Returns:
            True if approved and not expired, False otherwise
        """
        if tool_id in self._never_cache:
            return False
        
        params_hash = self._hash_params(params)
        key = self._make_key(tool_id, params_hash)
        
        with self._lock:
            self._maybe_cleanup()
            
            entry = self._cache.get(key)
            if entry is None:
                return False
            
            if entry.is_expired():
                del self._cache[key]
                return False
            
            return True
    
    def add(
        self,
        tool_id: str,
        params: Dict[str, Any],
        ttl_seconds: Optional[float] = None
    ) -> bool:
        """
        Add a permission approval to the cache.
        
        Args:
            tool_id: The tool identifier
            params: The invocation parameters
            ttl_seconds: Optional custom TTL for this entry
            
        Returns:
            True if added successfully
        """
        if tool_id in self._never_cache:
            return False
        
        params_hash = self._hash_params(params)
        key = self._make_key(tool_id, params_hash)
        ttl = ttl_seconds or self._ttl
        
        with self._lock:
            now = time.time()
            
            if key in self._cache:
                # Refresh existing entry
                self._cache[key].refresh(ttl)
            else:
                # Create new entry
                self._cache[key] = CacheEntry(
                    tool_id=tool_id,
                    params_hash=params_hash,
                    approved_at=now,
                    expires_at=now + ttl,
                )
            
            return True
    
    def remove(self, tool_id: str, params: Dict[str, Any]) -> bool:
        """
        Remove a specific approval from the cache.
        
        Args:
            tool_id: The tool identifier
            params: The invocation parameters
            
        Returns:
            True if entry was found and removed
        """
        params_hash = self._hash_params(params)
        key = self._make_key(tool_id, params_hash)
        
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                return True
            return False
    
    def remove_tool(self, tool_id: str) -> int:
        """
        Remove all approvals for a specific tool.
        
        Args:
            tool_id: The tool identifier
            
        Returns:
            Number of entries removed
        """
        with self._lock:
            keys_to_remove = [
                key for key in self._cache
                if key.startswith(f"{tool_id}:")
            ]
            for key in keys_to_remove:
                del self._cache[key]
            return len(keys_to_remove)
    
    def clear(self) -> int:
        """
        Clear all cached approvals.
        
        Returns:
            Number of entries cleared
        """
        with self._lock:
            count = len(self._cache)
            self._cache.clear()
            return count
    
    def set_never_cache(self, tool_id: str) -> None:
        """Mark a tool as never cacheable."""
        self._never_cache.add(tool_id)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        with self._lock:
            now = time.time()
            entries = list(self._cache.values())
            
            active = [e for e in entries if not e.is_expired()]
            expired = [e for e in entries if e.is_expired()]
            
            tools = {}
            for entry in active:
                if entry.tool_id not in tools:
                    tools[entry.tool_id] = 0
                tools[entry.tool_id] += 1
            
            return {
                "total_entries": len(entries),
                "active_entries": len(active),
                "expired_entries": len(expired),
                "tools_cached": tools,
                "ttl_seconds": self._ttl,
                "never_cache_tools": list(self._never_cache),
            }
    
    def _maybe_cleanup(self) -> None:
        """Periodically clean up expired entries."""
        now = time.time()
        if now - self._last_cleanup < self.CLEANUP_INTERVAL:
            return
        
        self._last_cleanup = now
        expired_keys = [
            key for key, entry in self._cache.items()
            if entry.is_expired()
        ]
        for key in expired_keys:
            del self._cache[key]
    
    def set_ttl(self, ttl_seconds: float) -> None:
        """
        Update the default TTL for new entries.
        
        Args:
            ttl_seconds: New TTL in seconds
        """
        self._ttl = ttl_seconds
    
    def __len__(self) -> int:
        """Return number of cached entries (including expired)."""
        return len(self._cache)
    
    def __contains__(self, key: str) -> bool:
        """Check if a key exists in cache (for testing)."""
        return key in self._cache
