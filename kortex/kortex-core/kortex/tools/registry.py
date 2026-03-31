"""Tool registry for KORTEX - manages tool registration, metadata, and execution."""

from typing import Callable, Any, Optional
from pydantic import BaseModel
from enum import Enum


class ToolMetadata(BaseModel):
    """Metadata describing a tool's capabilities and requirements."""
    
    id: str
    name: str
    description: str
    tier: int  # 1 = safe, 2 = review, 3 = dangerous
    parameter_schema: dict  # JSON Schema for parameters
    returns_schema: dict  # JSON Schema for return value
    requires_project: bool = False  # Whether tool needs active project context
    
    model_config = {"frozen": True}


class ToolRegistry:
    """Singleton registry for all available tools.
    
    Provides tool registration, lookup, and execution capabilities.
    Uses singleton pattern to ensure single source of truth for tools.
    """
    
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._tools = {}
        return cls._instance
    
    def register(self, metadata: ToolMetadata, handler: Callable) -> None:
        """Register a tool with its handler.
        
        Args:
            metadata: Tool metadata describing the tool
            handler: Async function that executes the tool
        """
        self._tools[metadata.id] = {
            'metadata': metadata,
            'handler': handler
        }
    
    def get(self, tool_id: str) -> Optional[dict]:
        """Get tool info by ID.
        
        Args:
            tool_id: Unique tool identifier
            
        Returns:
            Dict with 'metadata' and 'handler', or None if not found
        """
        return self._tools.get(tool_id)
    
    def list_tools(self) -> list[ToolMetadata]:
        """List all registered tools.
        
        Returns:
            List of ToolMetadata for all registered tools
        """
        return [t['metadata'] for t in self._tools.values()]
    
    def list_by_tier(self, tier: int) -> list[ToolMetadata]:
        """List tools filtered by tier.
        
        Args:
            tier: Tool tier (1, 2, or 3)
            
        Returns:
            List of ToolMetadata for tools at specified tier
        """
        return [t['metadata'] for t in self._tools.values() if t['metadata'].tier == tier]
    
    def get_tier(self, tool_id: str) -> int:
        """Get the tier of a tool.
        
        Args:
            tool_id: Unique tool identifier
            
        Returns:
            Tool tier (1-3), defaults to 3 (most restrictive) if unknown
        """
        tool = self._tools.get(tool_id)
        return tool['metadata'].tier if tool else 3
    
    async def execute(self, tool_id: str, params: dict) -> Any:
        """Execute a tool with given parameters.
        
        Args:
            tool_id: Unique tool identifier
            params: Parameters to pass to the tool handler
            
        Returns:
            Result from the tool handler
            
        Raises:
            ValueError: If tool_id is not found
        """
        tool = self._tools.get(tool_id)
        if not tool:
            raise ValueError(f"Unknown tool: {tool_id}")
        return await tool['handler'](params)
    
    def clear(self) -> None:
        """Clear all registered tools. Useful for testing."""
        self._tools = {}


# Global singleton instance
registry = ToolRegistry()


def tool(
    id: str,
    name: str,
    description: str,
    tier: int,
    schema: dict,
    returns: dict = None,
    requires_project: bool = False
):
    """Decorator to register tools with the global registry.
    
    Args:
        id: Unique tool identifier
        name: Human-readable tool name
        description: Description of what the tool does
        tier: Permission tier (1=safe, 2=review, 3=dangerous)
        schema: JSON Schema for input parameters
        returns: JSON Schema for return value (optional)
        requires_project: Whether tool needs active project context
        
    Returns:
        Decorator function that registers the tool
        
    Example:
        @tool(
            id="my_tool",
            name="My Tool",
            description="Does something useful",
            tier=1,
            schema={"type": "object", "properties": {...}}
        )
        async def my_tool(params: dict) -> dict:
            ...
    """
    def decorator(fn: Callable) -> Callable:
        metadata = ToolMetadata(
            id=id,
            name=name,
            description=description,
            tier=tier,
            parameter_schema=schema,
            returns_schema=returns or {},
            requires_project=requires_project
        )
        registry.register(metadata, fn)
        return fn
    return decorator
