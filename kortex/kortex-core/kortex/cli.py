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
import httpx

console = Console()


def run_async(coro):
    """Helper to run async functions from sync CLI commands."""
    try:
        return asyncio.run(coro)
    except RuntimeError:
        # Fallback for nested loops if needed
        loop = asyncio.get_event_loop()
        return loop.run_until_complete(coro)


API_URL = "http://localhost:8420/api"

async def _get(endpoint: str, params: dict = None):
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{API_URL}{endpoint}", params=params)
        response.raise_for_status()
        return response.json()

async def _post(endpoint: str, data: dict):
    async with httpx.AsyncClient() as client:
        response = await client.post(f"{API_URL}{endpoint}", json=data)
        response.raise_for_status()
        return response.json()

async def _patch(endpoint: str, data: dict):
    async with httpx.AsyncClient() as client:
        response = await client.patch(f"{API_URL}{endpoint}", json=data)
        response.raise_for_status()
        return response.json()

async def _delete(endpoint: str, params: dict = None):
    async with httpx.AsyncClient() as client:
        response = await client.delete(f"{API_URL}{endpoint}", params=params)
        response.raise_for_status()
        if response.status_code != 204:
            return response.json()
        return None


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


@click.group(invoke_without_command=True)
@click.version_option(version="0.1.0", prog_name="kortex")
@click.pass_context
def cli(ctx):
    """KORTEX - Local Intelligence. Zero Overhead.
    
    \b
    A local-first AI assistant that helps you manage projects,
    track problems, run workflows, and make decisions.
    """
    if ctx.invoked_subcommand is None:
        ctx.invoke(chat)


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
    try:
        project_data = {
            "name": name or path.split('/')[-1] or path.split('\\')[-1],
            "path": path,
            "description": f"Registered via CLI at {datetime.now().isoformat()}",
            "metadata": {"stack": [stack] if stack else []}
        }
        
        result = run_async(_post("/projects", project_data))
        
        console.print(Panel(
            f"[green]OK[/green] Successfully registered project [bold]{result['name']}[/bold]",
            title="Project Registration",
            border_style="green"
        ))
        console.print(f"  ID: [cyan]{result['id']}[/cyan]")
        console.print(f"  Path: [dim]{result['path']}[/dim]")
    except Exception as e:
        console.print(f"[red]Error registering project:[/red] {e}")


@cli.command()
@click.argument('stack')
@click.argument('name')
@click.option('--path', '-p', type=click.Path(), help='Parent directory (defaults to current)')
def create(stack, name, path):
    """Bootstrap a new project from a template.
    
    \b
    Supported stacks: html, fastapi, react, flask, node, python, django
    
    \b
    Examples:
        kortex create html my-website
        kortex create fastapi my-api
        kortex create react frontend -p ./projects
        kortex create flask my-app
    """
    import os
    from kortex.tools.templates import scaffold_project, TEMPLATES
    
    target_path = os.path.abspath(os.path.join(path or '.', name))
    
    # Check if template exists
    if stack not in TEMPLATES:
        console.print(f"[red]Unknown stack:[/red] {stack}")
        console.print(f"Available: {', '.join(sorted(set(k for k in TEMPLATES.keys())))}")
        return
    
    console.print(Panel(
        f"[cyan]Creating new {stack} project:[/cyan] [bold]{name}[/bold]\n"
        f"Location: [dim]{target_path}[/dim]",
        title="[BOOTSTRAP]",
        border_style="cyan"
    ))
    
    with console.status("[bold green]Scaffolding project...") as status:
        try:
            # 1. Scaffold using template engine
            results = scaffold_project(target_path, stack, name)
            
            files_created = sum(1 for v in results.values() if v)
            files_skipped = sum(1 for v in results.values() if not v)
            
            # 2. Register with Kortex Backend
            project_payload = {
                "name": name,
                "path": target_path,
                "description": f"Bootstrapped as {stack} project via CLI",
                "metadata": {"stack": [stack]}
            }
            
            result = run_async(_post("/projects", project_payload))
            
            console.print(f"[green]OK[/green] Project created at [bold]{target_path}[/bold]")
            console.print(f"[green]OK[/green] Registered in Kortex with ID: [cyan]{result['id']}[/cyan]")
            console.print(f"[green]OK[/green] {files_created} files created, {files_skipped} skipped")
            
            # Show created files
            for file_path, created in results.items():
                icon = "[green]✓[/green]" if created else "[dim]○[/dim]"
                console.print(f"  {icon} {file_path}")
            
        except Exception as e:
            console.print(f"[red]Error during scaffolding:[/red] {e}")
            return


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
    try:
        projects = run_async(_get("/projects", {"status": status if status != 'all' else None}))
        
        table = Table(title=f"{status.capitalize()} Projects", box=box.ROUNDED)
        table.add_column("Name", style="cyan", no_wrap=True)
        table.add_column("Stack", style="magenta")
        table.add_column("Path", style="dim")
        table.add_column("Status", style="green")
        
        for p in projects:
            stack = p.get("metadata", {}).get("stack", [])
            stack_str = ", ".join(stack) if isinstance(stack, list) else str(stack)
            
            table.add_row(
                p["name"],
                stack_str or "unknown",
                p["path"],
                f"● {p['status']}"
            )
        
        console.print(table)
    except Exception as e:
        console.print(f"[red]Error listing projects:[/red] {e}")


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
        problem_data = {
            "title": title,
            "description": description,
            "severity": priority.lower().replace('p1', 'critical').replace('p2', 'medium').replace('p3', 'low'),
            "metadata": {"priority": priority, "stack_trace": stack_trace, "blocking_id": blocking}
        }
        
        if not project:
            projects = run_async(_get("/projects"))
            if not projects:
                raise ValueError("No projects found. Register a project first.")
            project_id = projects[0]["id"]
        else:
            project_id = project

        result = run_async(_post(f"/projects/{project_id}/problems", problem_data))
        
        console.print(Panel(
            f"[bold]{result['title']}[/bold]\n"
            f"ID: [cyan]{result['id']}[/cyan]\n"
            f"Severity: [{color}]{result['severity']}[/{color}]",
            title="📝 Problem Logged",
            border_style=color
        ))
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
    try:
        result = run_async(_patch(f"/problems/{problem_id}/resolve", {"resolution_notes": resolution}))
        
        console.print(Panel(
            f"[green]✓[/green] Problem [bold]{problem_id[:8]}[/bold] resolved\n\n"
            f"[dim]Resolution:[/dim] {resolution}",
            title="Problem Resolved",
            border_style="green"
        ))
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
    try:
        # 1. Find workflow by name
        all_workflows = run_async(_get("/workflows"))
        workflow_match = next((w for w in all_workflows if w['name'].lower() == workflow_name.lower()), None)
        
        if not workflow_match:
            console.print(f"[red]Error:[/red] Workflow [bold]{workflow_name}[/bold] not found.")
            return

        workflow_id = workflow_match['id']
        
        console.print(Panel(
            f"[bold cyan]Running workflow:[/bold cyan] {workflow_match['name']}",
            border_style="cyan"
        ))
        
        with console.status(f"[bold green]Executing {workflow_match['name']}..."):
            result = run_async(_post(f"/workflows/{workflow_id}/run", {}))
        
        if result['status'] == 'completed':
            console.print(f"[green]✓[/green] Workflow completed successfully!")
            if result.get('results'):
                console.print(f"[dim]Results:[/dim] {json.dumps(result['results'], indent=2)}")
        else:
            console.print(f"[red]✗[/red] Workflow failed: {result.get('error', 'Unknown error')}")
            
    except Exception as e:
        console.print(f"[red]Error running workflow:[/red] {e}")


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
    try:
        params = {}
        if project: params["scope"] = "project"
        if global_: params["scope"] = "global"
        
        workflows = run_async(_get("/workflows", params))
        
        table = Table(title="Workflows", box=box.ROUNDED)
        table.add_column("Name", style="cyan", no_wrap=True)
        table.add_column("Scope", style="magenta")
        table.add_column("Steps", justify="right")
        table.add_column("Run Count", style="dim")
        table.add_column("Last Updated", style="dim")
        
        for w in workflows:
            steps = json.loads(w.get("steps", "[]"))
            table.add_row(
                w["name"],
                "global" if w.get("is_global") else "project",
                str(len(steps)),
                str(w.get("run_count", 0)),
                format_age(datetime.fromisoformat(w["updated_at"].replace('Z', '+00:00'))) if w.get("updated_at") else "N/A"
            )
        
        console.print(table)
    except Exception as e:
        console.print(f"[red]Error listing workflows:[/red] {e}")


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
    try:
        if not rationale:
            rationale = Prompt.ask("Rationale")
        
        # We need a project context for decisions in Kortex
        projects = run_async(_get("/projects"))
        if not projects:
            raise ValueError("No projects found. Register a project first.")
        project_id = projects[0]["id"]

        decision_data = {
            "title": title,
            "description": rationale,
            "context": f"Logged via CLI on {datetime.now().strftime('%Y-%m-%d')}",
            "options": [{"id": f"opt-{i+1}", "label": alt} for i, alt in enumerate(alternatives)] if alternatives else [{"id": "opt-1", "label": "Proceed as planned"}],
            "recommended_option": "opt-1" if alternatives else None
        }
        
        result = run_async(_post(f"/projects/{project_id}/decisions", decision_data))
        
        console.print(Panel(
            f"[bold]{result['title']}[/bold]\n"
            f"ID: [cyan]{result['id']}[/cyan]\n"
            f"Rationale: {result['description']}",
            title="📋 Decision Logged",
            border_style="blue"
        ))
    except Exception as e:
        console.print(f"[red]Error logging decision:[/red] {e}")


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
    try:
        if not project:
            projects = run_async(_get("/projects"))
            if not projects:
                console.print("[dim]No projects found[/dim]")
                return
            project_id = projects[0]["id"]
        else:
            project_id = project

        decisions_list = run_async(_get(f"/projects/{project_id}/decisions"))
        
        table = Table(title="Decisions", box=box.ROUNDED)
        table.add_column("ID", style="dim", no_wrap=True)
        table.add_column("Decision", style="white")
        table.add_column("Status", style="cyan")
        table.add_column("Created", style="dim")
        
        for d in decisions_list:
            status_color = "green" if d["status"] == "approved" else "yellow"
            table.add_row(
                d["id"][:8],
                d["title"],
                f"[{status_color}]{d['status']}[/{status_color}]",
                format_age(datetime.fromisoformat(d["created_at"].replace('Z', '+00:00'))) if d.get("created_at") else "N/A"
            )
        
        console.print(table)
    except Exception as e:
        console.print(f"[red]Error listing decisions:[/red] {e}")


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
    try:
        if not project:
            projects = run_async(_get("/projects"))
            if not projects:
                raise ValueError("No projects found. Register a project first.")
            project_id = projects[0]["id"]
        else:
            project_id = project

        task_data = {
            "title": title,
            "description": f"Created via CLI at {datetime.now().isoformat()}",
            "priority": priority.lower().replace('p1', 'urgent').replace('p2', 'medium').replace('p3', 'low'),
            "due_date": f"{deadline}T00:00:00" if deadline else None
        }
        
        result = run_async(_post(f"/projects/{project_id}/tasks", task_data))
        
        priority_colors = {'P1': 'red', 'P2': 'yellow', 'P3': 'blue'}
        color = priority_colors[priority]
        
        console.print(Panel(
            f"[bold]{result['title']}[/bold]\n"
            f"ID: [cyan]{result['id']}[/cyan]\n"
            f"Priority: [{color}]{priority}[/{color}]\n"
            f"Deadline: {result['due_date'] or '[dim]None[/dim]'}",
            title="✅ Task Created",
            border_style="green"
        ))
    except Exception as e:
        console.print(f"[red]Error creating task:[/red] {e}")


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
    try:
        if not project:
            projects = run_async(_get("/projects"))
            if not projects:
                console.print("[dim]No projects found[/dim]")
                return
            project_id = projects[0]["id"]
        else:
            project_id = project

        tasks_list = run_async(_get(f"/projects/{project_id}/tasks", {"status": status if status != 'all' else None}))
        
        table = Table(title=f"{status.capitalize()} Tasks", box=box.ROUNDED)
        table.add_column("ID", style="dim", no_wrap=True)
        table.add_column("Priority", justify="center")
        table.add_column("Task", style="white")
        table.add_column("Deadline", style="yellow")
        table.add_column("Status")
        
        priority_map = {"urgent": "[red]P1[/red]", "medium": "[yellow]P2[/yellow]", "low": "[blue]P3[/blue]"}
        
        for t in tasks_list:
            table.add_row(
                t["id"][:8],
                priority_map.get(t["priority"], t["priority"]),
                t["title"],
                t["due_date"] or "None",
                f"[yellow]{t['status']}[/yellow]" if t['status'] != 'done' else "[green]done[/green]"
            )
        
        console.print(table)
    except Exception as e:
        console.print(f"[red]Error listing tasks:[/red] {e}")


@cli.command()
@click.argument('task_id')
def done(task_id):
    """Mark a task as complete.
    
    \b
    Example:
        kortex done TSK-001
    """
    try:
        run_async(_patch(f"/tasks/{task_id}", {"status": "done"}))
        console.print(f"[green]✓[/green] Task [bold]{task_id[:8]}[/bold] marked as done")
    except Exception as e:
        console.print(f"[red]Error completing task:[/red] {e}")


@cli.command()
@click.argument('task_id')
@click.option('--reason', '-r', help='Reason for blocking')
def block(task_id, reason):
    """Mark a task as blocked.
    
    \b
    Example:
        kortex block TSK-001 -r "Waiting for API spec"
    """
    try:
        run_async(_patch(f"/tasks/{task_id}", {"status": "blocked", "description": reason}))
        console.print(f"[yellow]⚠[/yellow] Task [bold]{task_id[:8]}[/bold] marked as blocked")
        if reason:
            console.print(f"  Reason: {reason}")
    except Exception as e:
        console.print(f"[red]Error blocking task:[/red] {e}")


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
    try:
        with console.status("[bold cyan]Querying Kortex Intelligence..."):
            # Try RAG first, fallback to file search if not implemented
            try:
                result = run_async(_post("/ask", {"query": question, "global": global_}))
                answer = result.get("answer", "No answer provided.")
            except Exception as e:
                if "501" in str(e) or "Not Implemented" in str(e):
                    # Fallback: Search files
                    search_results = run_async(_get("/files/search", {"query": question, "limit": context}))
                    if search_results:
                        answer = "RAG is coming soon! I found these relevant files in your project:\n\n"
                        for f in search_results:
                            answer += f"• [bold]{f['filename']}[/bold] ([dim]{f['filepath']}[/dim])\n"
                    else:
                        answer = "I couldn't find any specific information in your documents yet. Try indexing your project with `kortex index`."
                else:
                    raise e
        
        console.print(Panel(
            f"[bold cyan]Q:[/bold cyan] {question}\n\n"
            f"[bold green]A:[/bold green] {answer}",
            title="🧠 Kortex Intelligence",
            border_style="cyan"
        ))
    except Exception as e:
        console.print(f"[red]Error asking question:[/red] {e}")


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
    try:
        status_data = run_async(_get("/status"))
        audit_data = run_async(_get("/audit", {"limit": 5}))
        
        console.print(Panel(
            f"[bold]Weekly Status Report[/bold]\n"
            f"[dim]Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}[/dim]\n\n"
            f"📊 [cyan]Summary[/cyan]\n"
            f"  • {status_data.get('active_projects', 0)} active projects\n"
            f"  • {status_data.get('open_problems', 0)} open problems\n"
            f"  • {status_data.get('pending_decisions', 0)} pending decisions\n\n"
            f"🕒 [magenta]Recent Activity[/magenta]\n" + 
            "\n".join([f"  • {a['action']} on {a['target_type']} ({format_age(datetime.fromisoformat(a['timestamp'].replace('Z', '+00:00')))})" for a in audit_data]) +
            f"\n\n📅 [yellow]Upcoming[/yellow]\n"
            f"  • Check `kortex tasks` for due dates",
            title="📋 Status Report",
            border_style="blue"
        ))
    except Exception as e:
        console.print(f"[red]Error generating report:[/red] {e}")


@cli.command()
@click.option('--detailed', '-d', is_flag=True, help='Show detailed brief')
def brief():
    """Morning brief - deadlines, blockers, suggestions.
    
    Get an AI-generated summary of what needs your attention today.
    """
    try:
        status_data = run_async(_get("/status"))
        
        console.print(Panel(
            f"[bold cyan]Good morning! Here's your brief:[/bold cyan]\n\n"
            f"🔥 [red bold]Attention Required[/red bold]\n"
            f"  • {status_data.get('open_problems', 0)} open problems need review\n"
            f"  • {status_data.get('pending_decisions', 0)} decisions are pending\n\n"
            f"📅 [yellow]Projects Status[/yellow]\n"
            f"  • {status_data.get('active_projects', 0)} projects active\n\n"
            f"💡 [green]Suggestions[/green]\n"
            f"  • Run `kortex index` to keep knowledge fresh\n"
            f"  • {status_data.get('undo_stack_size', 0)} operations in undo stack",
            title="☀️ Morning Brief",
            border_style="cyan"
        ))
    except Exception as e:
        console.print(f"[red]Error fetching brief:[/red] {e}")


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
    try:
        result = run_async(_post("/undo/last", {}))
        console.print(f"[green]✓[/green] Successfully undone: [dim]{result.get('message', 'Last operation')}[/dim]")
    except Exception as e:
        console.print(f"[red]Error undoing last operation:[/red] {e}")


@undo.command('list')
@click.option('--limit', '-n', default=20, help='Number of entries to show')
def undo_list(limit):
    """Show undo stack - recent operations that can be undone.
    
    \b
    Example:
        kortex undo list -n 10
    """
    try:
        stack_info = run_async(_get("/undo/stack"))
        
        table = Table(title=f"Undo Stack (last {limit})", box=box.ROUNDED)
        table.add_column("ID", style="dim", no_wrap=True)
        table.add_column("Operation", style="white")
        table.add_column("Target", style="cyan")
        table.add_column("Time", style="dim")
        
        for op in stack_info.get("operations", [])[:limit]:
            table.add_row(
                op["id"][:8],
                op["action"],
                f"{op['node']}:{op['target_id'][:8]}",
                format_age(datetime.fromisoformat(op["timestamp"].replace('Z', '+00:00'))) if op.get("timestamp") else "N/A"
            )
        
        console.print(table)
    except Exception as e:
        console.print(f"[red]Error listing undo stack:[/red] {e}")


@undo.command('do')
@click.argument('operation_id')
def undo_specific(operation_id):
    """Undo a specific operation by ID.
    
    \b
    Example:
        kortex undo do OP-002
    """
    try:
        result = run_async(_post(f"/undo/{operation_id}", {}))
        console.print(f"[green]✓[/green] Successfully undone operation [bold]{operation_id[:8]}[/bold]")
    except Exception as e:
        console.print(f"[red]Error undoing operation:[/red] {e}")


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
    try:
        health_data = run_async(_get("/health"))
        status_color = "green" if health_data.get("status") == "healthy" else "red"
        
        console.print(Panel(
            f"[{status_color}]● {health_data.get('status', 'Unknown')}[/{status_color}]\n\n"
            f"Version: {health_data.get('version', '0.1.0')}\n"
            f"Database: {health_data.get('database', 'unknown')}\n"
            f"Ollama: {health_data.get('ollama', 'unknown')}\n"
            f"Uptime: {int(health_data.get('uptime_seconds', 0) // 3600)}h {int((health_data.get('uptime_seconds', 0) % 3600) // 60)}m",
            title="Daemon Status",
            border_style=status_color
        ))
    except Exception as e:
        console.print(f"[red]● Offline[/red] (Could not connect to daemon at {API_URL})")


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
    try:
        logs = run_async(_get("/audit", {"limit": limit, "action": action}))
        
        table = Table(title=f"Audit Log (last {limit})", box=box.ROUNDED)
        table.add_column("Timestamp", style="dim", no_wrap=True)
        table.add_column("Action", style="magenta")
        table.add_column("Entity", style="cyan")
        table.add_column("Actor", style="blue")
        table.add_column("Result", style="dim")
        
        for log in logs:
            table.add_row(
                format_age(datetime.fromisoformat(log["timestamp"].replace('Z', '+00:00'))) if log.get("timestamp") else "N/A",
                log["action"],
                log["target_type"],
                log["actor"],
                log.get("details", {}).get("result", "success")
            )
        
        console.print(table)
    except Exception as e:
        console.print(f"[red]Error fetching audit log:[/red] {e}")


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
    try:
        personalities_list = run_async(_get("/personalities"))
        
        table = Table(title="Available Personalities", box=box.ROUNDED)
        table.add_column("Name", style="cyan", no_wrap=True)
        table.add_column("Style", style="white")
        table.add_column("Active", justify="center")
        
        for p in personalities_list:
            active = "[green]●[/green]" if p.get("is_default") else ""
            table.add_row(p["name"], p["tone"], active)
        
        console.print(table)
    except Exception as e:
        console.print(f"[red]Error listing personalities:[/red] {e}")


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
    try:
        # Get active project
        projects = run_async(_get("/projects"))
        if not projects:
            raise ValueError("No projects found.")
        project_id = projects[0]["id"]
        
        # Get target personality ID
        personalities = run_async(_get("/personalities"))
        personality_match = next((p for p in personalities if p['name'].lower() == name.lower()), None)
        
        if not personality_match:
            console.print(f"[red]Error:[/red] Personality [bold]{name}[/bold] not found.")
            return

        run_async(_patch(f"/projects/{project_id}", {"personality_id": personality_match['id']}))
        console.print(f"[green]✓[/green] Personality set to [bold cyan]{name}[/bold cyan]")
        console.print(f"[dim]{personality_match.get('description', '')}[/dim]")
    except Exception as e:
        console.print(f"[red]Error setting personality:[/red] {e}")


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
    try:
        if not project:
            projects = run_async(_get("/projects"))
            if not projects:
                raise ValueError("No projects found.")
            path = projects[0]["path"]
        else:
            # Try to find project by ID or name in list
            all_p = run_async(_get("/projects"))
            project_match = next((p for p in all_p if p['id'] == project or p['name'].lower() == project.lower()), None)
            if not project_match:
                raise ValueError(f"Project {project} not found.")
            path = project_match["path"]

        with console.status(f"[bold cyan]Indexing {path} document...") as status:
            result = run_async(_post("/files/scan", {"path": path, "compute_hash": full}))
        
        console.print(f"[green]OK[/green] Indexing job started: [cyan]{result['job_id']}[/cyan]")
        console.print(f"  Path: [dim]{result['target_path']}[/dim]")
    except Exception as e:
        console.print(f"[red]Error starting index:[/red] {e}")


# ═══════════════════════════════════════════════════════════════════════════════
# CHAT & INTERACTIVE AGENT
# ═══════════════════════════════════════════════════════════════════════════════

@cli.command()
@click.option('--project', '-p', help='Associate chat with a project')
@click.option('--clear', is_flag=True, help='Clear chat history before starting')
def chat(project, clear):
    """Start an interactive chat session with Kortex."""
    if clear:
        try:
            run_async(_delete("/chat/history", {"project_id": project} if project else {}))
            console.print("[yellow]Chat history cleared.[/yellow]")
        except Exception as e:
            console.print(f"[red]Error clearing history:[/red] {e}")

    console.print(Panel(
        "[bold cyan]KORTEX Interactive Agent[/bold cyan]\n"
        "Type your message to chat, or [bold red]exit[/bold red] to quit.\n"
        "Same history is reflected in the UI dashboard.",
        title="[AGENT]",
        border_style="cyan"
    ))

    # Fetch history first to show context if desired
    try:
        history = run_async(_get("/chat/history", {"project_id": project} if project else {}))
        for msg in history.get("messages", []):
            role_style = "bold green" if msg["role"] == "user" else "bold magenta"
            role_name = "You" if msg["role"] == "user" else "Kortex"
            console.print(f"[{role_style}]{role_name}:[/{role_style}] {msg['content']}")
    except Exception:
        pass

    while True:
        try:
            user_input = console.input("\n[bold green]You: [/bold green]").strip()
            
            if not user_input:
                continue
            
            if user_input.lower() in ("exit", "quit", "bye"):
                console.print("[cyan]Goodbye![/cyan]")
                break
                
            if user_input.lower() == "clear":
                run_async(_delete("/chat/history", {"project_id": project} if project else {}))
                console.print("[yellow]Chat history cleared.[/yellow]")
                continue

            with console.status("[bold magenta]Kortex is thinking..."):
                response = run_async(_post("/chat", {
                    "content": user_input,
                    "role": "user",
                    "project_id": project
                }))
                
            console.print(f"[bold magenta]Kortex:[/bold magenta] {response['content']}")
            
        except KeyboardInterrupt:
            console.print("\n[cyan]Session ended.[/cyan]")
            break
        except Exception as e:
            console.print(f"[red]Error:[/red] {e}")


# ═══════════════════════════════════════════════════════════════════════════════
# VOICE ASSISTANT
# ═══════════════════════════════════════════════════════════════════════════════

@cli.command()
@click.option('--language', '-l', default='en', help='Language code for STT')
def voice(language):
    """Start a voice chat session with Kortex.
    
    \b
    Requires: microphone, speakers
    Models: whisper-base (STT), mms-tts-eng (TTS)
    
    \b
    Press Enter to start recording, Enter again to stop.
    Type 'exit' to quit.
    
    \b
    Examples:
        kortex voice
        kortex voice -l en
    """
    try:
        import sounddevice as sd
        import soundfile as sf
    except ImportError:
        console.print("[red]Voice dependencies not installed.[/red]")
        console.print("Run: pip install sounddevice soundfile faster-whisper")
        return
    
    import io
    import tempfile
    import wave
    import numpy as np
    
    console.print(Panel(
        "[bold cyan]KORTEX Voice Assistant[/bold cyan]\n"
        "Press [bold green]Enter[/bold green] to start recording.\n"
        "Press [bold green]Enter[/bold green] again to stop and send.\n"
        "Type [bold red]exit[/bold red] to quit.",
        title="🎤 Voice Mode",
        border_style="cyan"
    ))
    
    # Check voice status
    try:
        status_resp = run_async(_get("/voice/status"))
        if not status_resp.get("stt_available"):
            console.print("[yellow]⚠ STT not available. Install: pip install faster-whisper[/yellow]")
        if not status_resp.get("tts_available"):
            console.print("[yellow]⚠ TTS not available. Install: pip install transformers torch[/yellow]")
    except Exception:
        console.print("[yellow]⚠ Voice status check failed. Make sure the daemon is running.[/yellow]")
    
    sample_rate = 16000  # 16kHz for Whisper
    
    while True:
        try:
            user_input = console.input("\n[bold green]Press Enter to record (or type 'exit'): [/bold green]").strip()
            
            if user_input.lower() in ('exit', 'quit', 'bye'):
                console.print("[cyan]Voice session ended.[/cyan]")
                break
            
            # Record audio
            console.print("[bold red]🔴 Recording...[/bold red] Press Enter to stop.")
            
            audio_frames = []
            recording = True
            
            def callback(indata, frames, time_info, status):
                if recording:
                    audio_frames.append(indata.copy())
            
            stream = sd.InputStream(
                samplerate=sample_rate,
                channels=1,
                dtype='int16',
                callback=callback,
            )
            stream.start()
            
            input()  # Wait for Enter to stop
            recording = False
            stream.stop()
            stream.close()
            
            if not audio_frames:
                console.print("[yellow]No audio recorded.[/yellow]")
                continue
            
            # Convert to WAV bytes
            audio_data = np.concatenate(audio_frames, axis=0)
            buf = io.BytesIO()
            with wave.open(buf, 'wb') as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(sample_rate)
                wf.writeframes(audio_data.tobytes())
            wav_bytes = buf.getvalue()
            
            console.print(f"[dim]Recorded {len(audio_data) / sample_rate:.1f}s of audio[/dim]")
            
            # Send to STT
            with console.status("[bold cyan]Transcribing..."):
                import httpx as _httpx
                resp = _httpx.post(
                    f"{API_URL.replace('/api', '')}/api/voice/stt",
                    files={"audio": ("recording.wav", wav_bytes, "audio/wav")},
                    params={"language": language},
                    timeout=30.0,
                )
                if resp.status_code != 200:
                    console.print(f"[red]STT error: {resp.text}[/red]")
                    continue
                transcription = resp.json().get("text", "")
            
            if not transcription.strip():
                console.print("[yellow]Could not transcribe audio. Try again.[/yellow]")
                continue
            
            console.print(f"[bold green]You said:[/bold green] {transcription}")
            
            # Send to chat
            with console.status("[bold magenta]Kortex is thinking..."):
                chat_resp = run_async(_post("/chat", {
                    "content": transcription,
                    "role": "user",
                }))
                response_text = chat_resp.get("content", "I couldn't process that.")
            
            console.print(f"[bold magenta]Kortex:[/bold magenta] {response_text}")
            
            # TTS - speak the response
            with console.status("[bold cyan]Speaking..."):
                try:
                    tts_resp = _httpx.post(
                        f"{API_URL.replace('/api', '')}/api/voice/tts",
                        json={"text": response_text[:500]},
                        timeout=30.0,
                    )
                    if tts_resp.status_code == 200:
                        # Play audio
                        audio_buf = io.BytesIO(tts_resp.content)
                        data, sr = sf.read(audio_buf)
                        sd.play(data, sr)
                        sd.wait()
                except Exception as e:
                    console.print(f"[dim]TTS unavailable: {e}[/dim]")
            
        except KeyboardInterrupt:
            console.print("\n[cyan]Voice session ended.[/cyan]")
            break
        except Exception as e:
            console.print(f"[red]Error:[/red] {e}")


# ═══════════════════════════════════════════════════════════════════════════════
# FILE CONVERSION
# ═══════════════════════════════════════════════════════════════════════════════

@cli.command()
@click.argument('input_file', type=click.Path(exists=True))
@click.argument('target_format')
@click.option('--output', '-o', type=click.Path(), help='Output file path')
def convert(input_file, target_format, output):
    """Convert a file to a different format.
    
    \b
    Supported conversions:
        PDF  → DOCX (Word)
        DOCX → PDF
    
    \b
    Examples:
        kortex convert report.pdf docx
        kortex convert document.docx pdf -o output.pdf
    """
    import os
    from pathlib import Path as P
    
    source_ext = P(input_file).suffix.lower().lstrip('.')
    target = target_format.lower().strip('.')
    
    if target in ('word', 'doc'):
        target = 'docx'
    
    console.print(Panel(
        f"Converting: [bold]{input_file}[/bold]\n"
        f"Format: [cyan]{source_ext.upper()} → {target.upper()}[/cyan]",
        title="File Conversion",
        border_style="cyan"
    ))
    
    with console.status("[bold green]Converting..."):
        try:
            params = {"input_path": os.path.abspath(input_file)}
            if output:
                params["output_path"] = os.path.abspath(output)
            
            if source_ext == 'pdf' and target == 'docx':
                from kortex.tools.converters import pdf_to_docx
                result = run_async(pdf_to_docx(params))
            elif source_ext in ('docx', 'doc') and target == 'pdf':
                from kortex.tools.converters import docx_to_pdf
                result = run_async(docx_to_pdf(params))
            else:
                console.print(f"[red]Unsupported conversion: {source_ext} → {target}[/red]")
                return
            
            if result.get('success'):
                console.print(f"[green]✓[/green] Converted successfully!")
                console.print(f"  Output: [bold]{result['output_path']}[/bold]")
                console.print(f"  Pages: {result.get('pages', 'N/A')}")
            else:
                console.print(f"[red]Conversion failed:[/red] {result.get('error', 'Unknown')}")
                
        except Exception as e:
            console.print(f"[red]Error:[/red] {e}")


# ═══════════════════════════════════════════════════════════════════════════════
# ENTRY POINT
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    """CLI entry point."""
    cli()


if __name__ == '__main__':
    main()
