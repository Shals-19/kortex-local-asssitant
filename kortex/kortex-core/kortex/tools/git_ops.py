"""Git operation tools for KORTEX."""

import asyncio
import os
from typing import Optional

from .registry import tool


async def _run_git(args: list[str], cwd: Optional[str] = None) -> dict:
    """Run a git command and return results.
    
    Args:
        args: Git command arguments (without 'git')
        cwd: Working directory
        
    Returns:
        Dict with stdout, stderr, exit_code
    """
    cwd = cwd or os.getcwd()
    
    try:
        process = await asyncio.create_subprocess_exec(
            'git', *args,
            cwd=cwd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, stderr = await process.communicate()
        
        return {
            "stdout": stdout.decode('utf-8', errors='replace'),
            "stderr": stderr.decode('utf-8', errors='replace'),
            "exit_code": process.returncode
        }
    except Exception as e:
        return {
            "stdout": "",
            "stderr": str(e),
            "exit_code": -1
        }


@tool(
    id="git_status",
    name="Git Status",
    description="Get the current git repository status.",
    tier=1,
    schema={
        "type": "object",
        "properties": {
            "cwd": {
                "type": "string",
                "description": "Repository directory"
            },
            "short": {
                "type": "boolean",
                "default": False,
                "description": "Use short format"
            }
        }
    },
    returns={
        "type": "object",
        "properties": {
            "output": {"type": "string"},
            "branch": {"type": "string"},
            "clean": {"type": "boolean"}
        }
    }
)
async def git_status(params: dict) -> dict:
    """Get git status.
    
    Args:
        params: Dict with optional 'cwd', 'short'
        
    Returns:
        Dict with output, current branch, and clean status
    """
    cwd = params.get("cwd")
    short = params.get("short", False)
    
    args = ['status']
    if short:
        args.append('--short')
    
    result = await _run_git(args, cwd)
    
    # Get branch name
    branch_result = await _run_git(['branch', '--show-current'], cwd)
    branch = branch_result['stdout'].strip()
    
    # Check if clean
    clean = 'nothing to commit' in result['stdout'] or (short and not result['stdout'].strip())
    
    return {
        "output": result['stdout'],
        "branch": branch,
        "clean": clean,
        "exit_code": result['exit_code']
    }


@tool(
    id="git_log",
    name="Git Log",
    description="View git commit history.",
    tier=1,
    schema={
        "type": "object",
        "properties": {
            "cwd": {
                "type": "string",
                "description": "Repository directory"
            },
            "limit": {
                "type": "integer",
                "default": 10,
                "description": "Number of commits to show"
            },
            "oneline": {
                "type": "boolean",
                "default": True,
                "description": "Use oneline format"
            },
            "path": {
                "type": "string",
                "description": "Filter commits by file path"
            }
        }
    },
    returns={
        "type": "object",
        "properties": {
            "commits": {"type": "array"},
            "output": {"type": "string"}
        }
    }
)
async def git_log(params: dict) -> dict:
    """View git log.
    
    Args:
        params: Dict with optional 'cwd', 'limit', 'oneline', 'path'
        
    Returns:
        Dict with commits list and raw output
    """
    cwd = params.get("cwd")
    limit = params.get("limit", 10)
    oneline = params.get("oneline", True)
    path = params.get("path")
    
    args = ['log', f'-{limit}']
    if oneline:
        args.append('--oneline')
    if path:
        args.extend(['--', path])
    
    result = await _run_git(args, cwd)
    
    # Parse commits if oneline format
    commits = []
    if oneline and result['exit_code'] == 0:
        for line in result['stdout'].strip().split('\n'):
            if line:
                parts = line.split(' ', 1)
                commits.append({
                    "hash": parts[0],
                    "message": parts[1] if len(parts) > 1 else ""
                })
    
    return {
        "commits": commits,
        "output": result['stdout'],
        "exit_code": result['exit_code']
    }


@tool(
    id="git_diff",
    name="Git Diff",
    description="Show changes between commits, working tree, etc.",
    tier=1,
    schema={
        "type": "object",
        "properties": {
            "cwd": {
                "type": "string",
                "description": "Repository directory"
            },
            "staged": {
                "type": "boolean",
                "default": False,
                "description": "Show staged changes"
            },
            "path": {
                "type": "string",
                "description": "Specific file to diff"
            },
            "ref": {
                "type": "string",
                "description": "Compare against this ref (commit, branch)"
            }
        }
    },
    returns={
        "type": "object",
        "properties": {
            "diff": {"type": "string"},
            "files_changed": {"type": "integer"}
        }
    }
)
async def git_diff(params: dict) -> dict:
    """Show git diff.
    
    Args:
        params: Dict with optional 'cwd', 'staged', 'path', 'ref'
        
    Returns:
        Dict with diff content and number of files changed
    """
    cwd = params.get("cwd")
    staged = params.get("staged", False)
    path = params.get("path")
    ref = params.get("ref")
    
    args = ['diff']
    if staged:
        args.append('--staged')
    if ref:
        args.append(ref)
    if path:
        args.extend(['--', path])
    
    result = await _run_git(args, cwd)
    
    # Count files changed
    stat_args = args + ['--stat']
    stat_result = await _run_git(stat_args, cwd)
    files_changed = stat_result['stdout'].count('|')
    
    return {
        "diff": result['stdout'],
        "files_changed": files_changed,
        "exit_code": result['exit_code']
    }


@tool(
    id="git_add",
    name="Git Add",
    description="Stage files for commit.",
    tier=2,
    schema={
        "type": "object",
        "properties": {
            "cwd": {
                "type": "string",
                "description": "Repository directory"
            },
            "paths": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Files to stage"
            },
            "all": {
                "type": "boolean",
                "default": False,
                "description": "Stage all changes"
            }
        }
    },
    returns={
        "type": "object",
        "properties": {
            "success": {"type": "boolean"},
            "staged_files": {"type": "array"}
        }
    }
)
async def git_add(params: dict) -> dict:
    """Stage files for commit.
    
    Args:
        params: Dict with optional 'cwd', 'paths', 'all'
        
    Returns:
        Dict with success status and list of staged files
    """
    cwd = params.get("cwd")
    paths = params.get("paths", [])
    add_all = params.get("all", False)
    
    if add_all:
        args = ['add', '-A']
    elif paths:
        args = ['add'] + paths
    else:
        return {
            "success": False,
            "staged_files": [],
            "error": "No files specified and all=False"
        }
    
    result = await _run_git(args, cwd)
    
    # Get list of staged files
    staged_result = await _run_git(['diff', '--staged', '--name-only'], cwd)
    staged_files = [f for f in staged_result['stdout'].strip().split('\n') if f]
    
    return {
        "success": result['exit_code'] == 0,
        "staged_files": staged_files,
        "exit_code": result['exit_code']
    }


@tool(
    id="git_commit",
    name="Git Commit",
    description="Create a new commit with staged changes.",
    tier=2,
    schema={
        "type": "object",
        "properties": {
            "cwd": {
                "type": "string",
                "description": "Repository directory"
            },
            "message": {
                "type": "string",
                "description": "Commit message"
            },
            "amend": {
                "type": "boolean",
                "default": False,
                "description": "Amend previous commit"
            }
        },
        "required": ["message"]
    },
    returns={
        "type": "object",
        "properties": {
            "success": {"type": "boolean"},
            "commit_hash": {"type": "string"},
            "message": {"type": "string"}
        }
    }
)
async def git_commit(params: dict) -> dict:
    """Create a git commit.
    
    Args:
        params: Dict with 'message', optional 'cwd', 'amend'
        
    Returns:
        Dict with success status, commit hash, and message
    """
    cwd = params.get("cwd")
    message = params["message"]
    amend = params.get("amend", False)
    
    args = ['commit', '-m', message]
    if amend:
        args.append('--amend')
    
    result = await _run_git(args, cwd)
    
    # Get the commit hash
    if result['exit_code'] == 0:
        hash_result = await _run_git(['rev-parse', 'HEAD'], cwd)
        commit_hash = hash_result['stdout'].strip()[:8]
    else:
        commit_hash = ""
    
    return {
        "success": result['exit_code'] == 0,
        "commit_hash": commit_hash,
        "message": message,
        "output": result['stdout'] + result['stderr'],
        "exit_code": result['exit_code']
    }


@tool(
    id="git_push",
    name="Git Push",
    description="Push commits to remote repository.",
    tier=2,
    schema={
        "type": "object",
        "properties": {
            "cwd": {
                "type": "string",
                "description": "Repository directory"
            },
            "remote": {
                "type": "string",
                "default": "origin",
                "description": "Remote name"
            },
            "branch": {
                "type": "string",
                "description": "Branch to push (defaults to current)"
            },
            "force": {
                "type": "boolean",
                "default": False,
                "description": "Force push"
            },
            "set_upstream": {
                "type": "boolean",
                "default": False,
                "description": "Set upstream tracking"
            }
        }
    },
    returns={
        "type": "object",
        "properties": {
            "success": {"type": "boolean"},
            "output": {"type": "string"}
        }
    }
)
async def git_push(params: dict) -> dict:
    """Push to remote.
    
    Args:
        params: Dict with optional 'cwd', 'remote', 'branch', 'force', 'set_upstream'
        
    Returns:
        Dict with success status and output
    """
    cwd = params.get("cwd")
    remote = params.get("remote", "origin")
    branch = params.get("branch")
    force = params.get("force", False)
    set_upstream = params.get("set_upstream", False)
    
    args = ['push', remote]
    if branch:
        args.append(branch)
    if force:
        args.append('--force')
    if set_upstream:
        args.append('--set-upstream')
    
    result = await _run_git(args, cwd)
    
    return {
        "success": result['exit_code'] == 0,
        "output": result['stdout'] + result['stderr'],
        "exit_code": result['exit_code']
    }


@tool(
    id="git_pull",
    name="Git Pull",
    description="Fetch and merge changes from remote repository.",
    tier=2,
    schema={
        "type": "object",
        "properties": {
            "cwd": {
                "type": "string",
                "description": "Repository directory"
            },
            "remote": {
                "type": "string",
                "default": "origin",
                "description": "Remote name"
            },
            "branch": {
                "type": "string",
                "description": "Branch to pull"
            },
            "rebase": {
                "type": "boolean",
                "default": False,
                "description": "Use rebase instead of merge"
            }
        }
    },
    returns={
        "type": "object",
        "properties": {
            "success": {"type": "boolean"},
            "output": {"type": "string"},
            "conflicts": {"type": "boolean"}
        }
    }
)
async def git_pull(params: dict) -> dict:
    """Pull from remote.
    
    Args:
        params: Dict with optional 'cwd', 'remote', 'branch', 'rebase'
        
    Returns:
        Dict with success status, output, and conflicts flag
    """
    cwd = params.get("cwd")
    remote = params.get("remote", "origin")
    branch = params.get("branch")
    rebase = params.get("rebase", False)
    
    args = ['pull', remote]
    if branch:
        args.append(branch)
    if rebase:
        args.append('--rebase')
    
    result = await _run_git(args, cwd)
    
    # Check for conflicts
    conflicts = 'CONFLICT' in result['stdout'] or 'CONFLICT' in result['stderr']
    
    return {
        "success": result['exit_code'] == 0 and not conflicts,
        "output": result['stdout'] + result['stderr'],
        "conflicts": conflicts,
        "exit_code": result['exit_code']
    }


@tool(
    id="git_branch",
    name="Git Branch",
    description="List, create, or delete branches.",
    tier=2,
    schema={
        "type": "object",
        "properties": {
            "cwd": {
                "type": "string",
                "description": "Repository directory"
            },
            "action": {
                "type": "string",
                "enum": ["list", "create", "delete"],
                "default": "list",
                "description": "Action to perform"
            },
            "name": {
                "type": "string",
                "description": "Branch name (for create/delete)"
            },
            "force": {
                "type": "boolean",
                "default": False,
                "description": "Force delete unmerged branch"
            }
        }
    },
    returns={
        "type": "object",
        "properties": {
            "success": {"type": "boolean"},
            "branches": {"type": "array"},
            "current": {"type": "string"}
        }
    }
)
async def git_branch(params: dict) -> dict:
    """Manage git branches.
    
    Args:
        params: Dict with optional 'cwd', 'action', 'name', 'force'
        
    Returns:
        Dict with success status, branch list, and current branch
    """
    cwd = params.get("cwd")
    action = params.get("action", "list")
    name = params.get("name")
    force = params.get("force", False)
    
    if action == "list":
        result = await _run_git(['branch', '-a'], cwd)
        branches = []
        current = ""
        for line in result['stdout'].strip().split('\n'):
            if line:
                if line.startswith('*'):
                    current = line[2:].strip()
                    branches.append(current)
                else:
                    branches.append(line.strip())
        return {
            "success": True,
            "branches": branches,
            "current": current
        }
    
    elif action == "create":
        if not name:
            return {"success": False, "error": "Branch name required"}
        result = await _run_git(['branch', name], cwd)
        return {
            "success": result['exit_code'] == 0,
            "branches": [],
            "current": "",
            "output": result['stdout'] + result['stderr']
        }
    
    elif action == "delete":
        if not name:
            return {"success": False, "error": "Branch name required"}
        flag = '-D' if force else '-d'
        result = await _run_git(['branch', flag, name], cwd)
        return {
            "success": result['exit_code'] == 0,
            "branches": [],
            "current": "",
            "output": result['stdout'] + result['stderr']
        }
    
    return {"success": False, "error": f"Unknown action: {action}"}
