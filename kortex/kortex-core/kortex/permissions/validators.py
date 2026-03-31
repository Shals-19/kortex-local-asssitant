"""
Security validators for KORTEX permission engine.

Provides:
- Command pattern sanitization (injection protection)
- Disallowed pattern list (user-configurable blocklist)
- Path validation (prevent escaping project root for Tier 1)
"""

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set


class CommandValidationError(Exception):
    """Raised when command validation fails."""
    pass


class PathValidationError(Exception):
    """Raised when path validation fails."""
    pass


# =====================
# Command Validation
# =====================

# Dangerous shell metacharacters and patterns
DANGEROUS_PATTERNS = [
    r";\s*rm\s",           # Command chaining with rm
    r";\s*del\s",          # Command chaining with del (Windows)
    r"\|\s*rm\s",          # Pipe to rm
    r"`[^`]+`",            # Backtick command substitution
    r"\$\([^)]+\)",        # $() command substitution
    r"\$\{[^}]+\}",        # ${} variable expansion (can be dangerous)
    r">\s*/dev/",          # Redirect to device files
    r">\s*[A-Z]:\\",       # Redirect to Windows root
    r"&&\s*rm\s",          # AND with rm
    r"\|\|\s*rm\s",        # OR with rm
    r">\s*/etc/",          # Write to /etc
    r">\s*~/.ssh",         # Write to SSH config
    r"curl.*\|.*sh",       # Curl pipe to shell
    r"wget.*\|.*sh",       # Wget pipe to shell
    r"eval\s",             # eval command
    r"exec\s",             # exec command
    r"source\s",           # source command
    r"\.\s+/",             # . (dot) command
]

# Commands that should always be blocked
BLOCKED_COMMANDS = [
    "rm -rf /",
    "rm -rf /*",
    "rm -rf ~",
    "rm -rf .",
    ":(){ :|:& };:",       # Fork bomb
    "dd if=/dev/zero",
    "mkfs",
    "format c:",
    "del /f /s /q c:\\",
    "shutdown",
    "reboot",
    "halt",
    "poweroff",
    "init 0",
    "init 6",
]

# User-configurable blocklist (can be extended at runtime)
_custom_blocklist: Set[str] = set()


def add_to_blocklist(pattern: str) -> None:
    """Add a pattern to the custom blocklist."""
    _custom_blocklist.add(pattern)


def remove_from_blocklist(pattern: str) -> None:
    """Remove a pattern from the custom blocklist."""
    _custom_blocklist.discard(pattern)


def get_blocklist() -> List[str]:
    """Get current blocklist (built-in + custom)."""
    return BLOCKED_COMMANDS + list(_custom_blocklist)


def validate_command(command: str) -> str:
    """
    Validate a command string for injection attacks.
    
    Args:
        command: The command string to validate
        
    Returns:
        The validated command string
        
    Raises:
        CommandValidationError: If validation fails
    """
    if not command or not command.strip():
        raise CommandValidationError("Empty command")
    
    command_lower = command.lower().strip()
    
    # Check blocked commands
    for blocked in BLOCKED_COMMANDS:
        if blocked.lower() in command_lower:
            raise CommandValidationError(
                f"Blocked command pattern detected: {blocked}"
            )
    
    # Check custom blocklist
    for blocked in _custom_blocklist:
        if blocked.lower() in command_lower:
            raise CommandValidationError(
                f"Custom blocked pattern detected: {blocked}"
            )
    
    # Check dangerous patterns
    for pattern in DANGEROUS_PATTERNS:
        if re.search(pattern, command, re.IGNORECASE):
            raise CommandValidationError(
                f"Dangerous pattern detected: {pattern}"
            )
    
    # Check for excessive redirects/pipes (potential chain attack)
    pipe_count = command.count("|")
    redirect_count = command.count(">") + command.count("<")
    
    if pipe_count > 5:
        raise CommandValidationError(
            f"Too many pipes ({pipe_count}): potential chain attack"
        )
    
    if redirect_count > 3:
        raise CommandValidationError(
            f"Too many redirects ({redirect_count}): potential attack"
        )
    
    return command


def sanitize_command(command: str) -> str:
    """
    Sanitize a command by escaping potentially dangerous characters.
    
    Note: This is a best-effort sanitization. For untrusted input,
    validation should be used instead.
    
    Args:
        command: The command to sanitize
        
    Returns:
        Sanitized command string
    """
    # Remove null bytes
    command = command.replace("\x00", "")
    
    # Remove ANSI escape sequences
    ansi_escape = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")
    command = ansi_escape.sub("", command)
    
    # Normalize whitespace
    command = " ".join(command.split())
    
    return command


# =====================
# Path Validation
# =====================

# Sensitive paths that should never be accessible in SAFE tier
SENSITIVE_PATHS = [
    # Unix system paths
    "/etc/passwd",
    "/etc/shadow",
    "/etc/sudoers",
    "/root",
    "/var/log/auth.log",
    # User sensitive paths
    "~/.ssh",
    "~/.gnupg",
    "~/.aws",
    "~/.azure",
    "~/.config/gcloud",
    # Windows system paths
    "C:\\Windows\\System32",
    "C:\\Windows\\SysWOW64",
    # Common secret locations
    ".env",
    ".env.local",
    ".env.production",
    "secrets.json",
    "credentials.json",
    ".npmrc",  # May contain tokens
    ".pypirc",  # May contain tokens
]

# File extensions that indicate sensitive content
SENSITIVE_EXTENSIONS = [
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".crt",
    ".cer",
    ".der",
    ".keystore",
    ".jks",
]

# Path traversal patterns
TRAVERSAL_PATTERNS = [
    r"\.\./",           # Unix traversal
    r"\.\.\\",          # Windows traversal
    r"%2e%2e/",         # URL encoded
    r"%2e%2e\\",        # URL encoded Windows
    r"\.\.%2f",         # Mixed encoding
    r"\.\.%5c",         # Mixed encoding Windows
]


def validate_path(
    path: str,
    project_root: Optional[str] = None,
    allow_outside_project: bool = False,
    allow_sensitive: bool = False,
) -> str:
    """
    Validate a file path for security issues.
    
    Args:
        path: The path to validate
        project_root: Project root directory for containment check
        allow_outside_project: Whether to allow paths outside project
        allow_sensitive: Whether to allow sensitive paths
        
    Returns:
        The validated (resolved) path
        
    Raises:
        PathValidationError: If validation fails
    """
    if not path or not path.strip():
        raise PathValidationError("Empty path")
    
    path = path.strip()
    
    # Check for path traversal attempts
    for pattern in TRAVERSAL_PATTERNS:
        if re.search(pattern, path, re.IGNORECASE):
            raise PathValidationError(
                f"Path traversal attempt detected: {pattern}"
            )
    
    # Normalize the path
    try:
        # Expand user home
        expanded = os.path.expanduser(path)
        # Resolve to absolute path
        resolved = os.path.abspath(expanded)
    except Exception as e:
        raise PathValidationError(f"Failed to resolve path: {e}")
    
    # Check sensitive paths
    if not allow_sensitive:
        path_lower = resolved.lower()
        
        for sensitive in SENSITIVE_PATHS:
            sensitive_resolved = os.path.abspath(os.path.expanduser(sensitive)).lower()
            if path_lower == sensitive_resolved or path_lower.startswith(sensitive_resolved):
                raise PathValidationError(
                    f"Access to sensitive path denied: {sensitive}"
                )
        
        # Check sensitive extensions
        ext = os.path.splitext(resolved)[1].lower()
        if ext in SENSITIVE_EXTENSIONS:
            raise PathValidationError(
                f"Access to sensitive file type denied: {ext}"
            )
    
    # Check project containment
    if project_root and not allow_outside_project:
        project_resolved = os.path.abspath(project_root)
        
        if not resolved.startswith(project_resolved + os.sep) and resolved != project_resolved:
            raise PathValidationError(
                f"Path escapes project root: {resolved} not under {project_resolved}"
            )
    
    return resolved


def is_path_safe(
    path: str,
    project_root: Optional[str] = None,
) -> bool:
    """
    Check if a path is safe (convenience function).
    
    Args:
        path: The path to check
        project_root: Project root for containment
        
    Returns:
        True if path is safe, False otherwise
    """
    try:
        validate_path(path, project_root=project_root)
        return True
    except PathValidationError:
        return False


def normalize_path(path: str) -> str:
    """
    Normalize a path without validation.
    
    Args:
        path: The path to normalize
        
    Returns:
        Normalized absolute path
    """
    return os.path.abspath(os.path.expanduser(path))


# =====================
# Parameter Sanitization
# =====================

# Keys that may contain sensitive values (don't log these)
SENSITIVE_KEYS = [
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "auth",
    "credential",
    "private_key",
    "access_key",
]


def sanitize_params(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    Sanitize parameters dict by cleaning values.
    
    Args:
        params: The parameters to sanitize
        
    Returns:
        Sanitized parameters dict
    """
    if not params:
        return {}
    
    sanitized = {}
    
    for key, value in params.items():
        # Handle string values
        if isinstance(value, str):
            # Remove null bytes
            value = value.replace("\x00", "")
            
            # Normalize unicode
            try:
                value = value.encode("utf-8", errors="ignore").decode("utf-8")
            except Exception:
                pass
            
            # Strip excessive whitespace
            if len(value) > 10000:
                value = value[:10000] + "...[truncated]"
        
        # Handle nested dicts
        elif isinstance(value, dict):
            value = sanitize_params(value)
        
        # Handle lists
        elif isinstance(value, list):
            value = [
                sanitize_params(v) if isinstance(v, dict)
                else v.replace("\x00", "") if isinstance(v, str)
                else v
                for v in value
            ]
        
        sanitized[key] = value
    
    return sanitized


def mask_sensitive_params(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    Mask sensitive parameter values for logging.
    
    Args:
        params: The parameters to mask
        
    Returns:
        Masked parameters (sensitive values replaced with ***)
    """
    if not params:
        return {}
    
    masked = {}
    
    for key, value in params.items():
        key_lower = key.lower()
        
        # Check if key indicates sensitive value
        is_sensitive = any(
            sensitive in key_lower
            for sensitive in SENSITIVE_KEYS
        )
        
        if is_sensitive:
            masked[key] = "***"
        elif isinstance(value, dict):
            masked[key] = mask_sensitive_params(value)
        else:
            masked[key] = value
    
    return masked


def validate_params(
    params: Dict[str, Any],
    required_keys: Optional[List[str]] = None,
    allowed_keys: Optional[List[str]] = None,
) -> List[str]:
    """
    Validate parameter dict structure.
    
    Args:
        params: Parameters to validate
        required_keys: Keys that must be present
        allowed_keys: Only these keys are allowed (if specified)
        
    Returns:
        List of validation error messages (empty if valid)
    """
    errors = []
    
    if required_keys:
        for key in required_keys:
            if key not in params:
                errors.append(f"Missing required parameter: {key}")
    
    if allowed_keys:
        for key in params:
            if key not in allowed_keys:
                errors.append(f"Unexpected parameter: {key}")
    
    return errors
