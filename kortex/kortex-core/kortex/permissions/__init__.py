"""
KORTEX Permission Engine - 3-tier permission system for safe AI tool execution.

Tiers:
- TIER 1 (SAFE): Auto-execute - reads, in-project file writes, tests, git status/log/diff
- TIER 2 (PROJECT): Session approval - installs, git commit/push, builds, IDE control, MCP reads
- TIER 3 (SYSTEM): Always confirm - global installs, deletions, system config, external network, MCP writes
"""

from .tiers import PermissionTier, TOOL_TIERS, get_tier
from .session_cache import SessionCache
from .engine import PermissionEngine, PermissionResult, PermissionRequired
from .validators import (
    validate_command,
    validate_path,
    sanitize_params,
    CommandValidationError,
    PathValidationError,
)

__all__ = [
    # Tiers
    "PermissionTier",
    "TOOL_TIERS",
    "get_tier",
    # Session Cache
    "SessionCache",
    # Engine
    "PermissionEngine",
    "PermissionResult",
    "PermissionRequired",
    # Validators
    "validate_command",
    "validate_path",
    "sanitize_params",
    "CommandValidationError",
    "PathValidationError",
]
