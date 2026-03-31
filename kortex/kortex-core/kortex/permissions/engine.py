"""
KORTEX Permission Engine - Core permission checking and enforcement.

The engine orchestrates permission checks across all three tiers:
- TIER 1 (SAFE): Auto-approve
- TIER 2 (PROJECT): Check session cache, prompt if needed
- TIER 3 (SYSTEM): Always prompt for confirmation
"""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Optional, List, Awaitable
import asyncio
import logging

from .tiers import PermissionTier, get_tier, get_tier_name
from .session_cache import SessionCache
from .validators import validate_command, validate_path, sanitize_params


logger = logging.getLogger(__name__)


@dataclass
class PermissionResult:
    """Result of a permission check."""
    approved: bool
    reason: str
    tier: PermissionTier = PermissionTier.SAFE
    needs_approval: bool = False
    always_confirm: bool = False
    tool_id: str = ""
    params: Dict[str, Any] = field(default_factory=dict)
    validation_errors: List[str] = field(default_factory=list)
    
    def __bool__(self) -> bool:
        """Allow using result directly in conditionals."""
        return self.approved


class PermissionRequired(Exception):
    """
    Raised when a tool requires permission that hasn't been granted.
    
    This exception is caught by the CLI/UI layer to prompt the user.
    """
    
    def __init__(self, result: PermissionResult):
        self.result = result
        tier_name = get_tier_name(result.tier)
        super().__init__(
            f"Permission required for '{result.tool_id}': {tier_name}"
        )


class PermissionDenied(Exception):
    """Raised when permission is explicitly denied."""
    
    def __init__(self, tool_id: str, reason: str):
        self.tool_id = tool_id
        self.reason = reason
        super().__init__(f"Permission denied for '{tool_id}': {reason}")


class PermissionEngine:
    """
    Central permission engine for KORTEX tool execution.
    
    Manages the 3-tier permission system:
    - Tier 1 (SAFE): Auto-execute without prompts
    - Tier 2 (PROJECT): Session-cached approvals
    - Tier 3 (SYSTEM): Always requires explicit confirmation
    """
    
    def __init__(
        self,
        session_cache: Optional[SessionCache] = None,
        project_root: Optional[str] = None,
        enable_validation: bool = True,
    ):
        """
        Initialize the permission engine.
        
        Args:
            session_cache: Optional pre-configured session cache
            project_root: Project root path for path validation
            enable_validation: Whether to enable input validation
        """
        self.session_cache = session_cache or SessionCache()
        self.project_root = project_root
        self.enable_validation = enable_validation
        
        # Callbacks for UI integration
        self._approval_callback: Optional[Callable] = None
        self._denial_callback: Optional[Callable] = None
        
        # Audit log
        self._audit_log: List[Dict[str, Any]] = []
        self._max_audit_entries = 1000
    
    async def check(
        self,
        tool_id: str,
        params: Dict[str, Any],
        project_id: Optional[str] = None,
    ) -> PermissionResult:
        """
        Check if a tool invocation is permitted.
        
        Args:
            tool_id: The tool identifier
            params: Tool invocation parameters
            project_id: Optional project context
            
        Returns:
            PermissionResult indicating approval status
        """
        project = project_id or self.project_root
        
        # Validate inputs first
        validation_errors = []
        if self.enable_validation:
            validation_errors = self._validate_params(tool_id, params, project)
            if validation_errors:
                return PermissionResult(
                    approved=False,
                    reason="Validation failed",
                    tool_id=tool_id,
                    params=params,
                    validation_errors=validation_errors,
                )
        
        # Determine tier
        tier = get_tier(tool_id, params, project)
        
        # Tier 1: Auto-approve
        if tier == PermissionTier.SAFE:
            self._log_decision(tool_id, params, tier, "auto-approved")
            return PermissionResult(
                approved=True,
                reason="Tier 1 auto-approved",
                tier=tier,
                tool_id=tool_id,
                params=params,
            )
        
        # Tier 2: Check session cache
        if tier == PermissionTier.PROJECT:
            if self.session_cache.is_approved(tool_id, params):
                self._log_decision(tool_id, params, tier, "session-cached")
                return PermissionResult(
                    approved=True,
                    reason="Session cached approval",
                    tier=tier,
                    tool_id=tool_id,
                    params=params,
                )
            
            self._log_decision(tool_id, params, tier, "needs-approval")
            return PermissionResult(
                approved=False,
                needs_approval=True,
                reason="Requires session approval",
                tier=tier,
                tool_id=tool_id,
                params=params,
            )
        
        # Tier 3: Always requires confirmation
        if tier == PermissionTier.SYSTEM:
            self._log_decision(tool_id, params, tier, "requires-confirmation")
            return PermissionResult(
                approved=False,
                needs_approval=True,
                always_confirm=True,
                reason="Requires explicit confirmation",
                tier=tier,
                tool_id=tool_id,
                params=params,
            )
        
        # Unknown tier - deny by default
        return PermissionResult(
            approved=False,
            reason=f"Unknown permission tier: {tier}",
            tier=tier,
            tool_id=tool_id,
            params=params,
        )
    
    async def approve(
        self,
        tool_id: str,
        params: Dict[str, Any],
        cache_for_session: bool = True,
    ) -> bool:
        """
        Approve a tool invocation (called after user confirms).
        
        Args:
            tool_id: The tool identifier
            params: Tool invocation parameters
            cache_for_session: Whether to cache for Tier 2 (ignored for Tier 3)
            
        Returns:
            True if approval was recorded
        """
        tier = get_tier(tool_id, params, self.project_root)
        
        # Tier 3 approvals are never cached
        if tier == PermissionTier.SYSTEM:
            cache_for_session = False
        
        if cache_for_session:
            self.session_cache.add(tool_id, params)
            self._log_decision(tool_id, params, tier, "user-approved-cached")
        else:
            self._log_decision(tool_id, params, tier, "user-approved-once")
        
        if self._approval_callback:
            await self._maybe_await(self._approval_callback(tool_id, params))
        
        return True
    
    async def deny(self, tool_id: str, params: Dict[str, Any], reason: str = "") -> None:
        """
        Record a denial (called when user declines).
        
        Args:
            tool_id: The tool identifier
            params: Tool invocation parameters
            reason: Optional reason for denial
        """
        tier = get_tier(tool_id, params, self.project_root)
        self._log_decision(tool_id, params, tier, f"user-denied: {reason}")
        
        if self._denial_callback:
            await self._maybe_await(self._denial_callback(tool_id, params, reason))
    
    async def execute_with_permission(
        self,
        tool_id: str,
        params: Dict[str, Any],
        executor_fn: Callable[[Dict[str, Any]], Awaitable[Any]],
        project_id: Optional[str] = None,
    ) -> Any:
        """
        Execute a tool with permission checking.
        
        Args:
            tool_id: The tool identifier
            params: Tool invocation parameters
            executor_fn: Async function to execute the tool
            project_id: Optional project context
            
        Returns:
            Result of executor_fn
            
        Raises:
            PermissionRequired: If approval is needed
            PermissionDenied: If validation fails
        """
        # Sanitize params
        if self.enable_validation:
            params = sanitize_params(params)
        
        # Check permission
        result = await self.check(tool_id, params, project_id)
        
        # Handle validation errors
        if result.validation_errors:
            raise PermissionDenied(
                tool_id,
                f"Validation failed: {', '.join(result.validation_errors)}"
            )
        
        # Handle needs_approval
        if not result.approved and result.needs_approval:
            raise PermissionRequired(result)
        
        # Handle other denials
        if not result.approved:
            raise PermissionDenied(tool_id, result.reason)
        
        # Execute
        self._log_decision(tool_id, params, result.tier, "executing")
        return await executor_fn(params)
    
    def _validate_params(
        self,
        tool_id: str,
        params: Dict[str, Any],
        project_root: Optional[str],
    ) -> List[str]:
        """Validate parameters and return list of errors."""
        errors = []
        
        # Validate command-like parameters
        cmd_params = ["command", "cmd", "script", "shell"]
        for param in cmd_params:
            if param in params:
                try:
                    validate_command(params[param])
                except Exception as e:
                    errors.append(f"Command validation: {e}")
        
        # Validate path parameters
        path_params = ["path", "file_path", "target", "destination", "source"]
        for param in path_params:
            if param in params:
                try:
                    validate_path(
                        params[param],
                        project_root=project_root,
                        allow_outside_project=(
                            get_tier(tool_id, params, project_root) != PermissionTier.SAFE
                        ),
                    )
                except Exception as e:
                    errors.append(f"Path validation: {e}")
        
        return errors
    
    def _log_decision(
        self,
        tool_id: str,
        params: Dict[str, Any],
        tier: PermissionTier,
        decision: str,
    ) -> None:
        """Log a permission decision for audit."""
        import time
        
        entry = {
            "timestamp": time.time(),
            "tool_id": tool_id,
            "tier": tier.name,
            "decision": decision,
            "params_keys": list(params.keys()),
        }
        
        self._audit_log.append(entry)
        
        # Trim old entries
        if len(self._audit_log) > self._max_audit_entries:
            self._audit_log = self._audit_log[-self._max_audit_entries:]
        
        logger.debug(f"Permission: {tool_id} ({tier.name}) -> {decision}")
    
    async def _maybe_await(self, result: Any) -> Any:
        """Await if result is a coroutine."""
        if asyncio.iscoroutine(result):
            return await result
        return result
    
    def set_approval_callback(self, callback: Callable) -> None:
        """Set callback for approval events."""
        self._approval_callback = callback
    
    def set_denial_callback(self, callback: Callable) -> None:
        """Set callback for denial events."""
        self._denial_callback = callback
    
    def get_audit_log(
        self,
        limit: int = 100,
        tool_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Get recent audit log entries.
        
        Args:
            limit: Maximum entries to return
            tool_id: Optional filter by tool
            
        Returns:
            List of audit log entries
        """
        entries = self._audit_log
        
        if tool_id:
            entries = [e for e in entries if e["tool_id"] == tool_id]
        
        return entries[-limit:]
    
    def clear_session(self) -> Dict[str, int]:
        """
        Clear all session state (cache and audit log).
        
        Returns:
            Summary of cleared items
        """
        cache_cleared = self.session_cache.clear()
        audit_cleared = len(self._audit_log)
        self._audit_log.clear()
        
        return {
            "cache_entries_cleared": cache_cleared,
            "audit_entries_cleared": audit_cleared,
        }
    
    def get_stats(self) -> Dict[str, Any]:
        """Get engine statistics."""
        return {
            "cache": self.session_cache.get_stats(),
            "audit_log_size": len(self._audit_log),
            "project_root": self.project_root,
            "validation_enabled": self.enable_validation,
        }


# Convenience function for simple permission checks
async def check_permission(
    tool_id: str,
    params: Dict[str, Any],
    project_root: Optional[str] = None,
) -> PermissionResult:
    """
    Simple permission check without engine instantiation.
    
    For quick checks in scripts or tests.
    """
    engine = PermissionEngine(project_root=project_root)
    return await engine.check(tool_id, params)
