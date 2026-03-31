"""
KORTEX Problem Tracker

Problem tracking and management with features:
- Create problems manually or auto-capture from stack traces
- Priority levels (P1/P2/P3)
- Blocking relationships
- Cross-project search
- Resolution tracking with notes
- Attempt history
"""

from typing import List, Optional
from datetime import datetime
import re
import json
import logging

from ..storage.database import get_session
from ..storage.crud import ProblemCRUD
from ..storage.models import Problem
from ..undo.models import OperationType

logger = logging.getLogger(__name__)

# Stack trace patterns for different languages/runtimes
STACK_TRACE_PATTERNS = [
    r'Traceback \(most recent call last\):',  # Python
    r'at .+\(.+:\d+:\d+\)',  # JavaScript/Node
    r'Exception in thread',  # Java
    r'panic:',  # Go
    r'error\[E\d+\]:',  # Rust
    r'Caused by:',  # Java chained
    r'at .+\.java:\d+',  # Java file reference
    r'File ".+", line \d+',  # Python file reference
    r'FATAL ERROR:',  # Node.js fatal
    r'Unhandled promise rejection',  # Node.js async
]


class ProblemTracker:
    """
    Problem tracking and management.
    
    Provides high-level operations for problem lifecycle management
    including creation, resolution, attempt tracking, and search.
    """
    
    async def create(
        self,
        project_id: str,
        title: str,
        priority: str = "P2",
        description: Optional[str] = None,
        stack_trace: Optional[str] = None,
        linked_files: Optional[List[str]] = None,
        blocking_id: Optional[str] = None
    ) -> Problem:
        """
        Create a new problem.
        
        Args:
            project_id: ID of the project this problem belongs to
            title: Problem title (max 255 chars)
            priority: Priority level - P1 (critical), P2 (normal), P3 (low)
            description: Optional detailed description
            stack_trace: Optional stack trace text
            linked_files: Optional list of related file paths
            blocking_id: Optional ID of problem this blocks
            
        Returns:
            Created Problem instance
        """
        async with get_session() as session:
            # Record for undo
            from ..undo.stack import UndoStack
            from ..undo.snapshots import SnapshotManager
            
            # Create the problem
            problem = await ProblemCRUD.create(
                session,
                project_id=project_id,
                title=title[:255],  # Ensure max length
                priority=priority,
                description=description,
                stack_trace=stack_trace,
                linked_files=json.dumps(linked_files or []),
                attempt_history=json.dumps([]),
                blocking_id=blocking_id,
                status="open",
            )
            
            logger.info(f"Created problem {problem.id}: {title[:50]}")
            return problem
    
    async def resolve(
        self,
        problem_id: str,
        resolution: str
    ) -> Problem:
        """
        Resolve a problem with notes.
        
        Args:
            problem_id: ID of the problem to resolve
            resolution: Resolution notes describing the fix
            
        Returns:
            Updated Problem instance
            
        Raises:
            ValueError: If problem not found
        """
        async with get_session() as session:
            # Get current state
            problem = await ProblemCRUD.get(session, problem_id)
            if not problem:
                raise ValueError(f"Problem not found: {problem_id}")
            
            if problem.status == "resolved":
                logger.warning(f"Problem {problem_id} already resolved")
                return problem
            
            # Add resolution to attempt history as final successful attempt
            history = json.loads(problem.attempt_history or "[]")
            history.append({
                "timestamp": datetime.now().isoformat(),
                "description": resolution,
                "successful": True,
                "is_resolution": True,
            })
            
            # Update problem
            problem = await ProblemCRUD.update(
                session,
                problem_id,
                status="resolved",
                resolved_at=datetime.now(),
                attempt_history=json.dumps(history),
            )
            
            logger.info(f"Resolved problem {problem_id}")
            return problem
    
    async def reopen(
        self,
        problem_id: str,
        reason: Optional[str] = None
    ) -> Problem:
        """
        Reopen a resolved problem.
        
        Args:
            problem_id: ID of the problem to reopen
            reason: Optional reason for reopening
            
        Returns:
            Updated Problem instance
        """
        async with get_session() as session:
            problem = await ProblemCRUD.get(session, problem_id)
            if not problem:
                raise ValueError(f"Problem not found: {problem_id}")
            
            # Add reopen to history
            history = json.loads(problem.attempt_history or "[]")
            history.append({
                "timestamp": datetime.now().isoformat(),
                "description": f"Reopened: {reason}" if reason else "Reopened",
                "successful": False,
                "is_reopen": True,
            })
            
            problem = await ProblemCRUD.update(
                session,
                problem_id,
                status="open",
                resolved_at=None,
                attempt_history=json.dumps(history),
            )
            
            logger.info(f"Reopened problem {problem_id}")
            return problem
    
    async def add_attempt(
        self,
        problem_id: str,
        attempt_description: str,
        successful: bool = False
    ) -> Problem:
        """
        Add an attempt to problem's history.
        
        Tracks debugging attempts, experiments, and partial fixes.
        If successful=True, also resolves the problem.
        
        Args:
            problem_id: ID of the problem
            attempt_description: Description of what was tried
            successful: Whether this attempt fixed the problem
            
        Returns:
            Updated Problem instance
        """
        async with get_session() as session:
            problem = await ProblemCRUD.get(session, problem_id)
            if not problem:
                raise ValueError(f"Problem not found: {problem_id}")
            
            attempt = {
                "timestamp": datetime.now().isoformat(),
                "description": attempt_description,
                "successful": successful,
            }
            
            history = json.loads(problem.attempt_history or "[]")
            history.append(attempt)
            
            await ProblemCRUD.update(
                session,
                problem_id,
                attempt_history=json.dumps(history)
            )
            
            logger.info(f"Added attempt to problem {problem_id}: {attempt_description[:50]}")
        
        # If successful, resolve the problem
        if successful:
            return await self.resolve(problem_id, attempt_description)
        
        # Return updated problem
        async with get_session() as session:
            return await ProblemCRUD.get(session, problem_id)
    
    async def get(self, problem_id: str) -> Optional[Problem]:
        """
        Get a problem by ID.
        
        Args:
            problem_id: ID of the problem
            
        Returns:
            Problem instance or None if not found
        """
        async with get_session() as session:
            return await ProblemCRUD.get(session, problem_id)
    
    async def list_problems(
        self,
        project_id: Optional[str] = None,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 50
    ) -> List[Problem]:
        """
        List problems with filters.
        
        Args:
            project_id: Filter by project (None for all projects)
            status: Filter by status (open, resolved)
            priority: Filter by priority (P1, P2, P3)
            search: Search in title and description
            limit: Maximum results to return
            
        Returns:
            List of Problem instances
        """
        async with get_session() as session:
            from sqlalchemy import select, or_
            
            query = select(Problem)
            
            if project_id:
                query = query.where(Problem.project_id == project_id)
            if status:
                query = query.where(Problem.status == status)
            if priority:
                query = query.where(Problem.priority == priority)
            if search:
                search_pattern = f"%{search}%"
                query = query.where(
                    or_(
                        Problem.title.ilike(search_pattern),
                        Problem.description.ilike(search_pattern),
                    )
                )
            
            # Order by priority (P1 first), then by creation date
            query = query.order_by(Problem.priority, Problem.created_at.desc())
            query = query.limit(limit)
            
            result = await session.execute(query)
            return list(result.scalars().all())
    
    async def search_cross_project(
        self,
        query: str,
        limit: int = 20
    ) -> List[Problem]:
        """
        Search problems across all projects.
        
        Useful for finding similar problems that may have been solved elsewhere.
        
        Args:
            query: Search query (searches title, description, stack_trace)
            limit: Maximum results to return
            
        Returns:
            List of Problem instances from any project
        """
        async with get_session() as session:
            from sqlalchemy import select, or_
            
            search_pattern = f"%{query}%"
            stmt = (
                select(Problem)
                .where(
                    or_(
                        Problem.title.ilike(search_pattern),
                        Problem.description.ilike(search_pattern),
                        Problem.stack_trace.ilike(search_pattern),
                    )
                )
                .order_by(Problem.created_at.desc())
                .limit(limit)
            )
            
            result = await session.execute(stmt)
            return list(result.scalars().all())
    
    async def detect_stack_trace(self, text: str) -> Optional[dict]:
        """
        Detect stack trace in terminal output.
        
        Analyzes text for common stack trace patterns from various
        languages (Python, JavaScript, Java, Go, Rust).
        
        Args:
            text: Terminal output text to analyze
            
        Returns:
            Dict with parsed info if stack trace found, None otherwise
        """
        for pattern in STACK_TRACE_PATTERNS:
            if re.search(pattern, text, re.MULTILINE):
                return self._parse_stack_trace(text)
        return None
    
    def _parse_stack_trace(self, text: str) -> dict:
        """
        Parse stack trace to extract useful info.
        
        Args:
            text: Raw stack trace text
            
        Returns:
            Dict with error_message, full_trace, file_references, suggested_title
        """
        lines = text.strip().split('\n')
        
        # Try to extract error message
        error_line = None
        for line in lines:
            # Common error patterns
            if any(marker in line for marker in [
                'Error:', 'Exception:', 'error:', 'panic:',
                'FATAL', 'failed:', 'TypeError:', 'ValueError:',
                'RuntimeError:', 'KeyError:', 'AttributeError:',
            ]):
                error_line = line.strip()
                break
        
        # Try to extract file references
        file_refs = []
        file_patterns = [
            r'File ["\']([^"\']+)["\'], line (\d+)',  # Python
            r'at .+\(([^:]+):(\d+):\d+\)',  # JavaScript
            r'at (.+\.java):(\d+)',  # Java
            r'([^\s]+\.(?:py|js|ts|java|go|rs|cpp|c)):(\d+)',  # Generic
        ]
        
        for pattern in file_patterns:
            for match in re.finditer(pattern, text):
                file_refs.append({
                    "file": match.group(1),
                    "line": match.group(2) if len(match.groups()) > 1 else None
                })
        
        # Deduplicate file refs
        seen = set()
        unique_refs = []
        for ref in file_refs:
            key = f"{ref['file']}:{ref['line']}"
            if key not in seen:
                seen.add(key)
                unique_refs.append(ref)
        
        return {
            "error_message": error_line or (lines[0] if lines else "Unknown error"),
            "full_trace": text[:2000],  # Limit size
            "file_references": unique_refs[:5],  # Limit count
            "suggested_title": self._suggest_title(error_line, lines),
        }
    
    def _suggest_title(self, error_line: Optional[str], lines: List[str]) -> str:
        """
        Generate a suggested problem title from stack trace.
        
        Args:
            error_line: Extracted error line (may be None)
            lines: All lines from stack trace
            
        Returns:
            Suggested title string (max 100 chars)
        """
        if error_line:
            title = error_line
            # Remove common prefixes to clean up title
            for prefix in [
                'Error:', 'Exception:', 'error:', 'panic:',
                'Traceback', 'FATAL ERROR:', 'Unhandled',
            ]:
                if title.startswith(prefix):
                    title = title[len(prefix):].strip()
            return title[:100]
        
        # Fallback to first non-empty line
        for line in lines:
            if line.strip():
                return line.strip()[:100]
        
        return "Unknown error"
    
    async def auto_capture(
        self,
        project_id: str,
        terminal_output: str
    ) -> Optional[Problem]:
        """
        Auto-capture problem from terminal output if stack trace detected.
        
        Monitors terminal output for error patterns and automatically
        creates problems when stack traces are detected.
        
        Args:
            project_id: Project to associate the problem with
            terminal_output: Terminal output to analyze
            
        Returns:
            Created Problem or None if no stack trace detected
        """
        trace_info = await self.detect_stack_trace(terminal_output)
        if not trace_info:
            return None
        
        # Create problem with detected info
        problem = await self.create(
            project_id=project_id,
            title=trace_info["suggested_title"],
            priority="P2",  # Default to normal priority for auto-captured
            description="Auto-captured from terminal output",
            stack_trace=trace_info["full_trace"],
            linked_files=[f["file"] for f in trace_info["file_references"]]
        )
        
        logger.info(f"Auto-captured problem from terminal: {problem.id}")
        return problem
    
    async def get_blockers(self, problem_id: str) -> List[Problem]:
        """
        Get problems that this problem is blocked by.
        
        Args:
            problem_id: ID of the problem to check
            
        Returns:
            List of blocking Problem instances
        """
        async with get_session() as session:
            problem = await ProblemCRUD.get(session, problem_id)
            if not problem or not problem.blocking_id:
                return []
            
            # Get the blocking problem
            blocking = await ProblemCRUD.get(session, problem.blocking_id)
            if blocking:
                return [blocking]
            return []
    
    async def get_blocked_by(self, problem_id: str) -> List[Problem]:
        """
        Get problems that are blocked by this problem.
        
        Args:
            problem_id: ID of the problem
            
        Returns:
            List of Problem instances that are blocked by this one
        """
        async with get_session() as session:
            from sqlalchemy import select
            
            stmt = (
                select(Problem)
                .where(Problem.blocking_id == problem_id)
                .order_by(Problem.priority, Problem.created_at)
            )
            
            result = await session.execute(stmt)
            return list(result.scalars().all())
    
    async def set_blocking(
        self,
        problem_id: str,
        blocking_id: Optional[str]
    ) -> Problem:
        """
        Set a blocking relationship.
        
        Args:
            problem_id: ID of the problem to update
            blocking_id: ID of the problem that blocks this one (or None to clear)
            
        Returns:
            Updated Problem instance
        """
        async with get_session() as session:
            problem = await ProblemCRUD.get(session, problem_id)
            if not problem:
                raise ValueError(f"Problem not found: {problem_id}")
            
            # Validate blocking_id exists if provided
            if blocking_id:
                blocking = await ProblemCRUD.get(session, blocking_id)
                if not blocking:
                    raise ValueError(f"Blocking problem not found: {blocking_id}")
                
                # Prevent circular blocking
                if blocking.blocking_id == problem_id:
                    raise ValueError("Circular blocking relationship not allowed")
            
            problem = await ProblemCRUD.update(
                session,
                problem_id,
                blocking_id=blocking_id
            )
            
            logger.info(f"Set blocking relationship: {problem_id} blocked by {blocking_id}")
            return problem
    
    async def update_priority(
        self,
        problem_id: str,
        priority: str
    ) -> Problem:
        """
        Update problem priority.
        
        Args:
            problem_id: ID of the problem
            priority: New priority (P1, P2, or P3)
            
        Returns:
            Updated Problem instance
        """
        if priority not in ("P1", "P2", "P3"):
            raise ValueError(f"Invalid priority: {priority}. Must be P1, P2, or P3")
        
        async with get_session() as session:
            problem = await ProblemCRUD.update(session, problem_id, priority=priority)
            if not problem:
                raise ValueError(f"Problem not found: {problem_id}")
            
            logger.info(f"Updated problem {problem_id} priority to {priority}")
            return problem
    
    async def get_attempt_history(self, problem_id: str) -> List[dict]:
        """
        Get the attempt history for a problem.
        
        Args:
            problem_id: ID of the problem
            
        Returns:
            List of attempt dictionaries with timestamp, description, successful
        """
        async with get_session() as session:
            problem = await ProblemCRUD.get(session, problem_id)
            if not problem:
                raise ValueError(f"Problem not found: {problem_id}")
            
            return json.loads(problem.attempt_history or "[]")
    
    async def get_statistics(self, project_id: Optional[str] = None) -> dict:
        """
        Get problem statistics.
        
        Args:
            project_id: Optional project filter
            
        Returns:
            Dict with counts by status and priority
        """
        async with get_session() as session:
            from sqlalchemy import select, func
            
            query = select(
                Problem.status,
                Problem.priority,
                func.count(Problem.id).label("count")
            ).group_by(Problem.status, Problem.priority)
            
            if project_id:
                query = query.where(Problem.project_id == project_id)
            
            result = await session.execute(query)
            rows = result.all()
            
            stats = {
                "total": 0,
                "by_status": {"open": 0, "resolved": 0},
                "by_priority": {"P1": 0, "P2": 0, "P3": 0},
                "open_by_priority": {"P1": 0, "P2": 0, "P3": 0},
            }
            
            for status, priority, count in rows:
                stats["total"] += count
                stats["by_status"][status] = stats["by_status"].get(status, 0) + count
                stats["by_priority"][priority] = stats["by_priority"].get(priority, 0) + count
                if status == "open":
                    stats["open_by_priority"][priority] = count
            
            return stats


# Singleton instance for easy import
problem_tracker = ProblemTracker()
