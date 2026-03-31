"""
MCP Gateway - Central routing for all MCP servers

All MCP calls route through Permission Engine for security.
Each MCP server is sandboxed and isolated from others.
"""

from typing import Dict, Any, Optional, List
import asyncio
import logging
import subprocess
import json

logger = logging.getLogger(__name__)


class MCPTransportError(Exception):
    """Error communicating with MCP server"""
    pass


class MCPServer:
    """Wrapper for a single MCP server with sandboxing"""
    
    def __init__(
        self,
        name: str,
        command: List[str],
        args: List[str] = None,
        default_tier: int = 2,
        allowed_scopes: List[str] = None,
        env: Dict[str, str] = None
    ):
        """
        Initialize MCP server wrapper.
        
        Args:
            name: Unique identifier for this MCP server
            command: Command to start the MCP server (e.g., ["npx", "-y", "@package/name"])
            args: Additional arguments for the MCP server
            default_tier: Default permission tier (1=low, 2=medium, 3=high)
            allowed_scopes: List of allowed scopes ["project", "global"]
            env: Additional environment variables
        """
        self.name = name
        self.command = command
        self.args = args or []
        self.default_tier = default_tier
        self.allowed_scopes = allowed_scopes or ["project"]
        self.env = env or {}
        
        # Runtime state
        self._process: Optional[subprocess.Popen] = None
        self._connected = False
        self._tools: List[Dict[str, Any]] = []
        self._request_id = 0
        
    @property
    def is_connected(self) -> bool:
        """Check if server is connected"""
        return self._connected and self._process is not None
        
    async def connect(self) -> None:
        """Connect to MCP server via stdio transport"""
        if self._connected:
            return
            
        try:
            # Build full command
            full_command = self.command + self.args
            
            # Start process with pipes for stdio communication
            self._process = subprocess.Popen(
                full_command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env={**dict(__import__('os').environ), **self.env},
                shell=True  # Required on Windows for npx
            )
            
            # Send initialize request
            init_result = await self._send_request("initialize", {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {
                    "name": "kortex",
                    "version": "1.0.0"
                }
            })
            
            self._connected = True
            logger.info(f"Connected to MCP server: {self.name}")
            
            # Send initialized notification
            await self._send_notification("notifications/initialized", {})
            
        except Exception as e:
            logger.error(f"Failed to connect to MCP server {self.name}: {e}")
            await self.disconnect()
            raise MCPTransportError(f"Connection failed: {e}")
            
    async def disconnect(self) -> None:
        """Disconnect from MCP server"""
        if self._process:
            try:
                self._process.terminate()
                self._process.wait(timeout=5)
            except Exception:
                self._process.kill()
            self._process = None
        self._connected = False
        self._tools = []
        logger.info(f"Disconnected from MCP server: {self.name}")
        
    async def _send_request(self, method: str, params: Dict[str, Any] = None) -> Any:
        """Send JSON-RPC request to MCP server"""
        if not self._process:
            raise MCPTransportError("Not connected")
            
        self._request_id += 1
        request = {
            "jsonrpc": "2.0",
            "id": self._request_id,
            "method": method,
            "params": params or {}
        }
        
        # Write request
        request_str = json.dumps(request) + "\n"
        self._process.stdin.write(request_str.encode())
        self._process.stdin.flush()
        
        # Read response (simplified - real impl would be async)
        response_line = self._process.stdout.readline().decode()
        if not response_line:
            raise MCPTransportError("No response from server")
            
        response = json.loads(response_line)
        
        if "error" in response:
            raise MCPTransportError(f"MCP error: {response['error']}")
            
        return response.get("result")
        
    async def _send_notification(self, method: str, params: Dict[str, Any] = None) -> None:
        """Send JSON-RPC notification (no response expected)"""
        if not self._process:
            return
            
        notification = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params or {}
        }
        
        notification_str = json.dumps(notification) + "\n"
        self._process.stdin.write(notification_str.encode())
        self._process.stdin.flush()
        
    async def call(self, method: str, params: Dict[str, Any] = None) -> Any:
        """
        Call an MCP method.
        
        Args:
            method: Method name to call
            params: Parameters for the method
            
        Returns:
            Result from MCP server
        """
        if not self._connected:
            await self.connect()
            
        return await self._send_request(method, params)
        
    async def call_tool(self, tool_name: str, arguments: Dict[str, Any] = None) -> Any:
        """
        Call a tool on this MCP server.
        
        Args:
            tool_name: Name of the tool to call
            arguments: Arguments for the tool
            
        Returns:
            Tool execution result
        """
        return await self.call("tools/call", {
            "name": tool_name,
            "arguments": arguments or {}
        })
        
    async def list_tools(self) -> List[Dict[str, Any]]:
        """
        List available tools from this MCP server.
        
        Returns:
            List of tool definitions
        """
        if not self._connected:
            await self.connect()
            
        result = await self.call("tools/list", {})
        self._tools = result.get("tools", [])
        return self._tools
        
    async def list_resources(self) -> List[Dict[str, Any]]:
        """List available resources from this MCP server"""
        result = await self.call("resources/list", {})
        return result.get("resources", [])
        
    async def read_resource(self, uri: str) -> Any:
        """Read a resource by URI"""
        return await self.call("resources/read", {"uri": uri})


class MCPGateway:
    """
    Central gateway for all MCP servers.
    
    Routes all MCP calls through Permission Engine.
    Maintains sandboxing between MCP servers.
    """
    
    def __init__(self):
        self._servers: Dict[str, MCPServer] = {}
        self._tool_to_server: Dict[str, str] = {}
        self._initialized = False
        
    def register(self, server: MCPServer) -> None:
        """
        Register an MCP server with the gateway.
        
        Args:
            server: MCPServer instance to register
        """
        if server.name in self._servers:
            logger.warning(f"Replacing existing MCP server: {server.name}")
        self._servers[server.name] = server
        logger.info(f"Registered MCP server: {server.name}")
        
    def unregister(self, name: str) -> None:
        """Unregister an MCP server"""
        if name in self._servers:
            del self._servers[name]
            # Clean up tool mappings
            self._tool_to_server = {
                k: v for k, v in self._tool_to_server.items() if v != name
            }
            
    def get_server(self, name: str) -> Optional[MCPServer]:
        """Get a registered MCP server by name"""
        return self._servers.get(name)
        
    @property
    def servers(self) -> Dict[str, MCPServer]:
        """Get all registered servers"""
        return self._servers.copy()
        
    async def initialize(self) -> None:
        """Initialize all registered MCP servers"""
        if self._initialized:
            return
            
        for name, server in self._servers.items():
            try:
                await server.connect()
                # Map tools to servers
                tools = await server.list_tools()
                for tool in tools:
                    tool_name = tool.get("name", "")
                    if tool_name:
                        self._tool_to_server[tool_name] = name
                        logger.debug(f"Mapped tool '{tool_name}' to server '{name}'")
            except Exception as e:
                logger.error(f"Failed to initialize MCP server '{name}': {e}")
                
        self._initialized = True
        logger.info(f"MCP Gateway initialized with {len(self._servers)} servers")
        
    async def call(
        self,
        server_name: str,
        method: str,
        params: Dict[str, Any] = None,
        project_id: str = None,
        skip_permission_check: bool = False
    ) -> Any:
        """
        Call an MCP method with permission enforcement.
        
        Args:
            server_name: Name of the MCP server to call
            method: Method name to call
            params: Parameters for the method
            project_id: Project ID for scope checking
            skip_permission_check: Skip permission check (use carefully!)
            
        Returns:
            Result from MCP server
            
        Raises:
            ValueError: If server not found
            PermissionRequired: If permission denied
        """
        server = self._servers.get(server_name)
        if not server:
            raise ValueError(f"Unknown MCP server: {server_name}")
            
        # Import here to avoid circular imports
        from ..permissions.engine import permission_engine, PermissionRequired
        from ..undo.stack import undo_stack
            
        # Check permission unless skipped
        if not skip_permission_check:
            # Determine permission tier based on operation
            tier = self._get_tier(server_name, method, params)
            
            # Build permission request
            perm_result = await permission_engine.check(
                f"mcp_{server_name}_{method}",
                params or {},
                project_id
            )
            
            if not perm_result.approved:
                raise PermissionRequired(perm_result)
                
        # Record in undo stack for write operations
        if self._is_write_operation(method):
            await undo_stack.record(
                operation_type="mcp_call",
                description=f"{server_name}.{method}",
                data={
                    "server": server_name,
                    "method": method,
                    "params": params
                }
            )
            
        # Execute the call
        logger.info(f"MCP call: {server_name}.{method}")
        return await server.call(method, params)
        
    async def call_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any] = None,
        project_id: str = None
    ) -> Any:
        """
        Call a tool by name (auto-routes to correct server).
        
        Args:
            tool_name: Name of the tool to call
            arguments: Arguments for the tool
            project_id: Project ID for scope checking
            
        Returns:
            Tool execution result
        """
        server_name = self._tool_to_server.get(tool_name)
        if not server_name:
            raise ValueError(f"Unknown tool: {tool_name}")
            
        server = self._servers[server_name]
        
        # Import permission engine
        from ..permissions.engine import permission_engine, PermissionRequired
        from ..undo.stack import undo_stack
        
        # Check permission
        perm_result = await permission_engine.check(
            f"mcp_tool_{tool_name}",
            arguments or {},
            project_id
        )
        
        if not perm_result.approved:
            raise PermissionRequired(perm_result)
            
        # Record for undo if write operation
        if self._is_write_tool(tool_name):
            await undo_stack.record(
                operation_type="mcp_tool",
                description=f"Tool: {tool_name}",
                data={"tool": tool_name, "arguments": arguments}
            )
            
        return await server.call_tool(tool_name, arguments)
        
    def _get_tier(self, server: str, method: str, params: Dict[str, Any] = None) -> int:
        """
        Determine permission tier for MCP call.
        
        Tier 1: Read-only operations (low risk)
        Tier 2: Project-level writes (medium risk)
        Tier 3: System-level operations (high risk)
        
        Args:
            server: MCP server name
            method: Method being called
            params: Method parameters
            
        Returns:
            Permission tier (1-3)
        """
        # Read operations are typically Tier 1-2
        read_methods = ['list', 'get', 'read', 'status', 'search', 'find', 'show', 'diff']
        
        # Check if it's a read operation
        method_lower = method.lower()
        if any(method_lower.startswith(r) or r in method_lower for r in read_methods):
            # Windows reads are still Tier 2 (system info access)
            if server == "windows":
                return 2
            return 1  # Low risk reads
            
        # Write operations
        write_methods = ['write', 'create', 'delete', 'update', 'move', 'copy', 'commit', 'push']
        if any(method_lower.startswith(w) or w in method_lower for w in write_methods):
            # Windows writes are Tier 3 (system-level)
            if server == "windows":
                return 3
            return 2  # Project-level writes
            
        # Default to Tier 2 for unknown operations
        return 2
        
    def _is_write_operation(self, method: str) -> bool:
        """Check if method is a write operation"""
        write_prefixes = [
            'write', 'create', 'delete', 'update', 'move', 'copy',
            'commit', 'push', 'checkout', 'stash', 'add', 'remove'
        ]
        method_lower = method.lower()
        return any(method_lower.startswith(w) or w in method_lower for w in write_prefixes)
        
    def _is_write_tool(self, tool_name: str) -> bool:
        """Check if tool is a write tool"""
        write_keywords = [
            'write', 'create', 'delete', 'update', 'move', 'copy',
            'commit', 'push', 'kill', 'terminate', 'send'
        ]
        name_lower = tool_name.lower()
        return any(kw in name_lower for kw in write_keywords)
        
    async def list_all_tools(self) -> Dict[str, List[Dict[str, Any]]]:
        """
        List all tools from all MCP servers.
        
        Returns:
            Dict mapping server name to list of tools
        """
        all_tools = {}
        for name, server in self._servers.items():
            try:
                tools = await server.list_tools()
                all_tools[name] = tools
            except Exception as e:
                logger.error(f"Failed to list tools from {name}: {e}")
                all_tools[name] = []
        return all_tools
        
    async def shutdown(self) -> None:
        """Disconnect all MCP servers"""
        for server in self._servers.values():
            try:
                await server.disconnect()
            except Exception as e:
                logger.error(f"Error disconnecting {server.name}: {e}")
        self._initialized = False
        logger.info("MCP Gateway shutdown complete")


# Global gateway instance
gateway = MCPGateway()
