"""
Permission tiers and tool-to-tier mappings.

TIER 1 (SAFE): Auto-execute without prompts
TIER 2 (PROJECT): Requires session approval (cached for session)
TIER 3 (SYSTEM): Always requires explicit confirmation
"""

from enum import IntEnum
from typing import Dict, Optional, Any
import re


class PermissionTier(IntEnum):
    """Permission levels for tool execution."""
    SAFE = 1        # Auto-execute
    PROJECT = 2     # Session approval
    SYSTEM = 3      # Always confirm


# Static mapping of tool_id to permission tier
TOOL_TIERS: Dict[str, PermissionTier] = {
    # =====================
    # TIER 1: SAFE (Auto-execute)
    # =====================
    # File reading (any location)
    "file_reader": PermissionTier.SAFE,
    "file_read": PermissionTier.SAFE,
    "read_file": PermissionTier.SAFE,
    
    # In-project file operations
    "file_writer_in_project": PermissionTier.SAFE,
    "file_write_project": PermissionTier.SAFE,
    "create_file_project": PermissionTier.SAFE,
    "edit_file_project": PermissionTier.SAFE,
    
    # Database reads
    "sqlite_query": PermissionTier.SAFE,
    "sqlite_read": PermissionTier.SAFE,
    "db_read": PermissionTier.SAFE,
    
    # Git read-only operations
    "git_status": PermissionTier.SAFE,
    "git_log": PermissionTier.SAFE,
    "git_diff": PermissionTier.SAFE,
    "git_branch_list": PermissionTier.SAFE,
    "git_show": PermissionTier.SAFE,
    
    # Testing
    "run_tests": PermissionTier.SAFE,
    "test_runner": PermissionTier.SAFE,
    "pytest": PermissionTier.SAFE,
    "jest": PermissionTier.SAFE,
    
    # Search/analysis
    "grep": PermissionTier.SAFE,
    "find_files": PermissionTier.SAFE,
    "search_code": PermissionTier.SAFE,
    "list_directory": PermissionTier.SAFE,
    
    # =====================
    # TIER 2: PROJECT (Session approval)
    # =====================
    # Package management (project-local)
    "npm_install": PermissionTier.PROJECT,
    "pip_install": PermissionTier.PROJECT,
    "poetry_install": PermissionTier.PROJECT,
    "cargo_add": PermissionTier.PROJECT,
    "go_get": PermissionTier.PROJECT,
    
    # Git write operations
    "git_commit": PermissionTier.PROJECT,
    "git_push": PermissionTier.PROJECT,
    "git_pull": PermissionTier.PROJECT,
    "git_checkout": PermissionTier.PROJECT,
    "git_branch_create": PermissionTier.PROJECT,
    "git_merge": PermissionTier.PROJECT,
    "git_stash": PermissionTier.PROJECT,
    
    # Build operations
    "build": PermissionTier.PROJECT,
    "compile": PermissionTier.PROJECT,
    "npm_build": PermissionTier.PROJECT,
    "cargo_build": PermissionTier.PROJECT,
    "make": PermissionTier.PROJECT,
    
    # IDE control
    "ide_open_file": PermissionTier.PROJECT,
    "ide_navigate": PermissionTier.PROJECT,
    "ide_refactor": PermissionTier.PROJECT,
    
    # MCP read operations
    "mcp_read": PermissionTier.PROJECT,
    "mcp_query": PermissionTier.PROJECT,
    "mcp_list": PermissionTier.PROJECT,
    
    # File writes outside project
    "file_writer_outside": PermissionTier.PROJECT,
    "file_write_external": PermissionTier.PROJECT,
    
    # Database writes (project DB)
    "sqlite_write": PermissionTier.PROJECT,
    "db_write": PermissionTier.PROJECT,
    
    # =====================
    # TIER 3: SYSTEM (Always confirm)
    # =====================
    # Global package installations
    "global_install": PermissionTier.SYSTEM,
    "npm_install_global": PermissionTier.SYSTEM,
    "pip_install_global": PermissionTier.SYSTEM,
    "apt_install": PermissionTier.SYSTEM,
    "brew_install": PermissionTier.SYSTEM,
    
    # Destructive operations
    "file_delete": PermissionTier.SYSTEM,
    "directory_delete": PermissionTier.SYSTEM,
    "git_reset_hard": PermissionTier.SYSTEM,
    "git_force_push": PermissionTier.SYSTEM,
    "git_branch_delete": PermissionTier.SYSTEM,
    
    # System configuration
    "system_config": PermissionTier.SYSTEM,
    "env_modify": PermissionTier.SYSTEM,
    "registry_edit": PermissionTier.SYSTEM,
    
    # External network access
    "http_external": PermissionTier.SYSTEM,
    "api_call_external": PermissionTier.SYSTEM,
    "webhook_trigger": PermissionTier.SYSTEM,
    
    # MCP write operations
    "mcp_write": PermissionTier.SYSTEM,
    "mcp_execute": PermissionTier.SYSTEM,
    "mcp_modify": PermissionTier.SYSTEM,
    
    # Shell/command execution
    "shell_execute": PermissionTier.SYSTEM,
    "run_command": PermissionTier.SYSTEM,
    "powershell_execute": PermissionTier.SYSTEM,
    
    # Credential/secret access
    "credential_read": PermissionTier.SYSTEM,
    "secret_access": PermissionTier.SYSTEM,
}


# Patterns for dynamic tier detection
TIER_PATTERNS = {
    PermissionTier.SAFE: [
        r"^read_",
        r"^get_",
        r"^list_",
        r"^search_",
        r"^find_",
        r"_status$",
        r"_info$",
    ],
    PermissionTier.PROJECT: [
        r"^write_project_",
        r"^edit_",
        r"^create_",
        r"^build_",
        r"_commit$",
    ],
    PermissionTier.SYSTEM: [
        r"^delete_",
        r"^remove_",
        r"^destroy_",
        r"_global$",
        r"^system_",
        r"^external_",
    ],
}


def get_tier(
    tool_id: str,
    params: Optional[Dict[str, Any]] = None,
    project_id: Optional[str] = None
) -> PermissionTier:
    """
    Determine the permission tier for a tool invocation.
    
    Args:
        tool_id: The identifier of the tool being invoked
        params: Optional parameters that may affect tier (e.g., paths)
        project_id: Optional project context for path validation
        
    Returns:
        The appropriate PermissionTier for this tool invocation
    """
    # Check static mapping first
    if tool_id in TOOL_TIERS:
        base_tier = TOOL_TIERS[tool_id]
        
        # Potentially elevate tier based on params
        if params:
            elevated_tier = _check_param_elevation(tool_id, params, project_id)
            if elevated_tier and elevated_tier > base_tier:
                return elevated_tier
        
        return base_tier
    
    # Try pattern matching for unknown tools
    for tier, patterns in TIER_PATTERNS.items():
        for pattern in patterns:
            if re.match(pattern, tool_id):
                return tier
    
    # Default to SYSTEM (most restrictive) for unknown tools
    return PermissionTier.SYSTEM


def _check_param_elevation(
    tool_id: str,
    params: Dict[str, Any],
    project_id: Optional[str]
) -> Optional[PermissionTier]:
    """
    Check if parameters should elevate the permission tier.
    
    For example, a file_writer might be SAFE for in-project paths
    but PROJECT for outside paths.
    """
    # Check for path-based elevation
    path_params = ["path", "file_path", "target", "destination"]
    for param in path_params:
        if param in params:
            path = params[param]
            if _is_sensitive_path(path, project_id):
                return PermissionTier.SYSTEM
            if project_id and not _is_within_project(path, project_id):
                return PermissionTier.PROJECT
    
    # Check for global flag
    if params.get("global") or params.get("g"):
        return PermissionTier.SYSTEM
    
    # Check for force flags
    if params.get("force") or params.get("f"):
        return PermissionTier.PROJECT
    
    return None


def _is_sensitive_path(path: str, project_id: Optional[str]) -> bool:
    """Check if a path is system-sensitive."""
    sensitive_patterns = [
        r"^/etc/",
        r"^/usr/",
        r"^/var/",
        r"^C:\\Windows",
        r"^C:\\Program Files",
        r"^~/.ssh",
        r"^~/.aws",
        r"^~/.config",
        r"\\.env$",
        r"secrets?",
        r"credentials?",
        r"password",
        r"\.pem$",
        r"\.key$",
    ]
    
    for pattern in sensitive_patterns:
        if re.search(pattern, path, re.IGNORECASE):
            return True
    
    return False


def _is_within_project(path: str, project_id: str) -> bool:
    """Check if a path is within the project root."""
    import os
    
    try:
        # Normalize paths
        abs_path = os.path.abspath(path)
        project_path = os.path.abspath(project_id)
        
        # Check if path is under project
        return abs_path.startswith(project_path + os.sep) or abs_path == project_path
    except Exception:
        return False


def register_tool_tier(tool_id: str, tier: PermissionTier) -> None:
    """
    Register a custom tool with its permission tier.
    
    Args:
        tool_id: The tool identifier
        tier: The permission tier to assign
    """
    TOOL_TIERS[tool_id] = tier


def get_tier_name(tier: PermissionTier) -> str:
    """Get human-readable tier name."""
    names = {
        PermissionTier.SAFE: "SAFE (Auto-execute)",
        PermissionTier.PROJECT: "PROJECT (Session approval)",
        PermissionTier.SYSTEM: "SYSTEM (Always confirm)",
    }
    return names.get(tier, f"Unknown ({tier})")
