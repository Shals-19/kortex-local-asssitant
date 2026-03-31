"""
Windows MCP Integration - OS-level operations

Provides access to Windows system operations through MCP protocol.
Reference: https://github.com/CursorTouch/Windows-MCP

Security: All operations routed through Permission Engine
- System info: Tier 2 (PROJECT level)
- Process operations: Tier 2-3
- App launching: Tier 3 (SYSTEM level)
"""

from typing import Dict, List, Any, Optional
from .gateway import MCPServer, gateway

# Windows MCP server configuration
# Uses npx to run the Windows MCP server
windows_mcp = MCPServer(
    name="windows",
    command=["npx", "-y", "windows-mcp"],  # CursorTouch/Windows-MCP
    default_tier=2,
    allowed_scopes=["global"]  # Windows MCP operates at global scope
)

# Register with gateway
gateway.register(windows_mcp)


# =============================================================================
# System Information (Tier 2)
# =============================================================================

async def get_system_info() -> Dict[str, Any]:
    """
    Get Windows system information.
    
    Returns:
        Dict containing:
        - os_name: Operating system name
        - version: Windows version
        - build: Build number
        - hostname: Computer name
        - username: Current user
        - architecture: System architecture (x64, ARM64)
    """
    return await gateway.call("windows", "system_info")


async def get_hardware_info() -> Dict[str, Any]:
    """
    Get hardware information.
    
    Returns:
        Dict containing CPU, memory, disk information
    """
    return await gateway.call("windows", "hardware_info")


async def get_network_info() -> Dict[str, Any]:
    """
    Get network interface information.
    
    Returns:
        List of network interfaces with IP addresses
    """
    return await gateway.call("windows", "network_info")


# =============================================================================
# Process Management (Tier 2-3)
# =============================================================================

async def list_processes(
    filter_name: str = None,
    include_system: bool = False
) -> List[Dict[str, Any]]:
    """
    List running processes.
    
    Args:
        filter_name: Optional filter by process name
        include_system: Include system processes
        
    Returns:
        List of process info dicts with:
        - pid: Process ID
        - name: Process name
        - memory_mb: Memory usage in MB
        - cpu_percent: CPU usage percentage
    """
    params = {}
    if filter_name:
        params["filter"] = filter_name
    if include_system:
        params["include_system"] = True
    return await gateway.call("windows", "process_list", params)


async def get_process(pid: int) -> Dict[str, Any]:
    """
    Get details for a specific process.
    
    Args:
        pid: Process ID
        
    Returns:
        Process details including command line, start time, etc.
    """
    return await gateway.call("windows", "process_get", {"pid": pid})


async def kill_process(pid: int, force: bool = False) -> bool:
    """
    Kill a process by PID.
    
    WARNING: This is a Tier 3 operation requiring explicit approval.
    
    Args:
        pid: Process ID to kill
        force: Force kill without graceful shutdown
        
    Returns:
        True if process was killed
    """
    return await gateway.call("windows", "process_kill", {
        "pid": pid,
        "force": force
    })


# =============================================================================
# Environment Variables (Tier 2)
# =============================================================================

async def get_environment() -> Dict[str, str]:
    """
    Get all environment variables.
    
    Returns:
        Dict of environment variable name -> value
    """
    return await gateway.call("windows", "env_list")


async def get_env_variable(name: str) -> Optional[str]:
    """
    Get a specific environment variable.
    
    Args:
        name: Environment variable name
        
    Returns:
        Variable value or None if not set
    """
    result = await gateway.call("windows", "env_get", {"name": name})
    return result.get("value")


# =============================================================================
# Application Control (Tier 3)
# =============================================================================

async def open_application(path: str, args: List[str] = None) -> Dict[str, Any]:
    """
    Open an application.
    
    WARNING: This is a Tier 3 operation requiring explicit approval.
    
    Args:
        path: Path to application or app name
        args: Command line arguments
        
    Returns:
        Dict with:
        - pid: Process ID of launched app
        - success: Whether launch succeeded
    """
    params = {"path": path}
    if args:
        params["args"] = args
    return await gateway.call("windows", "app_open", params)


async def open_url(url: str) -> bool:
    """
    Open a URL in the default browser.
    
    Args:
        url: URL to open
        
    Returns:
        True if URL was opened
    """
    return await gateway.call("windows", "open_url", {"url": url})


async def open_file(path: str) -> bool:
    """
    Open a file with its default application.
    
    Args:
        path: Path to file
        
    Returns:
        True if file was opened
    """
    return await gateway.call("windows", "open_file", {"path": path})


# =============================================================================
# Window Management (Tier 2)
# =============================================================================

async def list_windows() -> List[Dict[str, Any]]:
    """
    List open windows.
    
    Returns:
        List of window info dicts with:
        - hwnd: Window handle
        - title: Window title
        - process_name: Owning process name
        - pid: Process ID
    """
    return await gateway.call("windows", "window_list")


async def focus_window(hwnd: int) -> bool:
    """
    Focus a window by handle.
    
    Args:
        hwnd: Window handle
        
    Returns:
        True if window was focused
    """
    return await gateway.call("windows", "window_focus", {"hwnd": hwnd})


# =============================================================================
# Clipboard (Tier 2)
# =============================================================================

async def get_clipboard() -> str:
    """
    Get clipboard text content.
    
    Returns:
        Current clipboard text
    """
    result = await gateway.call("windows", "clipboard_get")
    return result.get("text", "")


async def set_clipboard(text: str) -> bool:
    """
    Set clipboard text content.
    
    Args:
        text: Text to copy to clipboard
        
    Returns:
        True if successful
    """
    return await gateway.call("windows", "clipboard_set", {"text": text})


# =============================================================================
# Notifications (Tier 2)
# =============================================================================

async def show_notification(
    title: str,
    message: str,
    timeout_ms: int = 5000
) -> bool:
    """
    Show a Windows notification.
    
    Args:
        title: Notification title
        message: Notification body text
        timeout_ms: Display duration in milliseconds
        
    Returns:
        True if notification was shown
    """
    return await gateway.call("windows", "notification_show", {
        "title": title,
        "message": message,
        "timeout": timeout_ms
    })
