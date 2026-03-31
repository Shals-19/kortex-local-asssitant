"""
Git MCP Integration - Version control operations

Provides Git operations through MCP protocol.
Reference: https://github.com/modelcontextprotocol/servers/tree/main/src/git

Security:
- All operations routed through Permission Engine
- Read operations: Tier 1 (status, log, diff, etc.)
- Write operations: Tier 2 (commit, push, checkout, etc.)
- Destructive operations: Tier 3 (force push, reset --hard)
"""

from typing import Dict, List, Any, Optional
from .gateway import MCPServer, gateway

# Git MCP server configuration
# Uses the official ModelContextProtocol git server
git_mcp = MCPServer(
    name="git",
    command=["npx", "-y", "@modelcontextprotocol/server-git"],
    default_tier=1,  # Read operations are Tier 1
    allowed_scopes=["project"]  # Git MCP is project-scoped
)

# Register with gateway
gateway.register(git_mcp)


# =============================================================================
# Read Operations (Tier 1)
# =============================================================================

async def git_status(repo_path: str = ".") -> Dict[str, Any]:
    """
    Get repository status.
    
    Args:
        repo_path: Path to git repository
        
    Returns:
        Dict containing:
        - branch: Current branch name
        - clean: Whether working tree is clean
        - staged: List of staged files
        - unstaged: List of modified but unstaged files
        - untracked: List of untracked files
    """
    return await gateway.call("git", "status", {"path": repo_path})


async def git_log(
    repo_path: str = ".",
    limit: int = 10,
    branch: str = None,
    author: str = None,
    since: str = None,
    until: str = None
) -> List[Dict[str, Any]]:
    """
    Get commit history.
    
    Args:
        repo_path: Path to repository
        limit: Maximum number of commits
        branch: Branch to get history from
        author: Filter by author
        since: Start date (ISO format)
        until: End date (ISO format)
        
    Returns:
        List of commit dicts with:
        - sha: Commit SHA
        - message: Commit message
        - author: Author name and email
        - date: Commit date
        - parents: Parent commit SHAs
    """
    params = {"path": repo_path, "limit": limit}
    if branch:
        params["branch"] = branch
    if author:
        params["author"] = author
    if since:
        params["since"] = since
    if until:
        params["until"] = until
    return await gateway.call("git", "log", params)


async def git_diff(
    repo_path: str = ".",
    cached: bool = False,
    ref1: str = None,
    ref2: str = None,
    file_path: str = None
) -> str:
    """
    Get diff output.
    
    Args:
        repo_path: Path to repository
        cached: Show staged changes
        ref1: First reference (commit, branch, etc.)
        ref2: Second reference
        file_path: Limit diff to specific file
        
    Returns:
        Diff output as string
    """
    params = {"path": repo_path, "cached": cached}
    if ref1:
        params["ref1"] = ref1
    if ref2:
        params["ref2"] = ref2
    if file_path:
        params["file"] = file_path
    result = await gateway.call("git", "diff", params)
    return result.get("diff", "")


async def git_branches(
    repo_path: str = ".",
    include_remote: bool = False
) -> List[Dict[str, Any]]:
    """
    List branches.
    
    Args:
        repo_path: Path to repository
        include_remote: Include remote tracking branches
        
    Returns:
        List of branch info dicts with:
        - name: Branch name
        - current: Whether this is the current branch
        - remote: Remote tracking branch (if any)
        - sha: Latest commit SHA
    """
    return await gateway.call("git", "branches", {
        "path": repo_path,
        "include_remote": include_remote
    })


async def git_show(
    repo_path: str,
    ref: str,
    file_path: str = None
) -> Dict[str, Any]:
    """
    Show commit details.
    
    Args:
        repo_path: Path to repository
        ref: Commit SHA, branch name, or tag
        file_path: Optionally show specific file at ref
        
    Returns:
        Commit details including message, diff, etc.
    """
    params = {"path": repo_path, "ref": ref}
    if file_path:
        params["file"] = file_path
    return await gateway.call("git", "show", params)


async def git_blame(
    repo_path: str,
    file_path: str,
    start_line: int = None,
    end_line: int = None
) -> List[Dict[str, Any]]:
    """
    Get blame information for a file.
    
    Args:
        repo_path: Path to repository
        file_path: File to blame
        start_line: Start line number
        end_line: End line number
        
    Returns:
        List of blame entries with commit and author info
    """
    params = {"path": repo_path, "file": file_path}
    if start_line:
        params["start_line"] = start_line
    if end_line:
        params["end_line"] = end_line
    return await gateway.call("git", "blame", params)


async def git_tags(repo_path: str = ".") -> List[Dict[str, Any]]:
    """
    List tags.
    
    Args:
        repo_path: Path to repository
        
    Returns:
        List of tag info dicts
    """
    return await gateway.call("git", "tags", {"path": repo_path})


async def git_remote_list(repo_path: str = ".") -> List[Dict[str, Any]]:
    """
    List remotes.
    
    Args:
        repo_path: Path to repository
        
    Returns:
        List of remote info dicts with name and URLs
    """
    return await gateway.call("git", "remote_list", {"path": repo_path})


# =============================================================================
# Staging Operations (Tier 2)
# =============================================================================

async def git_add(
    repo_path: str,
    files: List[str] = None,
    all_changes: bool = False
) -> bool:
    """
    Stage files for commit.
    
    Args:
        repo_path: Path to repository
        files: List of files to stage
        all_changes: Stage all changes (including deletions)
        
    Returns:
        True if staging succeeded
    """
    params = {"path": repo_path}
    if all_changes:
        params["all"] = True
    elif files:
        params["files"] = files
    else:
        params["files"] = ["."]
    return await gateway.call("git", "add", params)


async def git_reset(
    repo_path: str,
    files: List[str] = None,
    mode: str = "mixed"
) -> bool:
    """
    Unstage files or reset to commit.
    
    Args:
        repo_path: Path to repository
        files: Files to unstage (None for all)
        mode: Reset mode ("soft", "mixed", "hard")
        
    Returns:
        True if reset succeeded
        
    WARNING: mode="hard" is a Tier 3 operation!
    """
    params = {"path": repo_path, "mode": mode}
    if files:
        params["files"] = files
    return await gateway.call("git", "reset", params)


# =============================================================================
# Commit Operations (Tier 2)
# =============================================================================

async def git_commit(
    repo_path: str,
    message: str,
    amend: bool = False
) -> Dict[str, Any]:
    """
    Commit staged changes.
    
    Args:
        repo_path: Path to repository
        message: Commit message
        amend: Amend previous commit
        
    Returns:
        Dict with commit info (sha, message)
    """
    return await gateway.call("git", "commit", {
        "path": repo_path,
        "message": message,
        "amend": amend
    })


# =============================================================================
# Branch Operations (Tier 2)
# =============================================================================

async def git_checkout(
    repo_path: str,
    ref: str,
    create: bool = False,
    force: bool = False
) -> bool:
    """
    Checkout branch or commit.
    
    Args:
        repo_path: Path to repository
        ref: Branch name or commit SHA
        create: Create new branch
        force: Force checkout (discard changes)
        
    Returns:
        True if checkout succeeded
        
    WARNING: force=True is a destructive operation
    """
    return await gateway.call("git", "checkout", {
        "path": repo_path,
        "ref": ref,
        "create": create,
        "force": force
    })


async def git_branch_create(
    repo_path: str,
    name: str,
    start_point: str = None
) -> bool:
    """
    Create a new branch.
    
    Args:
        repo_path: Path to repository
        name: New branch name
        start_point: Starting commit/branch
        
    Returns:
        True if branch was created
    """
    params = {"path": repo_path, "name": name}
    if start_point:
        params["start_point"] = start_point
    return await gateway.call("git", "branch_create", params)


async def git_branch_delete(
    repo_path: str,
    name: str,
    force: bool = False
) -> bool:
    """
    Delete a branch.
    
    Args:
        repo_path: Path to repository
        name: Branch name to delete
        force: Force delete unmerged branch
        
    Returns:
        True if branch was deleted
    """
    return await gateway.call("git", "branch_delete", {
        "path": repo_path,
        "name": name,
        "force": force
    })


async def git_merge(
    repo_path: str,
    branch: str,
    message: str = None,
    no_ff: bool = False
) -> Dict[str, Any]:
    """
    Merge a branch.
    
    Args:
        repo_path: Path to repository
        branch: Branch to merge
        message: Merge commit message
        no_ff: Force merge commit even for fast-forward
        
    Returns:
        Merge result info
    """
    params = {"path": repo_path, "branch": branch, "no_ff": no_ff}
    if message:
        params["message"] = message
    return await gateway.call("git", "merge", params)


# =============================================================================
# Remote Operations (Tier 2)
# =============================================================================

async def git_push(
    repo_path: str,
    remote: str = "origin",
    branch: str = None,
    force: bool = False,
    set_upstream: bool = False
) -> bool:
    """
    Push to remote.
    
    Args:
        repo_path: Path to repository
        remote: Remote name
        branch: Branch to push
        force: Force push (Tier 3!)
        set_upstream: Set upstream tracking
        
    Returns:
        True if push succeeded
        
    WARNING: force=True is a Tier 3 destructive operation!
    """
    params = {
        "path": repo_path,
        "remote": remote,
        "force": force,
        "set_upstream": set_upstream
    }
    if branch:
        params["branch"] = branch
    return await gateway.call("git", "push", params)


async def git_pull(
    repo_path: str,
    remote: str = "origin",
    branch: str = None,
    rebase: bool = False
) -> Dict[str, Any]:
    """
    Pull from remote.
    
    Args:
        repo_path: Path to repository
        remote: Remote name
        branch: Branch to pull
        rebase: Rebase instead of merge
        
    Returns:
        Pull result info
    """
    params = {"path": repo_path, "remote": remote, "rebase": rebase}
    if branch:
        params["branch"] = branch
    return await gateway.call("git", "pull", params)


async def git_fetch(
    repo_path: str,
    remote: str = "origin",
    prune: bool = False
) -> bool:
    """
    Fetch from remote.
    
    Args:
        repo_path: Path to repository
        remote: Remote name
        prune: Remove deleted remote branches
        
    Returns:
        True if fetch succeeded
    """
    return await gateway.call("git", "fetch", {
        "path": repo_path,
        "remote": remote,
        "prune": prune
    })


# =============================================================================
# Stash Operations (Tier 2)
# =============================================================================

async def git_stash(
    repo_path: str,
    message: str = None,
    include_untracked: bool = False
) -> bool:
    """
    Stash changes.
    
    Args:
        repo_path: Path to repository
        message: Stash message
        include_untracked: Include untracked files
        
    Returns:
        True if stash succeeded
    """
    params = {"path": repo_path, "include_untracked": include_untracked}
    if message:
        params["message"] = message
    return await gateway.call("git", "stash", params)


async def git_stash_list(repo_path: str = ".") -> List[Dict[str, Any]]:
    """
    List stashes.
    
    Args:
        repo_path: Path to repository
        
    Returns:
        List of stash info dicts
    """
    return await gateway.call("git", "stash_list", {"path": repo_path})


async def git_stash_pop(repo_path: str, index: int = 0) -> bool:
    """
    Pop stashed changes.
    
    Args:
        repo_path: Path to repository
        index: Stash index to pop
        
    Returns:
        True if pop succeeded
    """
    return await gateway.call("git", "stash_pop", {
        "path": repo_path,
        "index": index
    })


async def git_stash_drop(repo_path: str, index: int = 0) -> bool:
    """
    Drop a stash.
    
    Args:
        repo_path: Path to repository
        index: Stash index to drop
        
    Returns:
        True if drop succeeded
    """
    return await gateway.call("git", "stash_drop", {
        "path": repo_path,
        "index": index
    })


# =============================================================================
# Repository Operations (Tier 2)
# =============================================================================

async def git_init(
    path: str,
    bare: bool = False,
    initial_branch: str = None
) -> bool:
    """
    Initialize a new repository.
    
    Args:
        path: Path for new repository
        bare: Create bare repository
        initial_branch: Name of initial branch
        
    Returns:
        True if init succeeded
    """
    params = {"path": path, "bare": bare}
    if initial_branch:
        params["initial_branch"] = initial_branch
    return await gateway.call("git", "init", params)


async def git_clone(
    url: str,
    path: str,
    branch: str = None,
    depth: int = None
) -> bool:
    """
    Clone a repository.
    
    Args:
        url: Repository URL
        path: Local path for clone
        branch: Branch to clone
        depth: Shallow clone depth
        
    Returns:
        True if clone succeeded
    """
    params = {"url": url, "path": path}
    if branch:
        params["branch"] = branch
    if depth:
        params["depth"] = depth
    return await gateway.call("git", "clone", params)
