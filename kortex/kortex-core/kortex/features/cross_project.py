"""
Cross-Project Intelligence for KORTEX.
Phase 4 Intelligence: p4-cross-project
"""

from typing import List, Dict, Optional
from datetime import datetime, timedelta
from ..storage.database import get_session
from ..storage import crud


class CrossProjectIntelligence:
    """Cross-project queries and insights"""
    
    async def find_similar_errors(
        self, 
        error_text: str, 
        limit: int = 5,
        exclude_project_id: Optional[str] = None
    ) -> List[Dict]:
        """Find similar errors across all projects"""
        async with get_session() as session:
            problems = await crud.search_problems_global(
                session, 
                error_text, 
                limit,
                exclude_project_id
            )
            return [
                {
                    "project_id": p.project_id,
                    "title": p.title,
                    "description": p.description,
                    "status": p.status,
                    "created_at": p.created_at.isoformat() if p.created_at else None,
                    "resolved_at": p.resolved_at.isoformat() if p.resolved_at else None
                }
                for p in problems
            ]
            
    async def get_stack_usage(self) -> Dict[str, int]:
        """Get technology stack usage across projects"""
        async with get_session() as session:
            projects = await crud.get_all_projects(session)
            stacks = {}
            
            for p in projects:
                stack_items = (p.stack or "").split(",")
                for tech in stack_items:
                    tech = tech.strip()
                    if tech:
                        stacks[tech] = stacks.get(tech, 0) + 1
                        
            return stacks
            
    async def get_deadlines(self, days: int = 7) -> List[Dict]:
        """Get upcoming deadlines across all projects"""
        async with get_session() as session:
            cutoff_date = datetime.now().date() + timedelta(days=days)
            projects = await crud.get_projects_with_deadlines(session, cutoff_date)
            
            return [
                {
                    "project_id": p.id,
                    "name": p.name,
                    "deadline": p.deadline.isoformat() if p.deadline else None,
                    "days_remaining": (p.deadline - datetime.now().date()).days if p.deadline else None
                }
                for p in projects
                if p.deadline
            ]
            
    async def get_inactive_projects(self, days: int = 30) -> List[Dict]:
        """Find projects not touched in N days"""
        async with get_session() as session:
            cutoff = datetime.now() - timedelta(days=days)
            projects = await crud.get_inactive_projects(session, cutoff)
            
            return [
                {
                    "project_id": p.id,
                    "name": p.name,
                    "last_activity": p.updated_at.isoformat() if p.updated_at else None,
                    "days_inactive": (datetime.now() - p.updated_at).days if p.updated_at else None
                }
                for p in projects
            ]
            
    async def get_common_problems(self, min_occurrences: int = 3) -> List[Dict]:
        """Find recurring problems across projects"""
        async with get_session() as session:
            # Get all problems grouped by similarity
            problems = await crud.get_all_problems(session)
            
            # Simple keyword-based grouping (can be enhanced with embeddings)
            problem_groups = {}
            
            for p in problems:
                # Extract key terms from title
                key_terms = set(p.title.lower().split())
                
                # Find existing group or create new one
                matched_group = None
                for group_key in problem_groups:
                    group_terms = set(group_key.lower().split())
                    # If 50%+ overlap, consider it the same issue
                    overlap = len(key_terms & group_terms)
                    if overlap >= len(key_terms) * 0.5:
                        matched_group = group_key
                        break
                        
                if matched_group:
                    problem_groups[matched_group].append(p)
                else:
                    problem_groups[p.title] = [p]
                    
            # Filter to groups with min_occurrences
            common = []
            for title, instances in problem_groups.items():
                if len(instances) >= min_occurrences:
                    common.append({
                        "title": title,
                        "occurrences": len(instances),
                        "projects": list(set(i.project_id for i in instances)),
                        "latest": max(
                            (i.created_at for i in instances if i.created_at),
                            default=None
                        )
                    })
                    
            return sorted(common, key=lambda x: x["occurrences"], reverse=True)
            
    async def get_project_health_summary(self) -> Dict:
        """Get overall health summary across all projects"""
        async with get_session() as session:
            projects = await crud.get_all_projects(session)
            
            total_projects = len(projects)
            active_projects = sum(1 for p in projects if p.status == "active")
            blocked_projects = 0
            
            total_problems = 0
            blocking_problems = 0
            
            for p in projects:
                problems = await crud.get_problems_by_project(session, p.id)
                total_problems += len(problems)
                
                blocking = await crud.get_blocking_problems(session, p.id)
                blocking_problems += len(blocking)
                
                if len(blocking) > 0:
                    blocked_projects += 1
                    
            return {
                "total_projects": total_projects,
                "active_projects": active_projects,
                "blocked_projects": blocked_projects,
                "total_problems": total_problems,
                "blocking_problems": blocking_problems,
                "health_score": (
                    (active_projects / total_projects * 50) +
                    ((total_projects - blocked_projects) / total_projects * 50)
                    if total_projects > 0 else 0
                )
            }


# Global singleton
cross_project = CrossProjectIntelligence()
