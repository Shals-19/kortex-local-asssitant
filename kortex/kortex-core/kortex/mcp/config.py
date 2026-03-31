"""
MCP Configuration - Settings for MCP servers

Configures which MCP servers are enabled, their scopes,
permission tier overrides, and allowed directories.
"""

from pydantic import BaseModel, Field
from typing import Dict, List, Optional
from pathlib import Path


class MCPServerConfig(BaseModel):
    """Configuration for a single MCP server"""
    enabled: bool = True
    command: List[str] = []
    args: List[str] = []
    default_tier: int = 2
    allowed_scopes: List[str] = ["project"]
    env: Dict[str, str] = {}
    

class MCPConfig(BaseModel):
    """
    Global configuration for MCP servers.
    
    Controls which servers are enabled, their scopes,
    and permission settings.
    """
    
    # Master enable/disable
    enabled: bool = Field(
        default=True,
        description="Enable/disable all MCP functionality"
    )
    
    # Individual server enables
    windows_mcp: bool = Field(
        default=True,
        description="Enable Windows MCP for OS operations"
    )
    filesystem_mcp: bool = Field(
        default=True,
        description="Enable Filesystem MCP for file operations"
    )
    git_mcp: bool = Field(
        default=True,
        description="Enable Git MCP for version control"
    )
    
    # Scope restrictions per MCP
    # "project" = limited to current project directory
    # "global" = can access system-wide resources
    scopes: Dict[str, List[str]] = Field(
        default={
            "windows": ["global"],
            "filesystem": ["project"],
            "git": ["project"]
        },
        description="Allowed scopes per MCP server"
    )
    
    # Custom tier overrides for specific operations
    # Format: "server_method" -> tier level
    tier_overrides: Dict[str, int] = Field(
        default={
            # Example overrides:
            # "windows_process_kill": 3,  # Force Tier 3 for killing processes
            # "filesystem_delete": 3,     # Force Tier 3 for file deletion
            # "git_push_force": 3,        # Force Tier 3 for force push
        },
        description="Permission tier overrides for specific operations"
    )
    
    # Allowed directories for filesystem MCP
    # Relative paths are resolved from project root
    allowed_directories: List[str] = Field(
        default=["."],
        description="Directories allowed for filesystem operations"
    )
    
    # Timeout settings
    connection_timeout: int = Field(
        default=30,
        description="Timeout in seconds for MCP server connection"
    )
    request_timeout: int = Field(
        default=60,
        description="Timeout in seconds for MCP requests"
    )
    
    # Auto-connect on startup
    auto_connect: bool = Field(
        default=False,
        description="Automatically connect to MCP servers on startup"
    )
    
    # Logging
    log_calls: bool = Field(
        default=True,
        description="Log all MCP calls for audit trail"
    )
    
    def get_tier(self, server: str, method: str) -> Optional[int]:
        """
        Get tier override for a specific operation.
        
        Args:
            server: MCP server name
            method: Method name
            
        Returns:
            Tier level if override exists, None otherwise
        """
        key = f"{server}_{method}"
        return self.tier_overrides.get(key)
        
    def is_scope_allowed(self, server: str, scope: str) -> bool:
        """
        Check if a scope is allowed for a server.
        
        Args:
            server: MCP server name
            scope: Requested scope ("project" or "global")
            
        Returns:
            True if scope is allowed
        """
        allowed = self.scopes.get(server, ["project"])
        return scope in allowed
        
    def get_server_config(self, server: str) -> Optional[MCPServerConfig]:
        """
        Get configuration for a specific server.
        
        Args:
            server: Server name
            
        Returns:
            Server configuration or None if disabled
        """
        enabled_map = {
            "windows": self.windows_mcp,
            "filesystem": self.filesystem_mcp,
            "git": self.git_mcp
        }
        
        if not enabled_map.get(server, False):
            return None
            
        return MCPServerConfig(
            enabled=True,
            allowed_scopes=self.scopes.get(server, ["project"]),
            default_tier=2
        )
        
    def resolve_directories(self, project_root: Path) -> List[Path]:
        """
        Resolve allowed directories relative to project root.
        
        Args:
            project_root: Project root directory
            
        Returns:
            List of resolved absolute paths
        """
        resolved = []
        for dir_path in self.allowed_directories:
            if Path(dir_path).is_absolute():
                resolved.append(Path(dir_path))
            else:
                resolved.append(project_root / dir_path)
        return resolved


class ProjectMCPConfig(BaseModel):
    """
    Project-level MCP configuration.
    
    Stored in project's .kortex/mcp.json
    Overrides global config for this project.
    """
    
    # Override global enables for this project
    filesystem_mcp: Optional[bool] = None
    git_mcp: Optional[bool] = None
    
    # Project-specific allowed directories
    allowed_directories: List[str] = Field(
        default=["."],
        description="Directories allowed for this project"
    )
    
    # Project-specific tier overrides
    tier_overrides: Dict[str, int] = Field(
        default={},
        description="Permission tier overrides for this project"
    )
    
    # Git remote whitelist (empty = all allowed)
    git_remote_whitelist: List[str] = Field(
        default=[],
        description="Allowed git remotes for push/pull"
    )
    
    def merge_with_global(self, global_config: MCPConfig) -> MCPConfig:
        """
        Merge project config with global config.
        Project settings override global settings.
        
        Args:
            global_config: Global MCP configuration
            
        Returns:
            Merged configuration
        """
        merged = global_config.model_copy()
        
        # Apply project overrides
        if self.filesystem_mcp is not None:
            merged.filesystem_mcp = self.filesystem_mcp
        if self.git_mcp is not None:
            merged.git_mcp = self.git_mcp
            
        # Merge allowed directories (project directories only)
        merged.allowed_directories = self.allowed_directories
        
        # Merge tier overrides
        merged.tier_overrides = {
            **global_config.tier_overrides,
            **self.tier_overrides
        }
        
        return merged


# Default global configuration
default_mcp_config = MCPConfig()
