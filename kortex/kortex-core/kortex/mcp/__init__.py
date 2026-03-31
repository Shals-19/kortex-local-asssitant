"""
KORTEX MCP Gateway - Model Context Protocol Integration

This module provides a unified gateway for all MCP (Model Context Protocol) servers:
- Windows MCP: OS-level operations
- Filesystem MCP: Extended file operations
- Git MCP: Version control operations

All MCP calls are routed through the Permission Engine for security.
Each MCP server is sandboxed and cannot access other MCP data.
"""

from .gateway import MCPGateway, MCPServer, gateway
from .config import MCPConfig

__all__ = [
    "MCPGateway",
    "MCPServer",
    "gateway",
    "MCPConfig",
]
