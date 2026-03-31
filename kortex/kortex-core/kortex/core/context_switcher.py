"""
Context Switcher - Directory-based Project Context Management

Monitors cwd changes via terminal and automatically loads project context.
Designed for ~200ms total response time.

Features:
- Monitors cwd changes
- SQLite lookup for matching project by path
- Displays project card with status, problems, deadline
- Pre-loads project into state
- Personality-aware greetings
"""

from typing import Optional
from pathlib import Path
from datetime import datetime
import logging

from ..storage.database import get_session
from ..storage import crud
from ..storage.personalities import get_personality

logger = logging.getLogger(__name__)


class ContextSwitcher:
    """
    Handles project context switching on directory change.
    
    Automatically detects when the user changes directories and
    loads the appropriate project context if found in the database.
    
    Performance target: <200ms total time
    """
    
    def __init__(self):
        self._current_project_id: Optional[str] = None
        self._current_path: Optional[str] = None
        self._last_switch_time: Optional[datetime] = None
    
    async def on_directory_change(self, new_path: str) -> Optional[dict]:
        """
        Called when terminal cwd changes.
        
        Looks up the new path in the projects database and returns
        a project card if found. Updates project's last_active timestamp.
        
        Args:
            new_path: The new current working directory
            
        Returns:
            Project card dict if project found, None otherwise
            
        Target: <200ms total
        """
        # Skip if same path
        if new_path == self._current_path:
            return None
        
        self._current_path = new_path
        
        try:
            normalized_path = str(Path(new_path).resolve())
        except (OSError, ValueError) as e:
            logger.debug(f"Path normalization failed: {e}")
            normalized_path = new_path
        
        try:
            async with get_session() as session:
                # Find project matching this path (or any parent path)
                project = await self._find_project_by_path(session, normalized_path)
                
                if not project:
                    self._current_project_id = None
                    return None
                
                self._current_project_id = project.id
                self._last_switch_time = datetime.now()
                
                # Update last_active timestamp
                await crud.ProjectCRUD.update(session, project.id, last_active=datetime.now())
                
                # Get additional context (open problems)
                problems = await crud.ProblemCRUD.get_by_project(
                    session, project.id, status="open"
                )
                # Limit to top 5 by priority
                problems = sorted(problems, key=lambda p: p.priority)[:5]
                
                # Build project card
                personality = get_personality(project.personality_preset or 'jarvis')
                
                card = {
                    "project_id": project.id,
                    "name": project.name,
                    "status": project.status,
                    "stack": self._parse_stack(project.stack),
                    "root_path": project.root_path,
                    "last_active": self._format_last_active(project.last_active),
                    "deadline": project.deadline.isoformat() if project.deadline else None,
                    "deadline_days": self._days_until(project.deadline) if project.deadline else None,
                    "open_problems": len(problems),
                    "p1_problems": len([p for p in problems if p.priority == "P1"]),
                    "problems_preview": [
                        {"title": p.title, "priority": p.priority}
                        for p in problems[:3]
                    ],
                    "last_session_note": project.last_session_note,
                    "suggested_next": self._suggest_next(project, problems),
                    "personality": personality.name,
                    "greeting": self._generate_greeting(personality, project)
                }
                
                # Log context switch to audit
                await crud.AuditLogCRUD.create(
                    session,
                    project_id=project.id,
                    node="context_switcher",
                    action_type="context_switch",
                    action_detail=f"Switched to {project.name} at {normalized_path}"
                )
                
                return card
                
        except Exception as e:
            logger.warning(f"Context switch error: {e}")
            return None
    
    async def _find_project_by_path(self, session, path: str):
        """
        Find project by exact path or parent path match.
        Checks both exact match and walks up the directory tree.
        """
        # Try exact match first
        project = await crud.ProjectCRUD.get_by_path(session, path)
        if project:
            return project
        
        # Walk up directory tree looking for project root
        current = Path(path)
        for _ in range(10):  # Max 10 levels up
            parent = current.parent
            if parent == current:  # Reached root
                break
            
            project = await crud.ProjectCRUD.get_by_path(session, str(parent))
            if project:
                return project
            
            current = parent
        
        return None
    
    def _parse_stack(self, stack_json: str) -> list:
        """Parse stack JSON to list."""
        import json
        try:
            return json.loads(stack_json) if stack_json else []
        except (json.JSONDecodeError, TypeError):
            return []
    
    def _format_last_active(self, dt: Optional[datetime]) -> str:
        """Format last active time as human-readable string."""
        if not dt:
            return "Never"
        
        try:
            diff = datetime.now() - dt
            
            if diff.days > 30:
                return f"{diff.days // 30} months ago"
            elif diff.days > 0:
                return f"{diff.days} day{'s' if diff.days != 1 else ''} ago"
            elif diff.seconds > 3600:
                hours = diff.seconds // 3600
                return f"{hours} hour{'s' if hours != 1 else ''} ago"
            elif diff.seconds > 60:
                minutes = diff.seconds // 60
                return f"{minutes} minute{'s' if minutes != 1 else ''} ago"
            else:
                return "Just now"
        except (TypeError, AttributeError):
            return "Unknown"
    
    def _days_until(self, deadline) -> Optional[int]:
        """Calculate days until deadline."""
        if not deadline:
            return None
        
        try:
            if hasattr(deadline, 'date'):
                deadline_date = deadline.date()
            else:
                deadline_date = deadline
            
            today = datetime.now().date()
            return (deadline_date - today).days
        except (TypeError, AttributeError):
            return None
    
    def _suggest_next(self, project, problems: list) -> str:
        """
        Suggest next action based on context.
        Priority: P1 problems > session note > default
        """
        # P1 problems take priority
        p1 = [p for p in problems if p.priority == "P1"]
        if p1:
            return f"🔴 Resume: {p1[0].title}"
        
        # Check deadline urgency
        days = self._days_until(project.deadline)
        if days is not None and days <= 3:
            return f"⚠️ Deadline in {days} day{'s' if days != 1 else ''}!"
        
        # Session note
        if project.last_session_note:
            note = project.last_session_note[:50]
            return f"📝 Continue: {note}{'...' if len(project.last_session_note) > 50 else ''}"
        
        # P2 problems
        p2 = [p for p in problems if p.priority == "P2"]
        if p2:
            return f"📋 Work on: {p2[0].title}"
        
        return "✓ Ready to work"
    
    def _generate_greeting(self, personality, project) -> str:
        """Generate a personality-appropriate greeting."""
        try:
            project_status = f"Project {project.name} loaded."
            
            # Add deadline warning if close
            days = self._days_until(project.deadline)
            if days is not None:
                if days < 0:
                    project_status += f" Deadline was {abs(days)} days ago."
                elif days == 0:
                    project_status += " Deadline is today."
                elif days <= 3:
                    project_status += f" Deadline in {days} days."
            
            return personality.greeting_template.format(
                time_of_day=self._get_time_of_day(),
                honorific=personality.honorific or "",
                project_status=project_status
            )
        except (KeyError, AttributeError) as e:
            logger.debug(f"Greeting format error: {e}")
            return f"Project {project.name} loaded."
    
    def _get_time_of_day(self) -> str:
        """Get time-appropriate greeting period."""
        hour = datetime.now().hour
        if hour < 12:
            return "morning"
        elif hour < 17:
            return "afternoon"
        else:
            return "evening"
    
    @property
    def current_project_id(self) -> Optional[str]:
        """Get the currently loaded project ID."""
        return self._current_project_id
    
    @property
    def current_path(self) -> Optional[str]:
        """Get the current working directory path."""
        return self._current_path
    
    def clear(self):
        """Clear current context (e.g., when leaving a project)."""
        self._current_project_id = None
        self._current_path = None


# ============= GLOBAL SINGLETON =============

_context_switcher: Optional[ContextSwitcher] = None


def get_context_switcher() -> ContextSwitcher:
    """Get or create the global context switcher instance."""
    global _context_switcher
    if _context_switcher is None:
        _context_switcher = ContextSwitcher()
    return _context_switcher


# Convenience alias for backwards compatibility
context_switcher = property(lambda self: get_context_switcher())


# ============= HELPER FUNCTIONS =============

async def switch_context(path: str) -> Optional[dict]:
    """
    Convenience function to switch context.
    
    Args:
        path: New working directory path
        
    Returns:
        Project card if found, None otherwise
    """
    switcher = get_context_switcher()
    return await switcher.on_directory_change(path)


async def get_current_project_id() -> Optional[str]:
    """Get the currently active project ID."""
    return get_context_switcher().current_project_id
