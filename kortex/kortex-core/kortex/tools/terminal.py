"""Terminal/shell execution tools for KORTEX."""

import asyncio
import shlex
import os
from typing import Optional

from .registry import tool


# Commands that are generally safe (tier 1)
SAFE_COMMANDS = {
    'ls', 'dir', 'pwd', 'cd', 'echo', 'cat', 'head', 'tail', 'grep', 'find',
    'which', 'where', 'type', 'whoami', 'hostname', 'date', 'time',
    'python', 'node', 'npm', 'pip', 'cargo', 'go', 'dotnet',
    'git',  # Git handled separately for granular control
}

# Commands that need review (tier 2)
REVIEW_COMMANDS = {
    'mv', 'cp', 'mkdir', 'touch', 'chmod', 'chown',
    'npm install', 'pip install', 'cargo build',
    'docker', 'docker-compose',
}

# Commands that are dangerous (tier 3)
DANGEROUS_COMMANDS = {
    'rm', 'rmdir', 'del', 'format', 'fdisk',
    'sudo', 'su', 'runas',
    'curl', 'wget',  # Network operations
    'ssh', 'scp', 'rsync',
    'kill', 'pkill', 'taskkill',
    'shutdown', 'reboot',
    'reg', 'regedit',  # Windows registry
}


def _analyze_command_tier(command: str) -> int:
    """Analyze a command to determine its actual permission tier.
    
    Args:
        command: Shell command to analyze
        
    Returns:
        Tier level (1=safe, 2=review, 3=dangerous)
    """
    # Get the base command (first word)
    parts = command.strip().split()
    if not parts:
        return 3  # Empty command is suspicious
    
    base_cmd = parts[0].lower()
    
    # Remove path if present
    base_cmd = os.path.basename(base_cmd)
    
    # Remove extension on Windows
    if base_cmd.endswith('.exe') or base_cmd.endswith('.cmd') or base_cmd.endswith('.bat'):
        base_cmd = os.path.splitext(base_cmd)[0]
    
    # Check dangerous first (highest priority)
    if base_cmd in DANGEROUS_COMMANDS:
        return 3
    
    # Check for dangerous patterns in full command
    command_lower = command.lower()
    dangerous_patterns = [
        'rm -rf', 'rm -r', 'del /f', 'del /s',
        '> /dev/', 'format c:', '| rm',
        'sudo rm', 'sudo dd',
    ]
    for pattern in dangerous_patterns:
        if pattern in command_lower:
            return 3
    
    # Check review commands
    if base_cmd in REVIEW_COMMANDS:
        return 2
    
    # Check safe commands
    if base_cmd in SAFE_COMMANDS:
        return 1
    
    # Unknown commands default to tier 2 (review)
    return 2


@tool(
    id="terminal_runner",
    name="Terminal Runner",
    description="Execute shell commands. Returns stdout, stderr, and exit code. Command tier is analyzed for safety.",
    tier=1,  # Base tier, elevated based on command analysis
    schema={
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "Shell command to execute"
            },
            "cwd": {
                "type": "string",
                "description": "Working directory for command execution"
            },
            "timeout": {
                "type": "integer",
                "default": 30,
                "description": "Timeout in seconds"
            },
            "shell": {
                "type": "boolean",
                "default": True,
                "description": "Whether to run through shell"
            }
        },
        "required": ["command"]
    },
    returns={
        "type": "object",
        "properties": {
            "stdout": {"type": "string"},
            "stderr": {"type": "string"},
            "exit_code": {"type": "integer"},
            "command_tier": {"type": "integer"},
            "timed_out": {"type": "boolean"}
        }
    }
)
async def terminal_runner(params: dict) -> dict:
    """Execute a shell command and return results.
    
    Args:
        params: Dict with 'command', optional 'cwd', 'timeout', 'shell'
        
    Returns:
        Dict with stdout, stderr, exit_code, command_tier, timed_out
    """
    command = params["command"]
    cwd = params.get("cwd", os.getcwd())
    timeout = params.get("timeout", 30)
    use_shell = params.get("shell", True)
    
    # Analyze command tier
    command_tier = _analyze_command_tier(command)
    
    try:
        # Create subprocess
        if use_shell:
            process = await asyncio.create_subprocess_shell(
                command,
                cwd=cwd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
        else:
            args = shlex.split(command)
            process = await asyncio.create_subprocess_exec(
                *args,
                cwd=cwd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
        
        # Wait for completion with timeout
        try:
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=timeout
            )
            timed_out = False
        except asyncio.TimeoutError:
            process.kill()
            stdout, stderr = await process.communicate()
            timed_out = True
        
        return {
            "stdout": stdout.decode('utf-8', errors='replace'),
            "stderr": stderr.decode('utf-8', errors='replace'),
            "exit_code": process.returncode or -1 if timed_out else process.returncode,
            "command_tier": command_tier,
            "timed_out": timed_out
        }
        
    except Exception as e:
        return {
            "stdout": "",
            "stderr": str(e),
            "exit_code": -1,
            "command_tier": command_tier,
            "timed_out": False
        }


def get_command_tier(command: str) -> int:
    """Public function to check command tier without executing.
    
    Args:
        command: Shell command to analyze
        
    Returns:
        Tier level (1=safe, 2=review, 3=dangerous)
    """
    return _analyze_command_tier(command)
