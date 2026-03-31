"""
KORTEX CLI - Local Intelligence. Zero Overhead.

Command-line interface for the Kortex AI assistant.
Uses Click for command handling and Rich for beautiful terminal output.
"""

import click
import asyncio
import json
from datetime import datetime
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt, Confirm
from rich.markdown import Markdown
from rich import box

console = Console()


def run_async(coro):
    """Helper to run async functions from sync CLI commands."""
    return asyncio.get_event_loop().run_until_complete(coro)


def format_age(dt: datetime) -> str:
    """Format datetime as human-readable age."""
    if not dt:
        return "N/A"
    delta = datetime.now() - dt
    if delta.days > 0:
        return f"{delta.days}d"
    hours = delta.seconds // 3600
    if hours > 0:
        return f"{hours}h"
    minutes = delta.seconds // 60
    return f"{minutes}m" if minutes > 0 else "now"


@click.group()
@click.version_option(version="0.1.0", prog_name="kortex")
def cli():
    """KORTEX - Local Intelligence. Zero Overhead.
    
    \b
    A local-first AI assistant that helps you manage projects,
    track problems, run workflows, and make decisions.
    """
    pass


# ═══════════════════════════════════════════════════════════════════════════════
# PROJECT COMMANDS
# ═══════════════════════════════════════════════════════════════════════════════

@cli.command()
@click.option('--path', '-p', required=True, type=click.Path(exists=True), help='Project root path')
@click.option('--name', '-n', help='Project name (defaults to folder name)')
@click.option('--stack', '-s', help='Tech stack (auto-detected if not provided)')
def register(path, name, stack):
    """Register an existing project with Kortex.
    
    \b
    Examples:
        kortex register -p ./my-project
        kortex register -p ./api -n "Backend API" -s fastapi
    """
    from cli_helpers import project_card
    
    # TODO: Implement project registration logic
    console.print(Panel(
        f"[green]✓[/green] Registering project at [cyan]{path}[/cyan]",
        title="Project Registration",
        border_style="green"
    ))
    console.print(f"  Name: [bold]{name or 'auto-detected'}[/bold]")
    console.print(f"  Stack: [bold]{stack or 'auto-detecting...'}[/bold]")


@cli.command()
@click.argument('stack')
@click.argument('name')
@click.option('--path', '-p', type=click.Path(), help='Parent directory (defaults to current)')
def create(stack, name, path):
    """Bootstrap a new project from a template.
    
    \b
    Supported stacks: fastapi, nextjs, react, python, node
    
    \b
    Examples:
        kortex create fastapi my-api
        kortex create nextjs frontend -p ./projects
    """
    import os
    target_path = os.path.join(path or '.', name)
    
    console.print(Panel(
        f"[cyan]Creating new {stack} project:[/cyan] [bold]{name}[/bold]\n"
        f"Location: [dim]{target_path}[/dim]",
        title="🚀 Project Bootstrap",
        border_style="cyan"
    ))
    
    # TODO: Implement project scaffolding
    with console.status("[bold green]Scaffolding project..."):
        pass  # Implementation here
    
    console.print("[green]✓[/green] Project created successfully!")


@cli.command()
@click.argument('project')
def switch(project):
    """Switch to a project context.
    
    \b
    Example:
        kortex switch my-api
    """
    console.print(f"[cyan]→[/cyan] Switching to project: [bold]{project}[/bold]")
    # TODO: Implement context switching


@cli.command('list')
@click.option('--status', type=click.Choice(['active', 'archived', 'all']), default='active',
              help='Filter by project status')
def list_projects(status):
    """List registered projects.
    
    \b
    Examples:
        kortex list
        kortex list --status archived
    """
    table = Table(title="Registered Projects", box=box.ROUNDED)
    table.add_column("Name", style="cyan", no_wrap=True)
    table.add_column("Stack", style="magenta")
    table.add_column("Path", style="dim")
    table.add_column("Status", style="green")
    
    # TODO: Fetch actual projects from storage
    # Placeholder data
    table.add_row("kortex-core", "Python", "~/projects/kortex", "● active")
    table.add_row("my-api", "FastAPI", "~/projects/api", "● active")
    
    console.print(table)


@cli.command()
def status():
    """Show current project status.
    
    Displays overview of the active project including recent problems,
    pending tasks, and workflow suggestions.
    """
    console.print(Panel(
        "[bold cyan]Current Project:[/bold cyan] kortex-core\n"
        "[dim]Stack: Python | Last active: just now[/dim]\n\n"
        "📋 [yellow]3[/yellow] pending tasks\n"
        "🔴 [red]1[/red] open P1 problem\n"
        "✅ [green]12[/green] resolved this week",
        title="Project Status",
        border_style="blue"
    ))


# ═══════════════════════════════════════════════════════════════════════════════
# PROBLEM COMMANDS
# ═══════════════════════════════════════════════════════════════════════════════

@cli.command()
@click.argument('title')
@click.option('--priority', '-p', type=click.Choice(['P1', 'P2', 'P3']), default='P2',
              help='Priority level (P1=critical, P2=normal, P3=low)')
@click.option('--description', '-d', help='Problem description')
@click.option('--project', help='Project ID (uses current project if not specified)')
@click.option('--stack-trace', '-s', help='Stack trace text')
@click.option('--blocking', '-b', help='ID of problem this is blocked by')
def problem(title, priority, description, project, stack_trace, blocking):
    """Log a new problem.
    
    \b
    Priority levels:
        P1 - Critical, needs immediate attention
        P2 - Normal priority (default)
        P3 - Low priority, can wait
    
    \b
    Examples:
        kortex problem "API returning 500 errors" -p P1
        kortex problem "Improve login UX" -d "Users confused by flow"
        kortex problem "Build failing" -s "traceback text..."
    """
    from .features.problem_tracker import problem_tracker
    
    priority_colors = {'P1': 'red', 'P2': 'yellow', 'P3': 'blue'}
    color = priority_colors[priority]
    
    try:
        # Use a default project ID for now if not specified
        project_id = project or "default"
        
        problem_obj = run_async(problem_tracker.create(
            project_id=project_id,
            title=title,
            priority=priority,
            description=description,
            stack_trace=stack_trace,
            blocking_id=blocking,
        ))
        
        console.print(Panel(
            f"[bold]{title}[/bold]\n"
            f"Priority: [{color}]{priority}[/{color}]\n"
            f"Description: {description or '[dim]None provided[/dim]'}",
            title="📝 Problem Logged",
            border_style=color
        ))
        console.print(f"[dim]ID: {problem_obj.id[:8]} | Created: just now[/dim]")
        
    except Exception as e:
        console.print(f"[red]Error creating problem:[/red] {e}")


@cli.command()
@click.option('--open', 'status', flag_value='open', default=True, help='Show open problems (default)')
@click.option('--all', 'status', flag_value='all', help='Show all problems')
@click.option('--resolved', 'status', flag_value='resolved', help='Show resolved problems')
@click.option('--search', '-s', help='Search problems by keyword')
@click.option('--project', '-p', help='Filter by project ID')
@click.option('--priority', type=click.Choice(['P1', 'P2', 'P3']), help='Filter by priority')
@click.option('--limit', '-n', default=50, help='Maximum results to show')
def problems(status, search, project, priority, limit):
    """List problems.
    
    \b
    Examples:
        kortex problems
        kortex problems --all
        kortex problems -s "database" -p my-api
        kortex problems --priority P1
    """
    from .features.problem_tracker import problem_tracker
    
    try:
        # Map status flag to filter value
        status_filter = None if status == 'all' else status
        
        problems_list = run_async(problem_tracker.list_problems(
            project_id=project,
            status=status_filter,
            priority=priority,
            search=search,
            limit=limit,
        ))
        
        if not problems_list:
            console.print("[dim]No problems found matching criteria[/dim]")
            return
        
        table = Table(title="Problems", box=box.ROUNDED)
        table.add_column("ID", style="dim", no_wrap=True)
        table.add_column("Priority", justify="center")
        table.add_column("Title", style="white", max_width=40)
        table.add_column("Status", style="cyan")
        table.add_column("Age", style="dim")
        
        priority_colors = {'P1': 'red', 'P2': 'yellow', 'P3': 'blue'}
        status_colors = {'open': 'yellow', 'resolved': 'green'}
        
        for p in problems_list:
            p_color = priority_colors.get(p.priority, 'white')
            s_color = status_colors.get(p.status, 'white')
            
            table.add_row(
                p.id[:8],
                f"[{p_color}]{p.priority}[/{p_color}]",
                p.title[:40] + ('...' if len(p.title) > 40 else ''),
                f"[{s_color}]{p.status}[/{s_color}]",
                format_age(p.created_at),
            )
        
        console.print(table)
        
    except Exception as e:
        console.print(f"[red]Error listing problems:[/red] {e}")


@cli.command()
@click.argument('problem_id')
@click.argument('resolution')
def resolve(problem_id, resolution):
    """Resolve a problem with notes.
    
    \b
    Example:
        kortex resolve abc123 "Fixed null pointer in auth middleware"
    """
    from .features.problem_tracker import problem_tracker
    
    try:
        problem = run_async(problem_tracker.resolve(problem_id, resolution))
        
        console.print(Panel(
            f"[green]✓[/green] Problem [bold]{problem_id[:8]}[/bold] resolved\n\n"
            f"[dim]Resolution:[/dim] {resolution}",
            title="Problem Resolved",
            border_style="green"
        ))
        
    except ValueError as e:
        console.print(f"[red]Error:[/red] {e}")
    except Exception as e:
        console.print(f"[red]Error resolving problem:[/red] {e}")


# ═══════════════════════════════════════════════════════════════════════════════
# WORKFLOW COMMANDS
# ═══════════════════════════════════════════════════════════════════════════════

@cli.command()
@click.argument('workflow_name')
def run(workflow_name):
    """Run a saved workflow.
    
    \b
    Example:
        kortex run deploy-staging
    """
    from cli_helpers import workflow_steps, permission_prompt
    
    console.print(Panel(
        f"[bold cyan]Running workflow:[/bold cyan] {workflow_name}",
        border_style="cyan"
    ))
    
    # TODO: Load and execute workflow
    with console.status(f"[bold green]Executing {workflow_name}..."):
        pass


@cli.command()
@click.option('--project', is_flag=True, help='Show project-specific workflows only')
@click.option('--global', 'global_', is_flag=True, help='Show global workflows only')
def workflows(project, global_):
    """List saved workflows.
    
    \b
    Examples:
        kortex workflows
        kortex workflows --project
        kortex workflows --global
    """
    table = Table(title="Workflows", box=box.ROUNDED)
    table.add_column("Name", style="cyan", no_wrap=True)
    table.add_column("Scope", style="magenta")
    table.add_column("Steps", justify="right")
    table.add_column("Last Run", style="dim")
    
    # TODO: Fetch workflows
    table.add_row("deploy-staging", "project", "5", "2h ago")
    table.add_row("morning-standup", "global", "3", "yesterday")
    
    console.print(table)


@cli.group()
def workflow():
    """Workflow management commands."""
    pass


@workflow.command('promote')
@click.argument('name')
def workflow_promote(name):
    """Promote a project workflow to global scope.
    
    \b
    Example:
        kortex workflow promote deploy-staging
    """
    console.print(f"[green]✓[/green] Workflow [bold]{name}[/bold] promoted to global scope")


@workflow.command('create')
@click.argument('name')
@click.option('--steps', '-s', multiple=True, help='Workflow steps')
def workflow_create(name, steps):
    """Create a new workflow.
    
    \b
    Example:
        kortex workflow create deploy -s "npm test" -s "npm build" -s "deploy.sh"
    """
    console.print(f"[green]✓[/green] Created workflow: [bold]{name}[/bold]")
    if steps:
        for i, step in enumerate(steps, 1):
            console.print(f"  {i}. {step}")


@workflow.command('delete')
@click.argument('name')
@click.option('--force', '-f', is_flag=True, help='Skip confirmation')
def workflow_delete(name, force):
    """Delete a workflow.
    
    \b
    Example:
        kortex workflow delete old-workflow
    """
    if not force:
        if not Confirm.ask(f"Delete workflow [bold]{name}[/bold]?"):
            console.print("[yellow]Cancelled[/yellow]")
            return
    
    console.print(f"[red]✗[/red] Deleted workflow: [bold]{name}[/bold]")


# ═══════════════════════════════════════════════════════════════════════════════
# DECISION COMMANDS
# ═══════════════════════════════════════════════════════════════════════════════

@cli.command()
@click.argument('title')
@click.option('--rationale', '-r', help='Decision rationale')
@click.option('--alternatives', '-a', multiple=True, help='Alternatives considered')
def decide(title, rationale, alternatives):
    """Log a decision with rationale.
    
    \b
    Example:
        kortex decide "Use PostgreSQL" -r "Better JSON support" -a "MySQL" -a "MongoDB"
    """
    if not rationale:
        rationale = Prompt.ask("Rationale")
    
    console.print(Panel(
        f"[bold]{title}[/bold]\n\n"
        f"[dim]Rationale:[/dim] {rationale}\n"
        f"[dim]Alternatives:[/dim] {', '.join(alternatives) if alternatives else 'None listed'}",
        title="📋 Decision Logged",
        border_style="blue"
    ))


@cli.command()
@click.option('--project', '-p', help='Filter by project')
@click.option('--search', '-s', help='Search decisions')
def decisions(project, search):
    """List logged decisions.
    
    \b
    Examples:
        kortex decisions
        kortex decisions -p my-api -s "database"
    """
    table = Table(title="Decisions", box=box.ROUNDED)
    table.add_column("ID", style="dim", no_wrap=True)
    table.add_column("Decision", style="white")
    table.add_column("Project", style="cyan")
    table.add_column("Date", style="dim")
    
    # TODO: Fetch from storage
    table.add_row("DEC-001", "Use PostgreSQL for persistence", "my-api", "2024-01-15")
    table.add_row("DEC-002", "Adopt FastAPI over Flask", "my-api", "2024-01-10")
    
    console.print(table)


# ═══════════════════════════════════════════════════════════════════════════════
# TASK COMMANDS
# ═══════════════════════════════════════════════════════════════════════════════

@cli.command()
@click.argument('title')
@click.option('--deadline', '-d', help='Deadline (YYYY-MM-DD format)')
@click.option('--priority', '-p', type=click.Choice(['P1', 'P2', 'P3']), default='P2',
              help='Priority level')
@click.option('--project', help='Associated project')
def task(title, deadline, priority, project):
    """Create a new task.
    
    \b
    Examples:
        kortex task "Implement auth" -d 2024-01-20 -p P1
        kortex task "Write tests" --project my-api
    """
    priority_colors = {'P1': 'red', 'P2': 'yellow', 'P3': 'blue'}
    color = priority_colors[priority]
    
    console.print(Panel(
        f"[bold]{title}[/bold]\n"
        f"Priority: [{color}]{priority}[/{color}]\n"
        f"Deadline: {deadline or '[dim]None[/dim]'}",
        title="✅ Task Created",
        border_style="green"
    ))


@cli.command()
@click.option('--pending', 'status', flag_value='pending', default=True, help='Show pending tasks (default)')
@click.option('--blocked', 'status', flag_value='blocked', help='Show blocked tasks')
@click.option('--done', 'status', flag_value='done', help='Show completed tasks')
@click.option('--all', 'status', flag_value='all', help='Show all tasks')
@click.option('--project', '-p', help='Filter by project')
def tasks(status, project):
    """List tasks.
    
    \b
    Examples:
        kortex tasks
        kortex tasks --blocked
        kortex tasks --all -p my-api
    """
    table = Table(title="Tasks", box=box.ROUNDED)
    table.add_column("ID", style="dim", no_wrap=True)
    table.add_column("Priority", justify="center")
    table.add_column("Task", style="white")
    table.add_column("Deadline", style="yellow")
    table.add_column("Status")
    
    # TODO: Fetch from storage with filters
    table.add_row("TSK-001", "[red]P1[/red]", "Implement auth middleware", "2024-01-20", "[yellow]pending[/yellow]")
    table.add_row("TSK-002", "[yellow]P2[/yellow]", "Write unit tests", "2024-01-25", "[yellow]pending[/yellow]")
    
    console.print(table)


@cli.command()
@click.argument('task_id')
def done(task_id):
    """Mark a task as complete.
    
    \b
    Example:
        kortex done TSK-001
    """
    console.print(f"[green]✓[/green] Task [bold]{task_id}[/bold] marked as done")


@cli.command()
@click.argument('task_id')
@click.option('--reason', '-r', help='Reason for blocking')
def block(task_id, reason):
    """Mark a task as blocked.
    
    \b
    Example:
        kortex block TSK-001 -r "Waiting for API spec"
    """
    console.print(f"[yellow]⚠[/yellow] Task [bold]{task_id}[/bold] marked as blocked")
    if reason:
        console.print(f"  Reason: {reason}")


# ═══════════════════════════════════════════════════════════════════════════════
# RAG & INTELLIGENCE COMMANDS
# ═══════════════════════════════════════════════════════════════════════════════

@cli.command()
@click.argument('question')
@click.option('--global', 'global_', is_flag=True, help='Search across all projects')
@click.option('--context', '-c', type=int, default=3, help='Number of context chunks')
def ask(question, global_, context):
    """Ask a question about your documents using RAG.
    
    \b
    Examples:
        kortex ask "How does the auth system work?"
        kortex ask "What database do we use?" --global
    """
    with console.status("[bold cyan]Searching knowledge base..."):
        pass  # TODO: RAG implementation
    
    console.print(Panel(
        f"[bold cyan]Q:[/bold cyan] {question}\n\n"
        "[bold green]A:[/bold green] [dim]Based on your documents...[/dim]\n\n"
        "The authentication system uses JWT tokens stored in HTTP-only cookies. "
        "See `auth/middleware.py` for implementation details.",
        title="🧠 Kortex Intelligence",
        border_style="cyan"
    ))


@cli.command()
@click.option('--project', '-p', help='Specific project (defaults to current)')
@click.option('--format', 'fmt', type=click.Choice(['md', 'txt', 'json']), default='md',
              help='Output format')
@click.option('--output', '-o', type=click.Path(), help='Output file path')
def report(project, fmt, output):
    """Generate a status report.
    
    \b
    Examples:
        kortex report
        kortex report -p my-api --format json -o report.json
    """
    console.print(Panel(
        "[bold]Weekly Status Report[/bold]\n"
        "[dim]Generated: just now[/dim]\n\n"
        "📊 [cyan]Summary[/cyan]\n"
        "  • 5 tasks completed\n"
        "  • 3 problems resolved\n"
        "  • 2 decisions logged\n\n"
        "🔴 [red]Blockers[/red]\n"
        "  • Waiting for API specification\n\n"
        "📅 [yellow]Upcoming[/yellow]\n"
        "  • Auth implementation due Jan 20",
        title="📋 Status Report",
        border_style="blue"
    ))


@cli.command()
@click.option('--detailed', '-d', is_flag=True, help='Show detailed brief')
def brief():
    """Morning brief - deadlines, blockers, suggestions.
    
    Get an AI-generated summary of what needs your attention today.
    """
    console.print(Panel(
        "[bold cyan]Good morning! Here's your brief:[/bold cyan]\n\n"
        "🔥 [red bold]Urgent[/red bold]\n"
        "  • [red]P1[/red] API 500 errors still unresolved (2h old)\n\n"
        "📅 [yellow]Today's Deadlines[/yellow]\n"
        "  • TSK-003: Deploy staging environment\n\n"
        "💡 [green]Suggestions[/green]\n"
        "  • Consider running `deploy-staging` workflow\n"
        "  • 3 stale P3 problems could be closed",
        title="☀️ Morning Brief",
        border_style="cyan"
    ))


# ═══════════════════════════════════════════════════════════════════════════════
# UNDO COMMANDS
# ═══════════════════════════════════════════════════════════════════════════════

@cli.group()
def undo():
    """Undo operations - every action is reversible."""
    pass


@undo.command('last')
def undo_last():
    """Undo the last operation.
    
    \b
    Example:
        kortex undo last
    """
    console.print("[yellow]↩[/yellow] Undoing last operation...")
    # TODO: Implement undo logic
    console.print("[green]✓[/green] Successfully undone: [dim]Created task TSK-003[/dim]")


@undo.command('list')
@click.option('--limit', '-n', default=20, help='Number of entries to show')
def undo_list(limit):
    """Show undo stack - recent operations that can be undone.
    
    \b
    Example:
        kortex undo list -n 10
    """
    table = Table(title=f"Undo Stack (last {limit})", box=box.ROUNDED)
    table.add_column("ID", style="dim", no_wrap=True)
    table.add_column("Operation", style="white")
    table.add_column("Target", style="cyan")
    table.add_column("Time", style="dim")
    
    # TODO: Fetch from undo storage
    table.add_row("OP-003", "create", "task:TSK-003", "5m ago")
    table.add_row("OP-002", "resolve", "problem:PRB-001", "1h ago")
    table.add_row("OP-001", "create", "problem:PRB-002", "2h ago")
    
    console.print(table)


@undo.command('do')
@click.argument('operation_id')
def undo_specific(operation_id):
    """Undo a specific operation by ID.
    
    \b
    Example:
        kortex undo do OP-002
    """
    console.print(f"[yellow]↩[/yellow] Undoing operation [bold]{operation_id}[/bold]...")
    # TODO: Implement specific undo
    console.print("[green]✓[/green] Successfully undone")


# ═══════════════════════════════════════════════════════════════════════════════
# DAEMON COMMANDS
# ═══════════════════════════════════════════════════════════════════════════════

@cli.group()
def daemon():
    """Daemon management - background service for Kortex."""
    pass


@daemon.command('start')
@click.option('--port', '-p', default=8420, help='Port to run daemon on')
@click.option('--background', '-b', is_flag=True, help='Run in background')
def daemon_start(port, background):
    """Start the Kortex daemon.
    
    \b
    Examples:
        kortex daemon start
        kortex daemon start -p 9000 -b
    """
    console.print(f"[cyan]🚀 Starting Kortex daemon on port {port}...[/cyan]")
    # TODO: Implement daemon startup
    console.print(f"[green]✓[/green] Daemon running at http://localhost:{port}")


@daemon.command('stop')
def daemon_stop():
    """Stop the Kortex daemon."""
    console.print("[yellow]Stopping Kortex daemon...[/yellow]")
    # TODO: Implement daemon shutdown
    console.print("[green]✓[/green] Daemon stopped")


@daemon.command('status')
def daemon_status():
    """Check daemon status."""
    console.print(Panel(
        "[green]● Running[/green]\n\n"
        "Port: 8420\n"
        "Uptime: 2h 34m\n"
        "Memory: 45MB\n"
        "Active connections: 1",
        title="Daemon Status",
        border_style="green"
    ))


@daemon.command('restart')
def daemon_restart():
    """Restart the Kortex daemon."""
    console.print("[yellow]Restarting Kortex daemon...[/yellow]")
    console.print("[green]✓[/green] Daemon restarted")


# ═══════════════════════════════════════════════════════════════════════════════
# SYSTEM COMMANDS
# ═══════════════════════════════════════════════════════════════════════════════

@cli.command()
@click.option('--json', 'as_json', is_flag=True, help='Output as JSON')
def settings(as_json):
    """View and edit Kortex settings.
    
    Opens interactive settings editor or displays current config.
    """
    console.print(Panel(
        "[bold]Current Settings[/bold]\n\n"
        "[cyan]General[/cyan]\n"
        "  data_dir: ~/.kortex\n"
        "  personality: jarvis\n\n"
        "[cyan]Intelligence[/cyan]\n"
        "  llm_provider: ollama\n"
        "  model: llama3.2\n"
        "  embedding_model: nomic-embed-text\n\n"
        "[cyan]UI[/cyan]\n"
        "  theme: dark\n"
        "  show_hints: true",
        title="⚙️ Settings",
        border_style="blue"
    ))


@cli.command()
@click.option('--project', '-p', help='Filter by project')
@click.option('--action', '-a', help='Filter by action type')
@click.option('--limit', '-n', default=50, help='Number of entries')
@click.option('--since', help='Show entries since date (YYYY-MM-DD)')
def audit(project, action, limit, since):
    """View audit log - complete history of all operations.
    
    \b
    Examples:
        kortex audit
        kortex audit -p my-api -a create -n 20
    """
    table = Table(title=f"Audit Log (last {limit})", box=box.ROUNDED)
    table.add_column("Timestamp", style="dim", no_wrap=True)
    table.add_column("Action", style="magenta")
    table.add_column("Entity", style="cyan")
    table.add_column("Project", style="blue")
    table.add_column("Details", style="dim")
    
    # TODO: Fetch from audit storage
    table.add_row("2024-01-16 10:30", "create", "task:TSK-003", "my-api", "Implement auth")
    table.add_row("2024-01-16 10:15", "resolve", "problem:PRB-001", "my-api", "Fixed null pointer")
    table.add_row("2024-01-16 09:00", "create", "problem:PRB-002", "kortex", "Slow queries")
    
    console.print(table)


@cli.command()
def version():
    """Show Kortex version and system info."""
    console.print(Panel(
        "[bold cyan]KORTEX[/bold cyan] v0.1.0\n\n"
        "[dim]Local Intelligence. Zero Overhead.[/dim]\n\n"
        "Python: 3.11\n"
        "Platform: Windows\n"
        "Data Dir: ~/.kortex",
        title="Version Info",
        border_style="cyan"
    ))


# ═══════════════════════════════════════════════════════════════════════════════
# PERSONALITY COMMANDS
# ═══════════════════════════════════════════════════════════════════════════════

@cli.group()
def personality():
    """AI personality settings - customize how Kortex communicates."""
    pass


@personality.command('list')
def personality_list():
    """List available AI personalities."""
    table = Table(title="Available Personalities", box=box.ROUNDED)
    table.add_column("Name", style="cyan", no_wrap=True)
    table.add_column("Style", style="white")
    table.add_column("Active", justify="center")
    
    table.add_row("jarvis", "Professional, witty, efficient", "[green]●[/green]")
    table.add_row("friday", "Friendly, casual, supportive", "")
    table.add_row("edith", "Formal, precise, technical", "")
    table.add_row("custom", "User-defined personality", "")
    
    console.print(table)


@personality.command('set')
@click.argument('name', type=click.Choice(['jarvis', 'friday', 'edith', 'custom']))
def personality_set(name):
    """Set AI personality for current project.
    
    \b
    Options:
        jarvis - Professional, witty, efficient (default)
        friday - Friendly, casual, supportive  
        edith  - Formal, precise, technical
        custom - Define your own personality
    
    \b
    Example:
        kortex personality set friday
    """
    console.print(f"[green]✓[/green] Personality set to [bold cyan]{name}[/bold cyan]")
    
    personalities = {
        'jarvis': "Professional and efficient with subtle wit",
        'friday': "Friendly and casual, like talking to a colleague",
        'edith': "Formal and precise, focused on technical accuracy",
        'custom': "Your custom-defined personality"
    }
    
    console.print(f"[dim]{personalities[name]}[/dim]")


@personality.command('customize')
@click.option('--tone', help='Communication tone')
@click.option('--verbosity', type=click.Choice(['minimal', 'normal', 'verbose']), default='normal')
def personality_customize(tone, verbosity):
    """Customize the AI personality.
    
    \b
    Example:
        kortex personality customize --tone "friendly but professional" --verbosity minimal
    """
    console.print("[green]✓[/green] Custom personality updated")


# ═══════════════════════════════════════════════════════════════════════════════
# INDEX COMMANDS
# ═══════════════════════════════════════════════════════════════════════════════

@cli.command()
@click.option('--project', '-p', help='Project to index (defaults to current)')
@click.option('--full', is_flag=True, help='Full reindex (slower)')
def index(project, full):
    """Index project documents for RAG search.
    
    \b
    Examples:
        kortex index
        kortex index -p my-api --full
    """
    with console.status("[bold cyan]Indexing documents...") as status:
        # TODO: Implement indexing
        pass
    
    console.print("[green]✓[/green] Indexed 47 documents (152 chunks)")


# ═══════════════════════════════════════════════════════════════════════════════
# ENTRY POINT
# ═══════════════════════════════════════════════════════════════════════════════

if __name__ == '__main__':
    cli()
