"""
WebSocket handler for real-time Kortex events.
"""

from fastapi import WebSocket, WebSocketDisconnect
from typing import Any
import logging
import json

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages WebSocket connections for real-time event broadcasting."""
    
    def __init__(self):
        self.active_connections: list[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        """Accept and register a new WebSocket connection."""
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"WebSocket connected. Total connections: {len(self.active_connections)}")
    
    def disconnect(self, websocket: WebSocket):
        """Remove a WebSocket connection."""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        logger.info(f"WebSocket disconnected. Total connections: {len(self.active_connections)}")
    
    async def send_personal(self, message: dict[str, Any], websocket: WebSocket):
        """Send a message to a specific connection."""
        try:
            await websocket.send_json(message)
        except Exception as e:
            logger.error(f"Failed to send personal message: {e}")
    
    async def broadcast(self, message: dict[str, Any]):
        """Broadcast a message to all connected clients."""
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                logger.error(f"Failed to broadcast to connection: {e}")
                disconnected.append(connection)
        
        # Clean up disconnected clients
        for connection in disconnected:
            self.disconnect(connection)
    
    async def broadcast_event(self, event_type: str, data: dict[str, Any]):
        """Broadcast a typed event to all connected clients."""
        await self.broadcast({
            "type": event_type,
            "data": data,
        })


# Global connection manager instance
manager = ConnectionManager()


async def websocket_endpoint(websocket: WebSocket):
    """Main WebSocket endpoint for real-time events."""
    await manager.connect(websocket)
    try:
        while True:
            # Receive and process incoming messages
            data = await websocket.receive_json()
            await handle_websocket_message(websocket, data)
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        manager.disconnect(websocket)


async def handle_websocket_message(websocket: WebSocket, data: dict[str, Any]):
    """Handle incoming WebSocket messages from clients."""
    message_type = data.get("type", "unknown")
    
    if message_type == "ping":
        # Respond to ping with pong
        await manager.send_personal({"type": "pong"}, websocket)
    
    elif message_type == "subscribe":
        # Subscribe to specific event types
        topics = data.get("topics", [])
        logger.info(f"Client subscribed to: {topics}")
        await manager.send_personal({
            "type": "subscribed",
            "topics": topics,
        }, websocket)
    
    elif message_type == "unsubscribe":
        # Unsubscribe from specific event types
        topics = data.get("topics", [])
        logger.info(f"Client unsubscribed from: {topics}")
        await manager.send_personal({
            "type": "unsubscribed",
            "topics": topics,
        }, websocket)
    
    else:
        # Unknown message type
        logger.warning(f"Unknown WebSocket message type: {message_type}")
        await manager.send_personal({
            "type": "error",
            "message": f"Unknown message type: {message_type}",
        }, websocket)


# ============================================================================
# Event emission helpers (to be used by other parts of the application)
# ============================================================================

async def emit_project_event(event: str, project_id: str, data: dict[str, Any] = None):
    """Emit a project-related event."""
    await manager.broadcast_event(f"project:{event}", {
        "project_id": project_id,
        **(data or {}),
    })


async def emit_problem_event(event: str, problem_id: str, project_id: str, data: dict[str, Any] = None):
    """Emit a problem-related event."""
    await manager.broadcast_event(f"problem:{event}", {
        "problem_id": problem_id,
        "project_id": project_id,
        **(data or {}),
    })


async def emit_workflow_event(event: str, workflow_id: str, data: dict[str, Any] = None):
    """Emit a workflow-related event."""
    await manager.broadcast_event(f"workflow:{event}", {
        "workflow_id": workflow_id,
        **(data or {}),
    })


async def emit_decision_event(event: str, decision_id: str, project_id: str, data: dict[str, Any] = None):
    """Emit a decision-related event."""
    await manager.broadcast_event(f"decision:{event}", {
        "decision_id": decision_id,
        "project_id": project_id,
        **(data or {}),
    })


async def emit_permission_event(event: str, request_id: str, data: dict[str, Any] = None):
    """Emit a permission-related event."""
    await manager.broadcast_event(f"permission:{event}", {
        "request_id": request_id,
        **(data or {}),
    })


async def emit_undo_event(event: str, operation_id: str, data: dict[str, Any] = None):
    """Emit an undo-related event."""
    await manager.broadcast_event(f"undo:{event}", {
        "operation_id": operation_id,
        **(data or {}),
    })


async def emit_system_event(event: str, data: dict[str, Any] = None):
    """Emit a system-level event."""
    await manager.broadcast_event(f"system:{event}", data or {})
