from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog
from app.services.util import dumps, new_id


async def audit(
    session: AsyncSession,
    action_type: str,
    tier: int,
    project_id: str | None = None,
    payload: dict[str, Any] | None = None,
    result: str = "success",
) -> None:
    session.add(
        AuditLog(
            id=new_id(),
            project_id=project_id,
            action_type=action_type,
            tier=tier,
            payload=dumps(payload or {}),
            result=result,
        )
    )
