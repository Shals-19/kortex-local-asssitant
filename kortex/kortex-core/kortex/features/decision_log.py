"""
Decision Log for tracking architectural decisions.
Phase 4 Intelligence: p4-decision-log
"""

from typing import List, Optional, Dict
from datetime import datetime
import json
from ..storage.database import get_session
from ..storage import crud
from ..undo.stack import undo_stack


class DecisionLog:
    """Track and query architectural decisions"""
    
    async def log(
        self, 
        project_id: str, 
        title: str, 
        rationale: str,
        context: Optional[str] = None,
        alternatives_considered: Optional[List[str]] = None
    ) -> Dict:
        """Log a decision"""
        async with get_session() as session:
            # Record undo operation
            await undo_stack.record(
                operation_type="db_create",
                table_name="decisions",
                description=f"Log decision: {title}"
            )
            
            # Convert alternatives to JSON string
            alternatives_json = json.dumps(alternatives_considered or [])
            
            decision = await crud.create_decision(
                session,
                project_id=project_id,
                title=title,
                rationale=rationale,
                context=context,
                alternatives_considered=alternatives_json
            )
            
            await session.commit()
            
            return {
                "id": decision.id,
                "title": decision.title,
                "rationale": decision.rationale,
                "created_at": decision.created_at.isoformat() if decision.created_at else None
            }
            
    async def supersede(
        self, 
        decision_id: str, 
        new_decision_id: str
    ) -> bool:
        """Mark a decision as superseded"""
        async with get_session() as session:
            await undo_stack.record(
                operation_type="db_update",
                table_name="decisions",
                description=f"Supersede decision {decision_id}"
            )
            
            result = await crud.update_decision(
                session, 
                decision_id, 
                superseded_by=new_decision_id
            )
            
            if result:
                await session.commit()
                return True
                
            return False
            
    async def get_active_decisions(self, project_id: str) -> List[Dict]:
        """Get non-superseded decisions"""
        async with get_session() as session:
            decisions = await crud.get_decisions(session, project_id)
            
            active = [d for d in decisions if not d.superseded_by]
            
            return [
                {
                    "id": d.id,
                    "title": d.title,
                    "rationale": d.rationale,
                    "context": d.context,
                    "alternatives_considered": json.loads(d.alternatives_considered) if d.alternatives_considered else [],
                    "created_at": d.created_at.isoformat() if d.created_at else None
                }
                for d in active
            ]
            
    async def search(self, project_id: str, query: str) -> List[Dict]:
        """Search decisions by title/rationale"""
        async with get_session() as session:
            decisions = await crud.search_decisions(session, project_id, query)
            
            return [
                {
                    "id": d.id,
                    "title": d.title,
                    "rationale": d.rationale,
                    "created_at": d.created_at.isoformat() if d.created_at else None,
                    "superseded_by": d.superseded_by
                }
                for d in decisions
            ]
            
    async def get_decision_history(self, decision_id: str) -> Dict:
        """Get decision and all decisions that superseded it"""
        async with get_session() as session:
            decision = await crud.get_decision(session, decision_id)
            
            if not decision:
                return {"error": "Decision not found"}
                
            # Build chain of decisions
            chain = [{
                "id": decision.id,
                "title": decision.title,
                "rationale": decision.rationale,
                "created_at": decision.created_at.isoformat() if decision.created_at else None,
                "superseded_by": decision.superseded_by
            }]
            
            # Follow the chain
            current = decision
            while current.superseded_by:
                next_decision = await crud.get_decision(session, current.superseded_by)
                if not next_decision:
                    break
                    
                chain.append({
                    "id": next_decision.id,
                    "title": next_decision.title,
                    "rationale": next_decision.rationale,
                    "created_at": next_decision.created_at.isoformat() if next_decision.created_at else None,
                    "superseded_by": next_decision.superseded_by
                })
                
                current = next_decision
                
            return {
                "chain": chain,
                "current_decision": chain[-1] if chain else None,
                "total_iterations": len(chain)
            }
            
    async def get_recent_decisions(
        self, 
        project_id: Optional[str] = None, 
        limit: int = 10
    ) -> List[Dict]:
        """Get most recent decisions (optionally filtered by project)"""
        async with get_session() as session:
            if project_id:
                decisions = await crud.get_decisions(session, project_id)
            else:
                decisions = await crud.get_all_decisions(session)
                
            # Sort by created_at
            decisions.sort(
                key=lambda d: d.created_at if d.created_at else datetime.min,
                reverse=True
            )
            
            return [
                {
                    "id": d.id,
                    "project_id": d.project_id,
                    "title": d.title,
                    "rationale": d.rationale[:200] + "..." if d.rationale and len(d.rationale) > 200 else d.rationale,
                    "created_at": d.created_at.isoformat() if d.created_at else None,
                    "is_active": not bool(d.superseded_by)
                }
                for d in decisions[:limit]
            ]


# Global singleton
decision_log = DecisionLog()
