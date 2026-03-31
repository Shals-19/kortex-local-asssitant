"""
FastAPI dependencies for Kortex API.
Provides dependency injection for database sessions, engines, and services.
"""

from typing import AsyncGenerator, Optional
from contextlib import asynccontextmanager


# ============================================================================
# Database Session Dependency
# ============================================================================

async def get_db() -> AsyncGenerator:
    """
    Dependency that provides a database session.
    
    Usage:
        @router.get("/items")
        async def get_items(db=Depends(get_db)):
            ...
    """
    from kortex.storage.database import get_session
    async with get_session() as session:
        yield session


# ============================================================================
# Permission Engine Dependency
# ============================================================================

# Global permission engine instance
_permission_engine: Optional["PermissionEngine"] = None


class PermissionEngine:
    """
    Engine for managing permission requests and approvals.
    Ensures Kortex asks before performing potentially dangerous operations.
    """
    
    def __init__(self):
        self.pending_requests: dict = {}
        self.approved_permissions: dict = {}
    
    async def request_permission(
        self,
        permission_type: str,
        resource: str,
        action: str,
        reason: str,
        risk_level: str = "medium",
    ) -> str:
        """
        Request permission for an action.
        Returns a request_id that can be used for approval.
        """
        import uuid
        from datetime import datetime
        
        request_id = str(uuid.uuid4())
        self.pending_requests[request_id] = {
            "id": request_id,
            "permission_type": permission_type,
            "resource": resource,
            "action": action,
            "reason": reason,
            "risk_level": risk_level,
            "requested_at": datetime.utcnow(),
        }
        return request_id
    
    async def check_permission(
        self,
        permission_type: str,
        resource: str,
        action: str,
    ) -> bool:
        """Check if a permission has been granted."""
        key = f"{permission_type}:{resource}:{action}"
        return key in self.approved_permissions
    
    async def approve(self, request_id: str, scope: str = "once") -> bool:
        """Approve a permission request."""
        if request_id not in self.pending_requests:
            return False
        
        request = self.pending_requests.pop(request_id)
        
        if scope in ("session", "always"):
            key = f"{request['permission_type']}:{request['resource']}:{request['action']}"
            self.approved_permissions[key] = {
                "scope": scope,
                "approved_at": request["requested_at"],
            }
        
        return True
    
    async def deny(self, request_id: str) -> bool:
        """Deny a permission request."""
        if request_id not in self.pending_requests:
            return False
        self.pending_requests.pop(request_id)
        return True
    
    def get_pending_requests(self) -> list:
        """Get all pending permission requests."""
        return list(self.pending_requests.values())


def get_permission_engine() -> PermissionEngine:
    """
    Dependency that provides the permission engine.
    
    Usage:
        @router.post("/action")
        async def do_action(permission_engine=Depends(get_permission_engine)):
            ...
    """
    global _permission_engine
    if _permission_engine is None:
        _permission_engine = PermissionEngine()
    return _permission_engine


# ============================================================================
# Undo Stack Dependency
# ============================================================================

# Global undo stack instance
_undo_stack: Optional["UndoStack"] = None


class UndoStack:
    """
    Stack for tracking undoable operations.
    Allows reverting recent changes.
    """
    
    def __init__(self, max_size: int = 100):
        self.max_size = max_size
        self.operations: list = []
    
    async def push(
        self,
        operation_type: str,
        target_type: str,
        target_id: str,
        description: str,
        undo_data: dict,
        reversible: bool = True,
    ) -> str:
        """Push an operation onto the undo stack."""
        import uuid
        from datetime import datetime
        
        operation_id = str(uuid.uuid4())
        operation = {
            "id": operation_id,
            "operation_type": operation_type,
            "target_type": target_type,
            "target_id": target_id,
            "description": description,
            "undo_data": undo_data,
            "reversible": reversible,
            "created_at": datetime.utcnow(),
        }
        
        self.operations.append(operation)
        
        # Trim stack if too large
        while len(self.operations) > self.max_size:
            self.operations.pop(0)
        
        return operation_id
    
    async def pop(self) -> Optional[dict]:
        """Pop the most recent operation from the stack."""
        if not self.operations:
            return None
        return self.operations.pop()
    
    async def get(self, operation_id: str) -> Optional[dict]:
        """Get a specific operation by ID."""
        for op in self.operations:
            if op["id"] == operation_id:
                return op
        return None
    
    async def remove(self, operation_id: str) -> bool:
        """Remove a specific operation from the stack."""
        for i, op in enumerate(self.operations):
            if op["id"] == operation_id:
                self.operations.pop(i)
                return True
        return False
    
    def get_stack(self) -> list:
        """Get all operations in the stack (most recent last)."""
        return list(self.operations)
    
    def can_undo(self) -> bool:
        """Check if there are any undoable operations."""
        return any(op.get("reversible", True) for op in self.operations)
    
    @property
    def size(self) -> int:
        """Get the current stack size."""
        return len(self.operations)


def get_undo_stack() -> UndoStack:
    """
    Dependency that provides the undo stack.
    
    Usage:
        @router.post("/items")
        async def create_item(undo_stack=Depends(get_undo_stack)):
            await undo_stack.push(...)
    """
    global _undo_stack
    if _undo_stack is None:
        _undo_stack = UndoStack()
    return _undo_stack


# ============================================================================
# Ollama Client Dependency
# ============================================================================

def get_ollama_client():
    """
    Dependency that provides the Ollama client.
    
    Usage:
        @router.post("/ask")
        async def ask(ollama=Depends(get_ollama_client)):
            ...
    """
    from kortex.main import get_ollama_client as _get_ollama_client
    return _get_ollama_client()


# ============================================================================
# Common Query Parameters
# ============================================================================

class PaginationParams:
    """Common pagination parameters."""
    
    def __init__(
        self,
        page: int = 1,
        page_size: int = 50,
    ):
        self.page = max(1, page)
        self.page_size = min(100, max(1, page_size))
        self.offset = (self.page - 1) * self.page_size


def get_pagination(
    page: int = 1,
    page_size: int = 50,
) -> PaginationParams:
    """Dependency for pagination parameters."""
    return PaginationParams(page=page, page_size=page_size)
