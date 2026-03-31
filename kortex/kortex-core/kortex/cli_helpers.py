"""
KORTEX CLI Helpers - Rich formatting utilities for beautiful terminal output.

This module provides reusable UI components for the Kortex CLI.
"""

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt, Confirm
from rich.tree import Tree
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.syntax import Syntax
from rich.markdown import Markdown
from rich import box
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from enum import Enum

console = Console()


# ═══════════════════════════════════════════════════════════════════════════════
# DATA CLASSES
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class Project:
    """Project data structure."""
    id: str
    name: str
    path: str
    stack: str
    status: str = "active"
    problems_count: int = 0
    tasks_count: int = 0


@dataclass
class Problem:
    """Problem data structure."""
    id: str
    title: str
    priority: str  # P1, P2, P3
    project: str
    description: Optional[str] = None
    status: str = "open"
    created_at: str = ""
    resolved_at: Optional[str] = None
    resolution: Optional[str] = None


@dataclass
class WorkflowStep:
    """Workflow step data structure."""
    order: int
    command: str
    description: str
    requires_permission: bool = False
    status: str = "pending"  # pending, running, done, failed, skipped


class Priority(Enum):
    """Priority levels with colors."""
    P1 = ("P1", "red", "🔴")
    P2 = ("P2", "yellow", "🟡")
    P3 = ("P3", "blue", "🔵")
    
    @property
    def label(self) -> str:
        return self.value[0]
    
    @property
    def color(self) -> str:
        return self.value[1]
    
    @property
    def icon(self) -> str:
        return self.value[2]


# ═══════════════════════════════════════════════════════════════════════════════
# PROJECT DISPLAY
# ═══════════════════════════════════════════════════════════════════════════════

def project_card(project: Project) -> Panel:
    """
    Display a project info card with rich formatting.
    
    Args:
        project: Project data to display
        
    Returns:
        Rich Panel containing formatted project info
    """
    status_color = "green" if project.status == "active" else "dim"
    status_icon = "●" if project.status == "active" else "○"
    
    content = (
        f"[bold cyan]{project.name}[/bold cyan]\n"
        f"[dim]{project.path}[/dim]\n\n"
        f"Stack: [magenta]{project.stack}[/magenta]\n"
        f"Status: [{status_color}]{status_icon} {project.status}[/{status_color}]\n\n"
        f"📋 [yellow]{project.tasks_count}[/yellow] tasks\n"
        f"🔴 [red]{project.problems_count}[/red] open problems"
    )
    
    return Panel(
        content,
        title=f"📁 Project: {project.id}",
        border_style="cyan",
        box=box.ROUNDED
    )


def projects_table(projects: List[Project]) -> Table:
    """
    Display multiple projects in a table format.
    
    Args:
        projects: List of projects to display
        
    Returns:
        Rich Table containing formatted projects
    """
    table = Table(
        title="Registered Projects",
        box=box.ROUNDED,
        header_style="bold cyan"
    )
    
    table.add_column("Name", style="cyan", no_wrap=True)
    table.add_column("Stack", style="magenta")
    table.add_column("Path", style="dim")
    table.add_column("Tasks", justify="right", style="yellow")
    table.add_column("Problems", justify="right", style="red")
    table.add_column("Status", justify="center")
    
    for p in projects:
        status_display = (
            "[green]● active[/green]" if p.status == "active"
            else "[dim]○ archived[/dim]"
        )
        table.add_row(
            p.name,
            p.stack,
            p.path,
            str(p.tasks_count),
            str(p.problems_count),
            status_display
        )
    
    return table


# ═══════════════════════════════════════════════════════════════════════════════
# PROBLEMS DISPLAY
# ═══════════════════════════════════════════════════════════════════════════════

def problems_table(
    problems: List[Problem],
    title: str = "Problems",
    show_project: bool = True
) -> Table:
    """
    Display problems in a formatted table.
    
    Args:
        problems: List of problems to display
        title: Table title
        show_project: Whether to show project column
        
    Returns:
        Rich Table containing formatted problems
    """
    table = Table(
        title=title,
        box=box.ROUNDED,
        header_style="bold white"
    )
    
    table.add_column("ID", style="dim", no_wrap=True, width=10)
    table.add_column("Pri", justify="center", width=4)
    table.add_column("Title", style="white", min_width=30)
    
    if show_project:
        table.add_column("Project", style="cyan", width=15)
    
    table.add_column("Status", justify="center", width=10)
    table.add_column("Age", style="dim", width=8)
    
    for problem in problems:
        priority_display = format_priority(problem.priority)
        status_display = format_problem_status(problem.status)
        
        row = [
            problem.id,
            priority_display,
            problem.title,
        ]
        
        if show_project:
            row.append(problem.project)
        
        row.extend([status_display, problem.created_at])
        table.add_row(*row)
    
    return table


def problem_detail(problem: Problem) -> Panel:
    """
    Display detailed problem information.
    
    Args:
        problem: Problem to display
        
    Returns:
        Rich Panel with problem details
    """
    priority = Priority[problem.priority]
    
    content = (
        f"[bold]{problem.title}[/bold]\n\n"
        f"Priority: [{priority.color}]{priority.icon} {priority.label}[/{priority.color}]\n"
        f"Status: {format_problem_status(problem.status)}\n"
        f"Project: [cyan]{problem.project}[/cyan]\n"
        f"Created: [dim]{problem.created_at}[/dim]\n"
    )
    
    if problem.description:
        content += f"\n[bold]Description:[/bold]\n{problem.description}\n"
    
    if problem.resolution:
        content += f"\n[bold green]Resolution:[/bold green]\n{problem.resolution}\n"
        content += f"Resolved: [dim]{problem.resolved_at}[/dim]"
    
    return Panel(
        content,
        title=f"Problem: {problem.id}",
        border_style=priority.color,
        box=box.ROUNDED
    )


def format_priority(priority: str) -> str:
    """Format priority with color."""
    colors = {'P1': 'red', 'P2': 'yellow', 'P3': 'blue'}
    color = colors.get(priority, 'white')
    return f"[{color}]{priority}[/{color}]"


def format_problem_status(status: str) -> str:
    """Format problem status with color."""
    status_map = {
        'open': '[yellow]● open[/yellow]',
        'resolved': '[green]✓ resolved[/green]',
        'wontfix': '[dim]○ wontfix[/dim]',
    }
    return status_map.get(status, status)


# ═══════════════════════════════════════════════════════════════════════════════
# WORKFLOW DISPLAY
# ═══════════════════════════════════════════════════════════════════════════════

def workflow_steps(
    steps: List[WorkflowStep],
    workflow_name: str,
    current_step: int = -1
) -> Panel:
    """
    Display workflow steps with progress indicators.
    
    Args:
        steps: List of workflow steps
        workflow_name: Name of the workflow
        current_step: Index of currently executing step (-1 if not running)
        
    Returns:
        Rich Panel containing workflow visualization
    """
    tree = Tree(f"[bold cyan]📋 {workflow_name}[/bold cyan]")
    
    for i, step in enumerate(steps):
        # Determine step icon and style based on status
        if step.status == "done":
            icon = "[green]✓[/green]"
            style = "dim"
        elif step.status == "failed":
            icon = "[red]✗[/red]"
            style = "red"
        elif step.status == "running" or i == current_step:
            icon = "[yellow]►[/yellow]"
            style = "yellow bold"
        elif step.status == "skipped":
            icon = "[dim]○[/dim]"
            style = "dim"
        else:
            icon = "[dim]○[/dim]"
            style = "white"
        
        # Add permission indicator
        perm_indicator = " [magenta]🔐[/magenta]" if step.requires_permission else ""
        
        step_text = f"{icon} [{style}]{step.order}. {step.description}[/{style}]{perm_indicator}"
        subtree = tree.add(step_text)
        
        # Show command in dim style
        subtree.add(f"[dim]$ {step.command}[/dim]")
    
    return Panel(
        tree,
        title="Workflow Steps",
        border_style="cyan",
        box=box.ROUNDED
    )


def workflow_progress(
    workflow_name: str,
    total_steps: int,
    completed_steps: int,
    current_step_name: str
) -> None:
    """
    Display workflow progress bar.
    
    Args:
        workflow_name: Name of the workflow
        total_steps: Total number of steps
        completed_steps: Number of completed steps
        current_step_name: Name of current step being executed
    """
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
    ) as progress:
        task = progress.add_task(
            f"[cyan]{workflow_name}[/cyan]: {current_step_name}",
            total=total_steps
        )
        progress.update(task, completed=completed_steps)


# ═══════════════════════════════════════════════════════════════════════════════
# PERMISSION PROMPTS
# ═══════════════════════════════════════════════════════════════════════════════

def permission_prompt(
    action: str,
    command: str,
    context: Optional[str] = None,
    risk_level: str = "normal"
) -> bool:
    """
    Interactive permission approval prompt.
    
    Args:
        action: Description of the action to be performed
        command: The actual command that will be executed
        context: Additional context about why this is needed
        risk_level: Risk level ("low", "normal", "high", "critical")
        
    Returns:
        True if user approves, False otherwise
    """
    risk_colors = {
        "low": "green",
        "normal": "yellow",
        "high": "red",
        "critical": "red bold"
    }
    risk_color = risk_colors.get(risk_level, "yellow")
    
    content = (
        f"[bold]{action}[/bold]\n\n"
        f"Command: [cyan]{command}[/cyan]\n"
    )
    
    if context:
        content += f"\n[dim]Context: {context}[/dim]\n"
    
    content += f"\nRisk: [{risk_color}]{risk_level.upper()}[/{risk_color}]"
    
    console.print(Panel(
        content,
        title="🔐 Permission Required",
        border_style=risk_color,
        box=box.ROUNDED
    ))
    
    return Confirm.ask("Approve this action?", default=False)


def permission_prompt_batch(
    actions: List[Dict[str, Any]],
    workflow_name: str
) -> List[bool]:
    """
    Batch permission approval for multiple actions.
    
    Args:
        actions: List of action dicts with 'action', 'command', 'risk_level'
        workflow_name: Name of the workflow requesting permissions
        
    Returns:
        List of boolean approvals for each action
    """
    console.print(Panel(
        f"[bold]Workflow [cyan]{workflow_name}[/cyan] requires {len(actions)} permission(s)[/bold]",
        border_style="yellow"
    ))
    
    table = Table(box=box.ROUNDED)
    table.add_column("#", style="dim", width=3)
    table.add_column("Action", style="white")
    table.add_column("Command", style="cyan")
    table.add_column("Risk", justify="center")
    
    for i, action in enumerate(actions, 1):
        risk = action.get('risk_level', 'normal')
        risk_colors = {"low": "green", "normal": "yellow", "high": "red", "critical": "red bold"}
        risk_display = f"[{risk_colors.get(risk, 'yellow')}]{risk}[/{risk_colors.get(risk, 'yellow')}]"
        
        table.add_row(
            str(i),
            action['action'],
            action['command'],
            risk_display
        )
    
    console.print(table)
    
    # Offer options
    console.print("\nOptions:")
    console.print("  [green]a[/green] - Approve all")
    console.print("  [red]d[/red] - Deny all")
    console.print("  [yellow]s[/yellow] - Select individually")
    
    choice = Prompt.ask(
        "Choose",
        choices=["a", "d", "s"],
        default="s"
    )
    
    if choice == "a":
        return [True] * len(actions)
    elif choice == "d":
        return [False] * len(actions)
    else:
        return [
            Confirm.ask(f"Approve action {i+1}: {action['action']}?", default=False)
            for i, action in enumerate(actions)
        ]


# ═══════════════════════════════════════════════════════════════════════════════
# TASK DISPLAY
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class Task:
    """Task data structure."""
    id: str
    title: str
    priority: str
    status: str  # pending, in_progress, blocked, done
    deadline: Optional[str] = None
    project: Optional[str] = None
    blocked_reason: Optional[str] = None


def tasks_table(
    tasks: List[Task],
    title: str = "Tasks",
    show_project: bool = True
) -> Table:
    """
    Display tasks in a formatted table.
    
    Args:
        tasks: List of tasks to display
        title: Table title
        show_project: Whether to show project column
        
    Returns:
        Rich Table containing formatted tasks
    """
    table = Table(
        title=title,
        box=box.ROUNDED,
        header_style="bold white"
    )
    
    table.add_column("ID", style="dim", no_wrap=True, width=10)
    table.add_column("Pri", justify="center", width=4)
    table.add_column("Task", style="white", min_width=30)
    
    if show_project:
        table.add_column("Project", style="cyan", width=15)
    
    table.add_column("Deadline", style="yellow", width=12)
    table.add_column("Status", justify="center", width=12)
    
    for task in tasks:
        priority_display = format_priority(task.priority)
        status_display = format_task_status(task.status)
        
        row = [
            task.id,
            priority_display,
            task.title,
        ]
        
        if show_project:
            row.append(task.project or "-")
        
        row.extend([
            task.deadline or "[dim]-[/dim]",
            status_display
        ])
        
        table.add_row(*row)
    
    return table


def format_task_status(status: str) -> str:
    """Format task status with color."""
    status_map = {
        'pending': '[yellow]○ pending[/yellow]',
        'in_progress': '[cyan]► working[/cyan]',
        'blocked': '[red]⚠ blocked[/red]',
        'done': '[green]✓ done[/green]',
    }
    return status_map.get(status, status)


# ═══════════════════════════════════════════════════════════════════════════════
# DECISION DISPLAY
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class Decision:
    """Decision data structure."""
    id: str
    title: str
    rationale: str
    project: str
    alternatives: List[str]
    created_at: str


def decisions_table(decisions: List[Decision]) -> Table:
    """Display decisions in a table."""
    table = Table(
        title="Decisions",
        box=box.ROUNDED,
        header_style="bold white"
    )
    
    table.add_column("ID", style="dim", no_wrap=True, width=10)
    table.add_column("Decision", style="white", min_width=30)
    table.add_column("Project", style="cyan", width=15)
    table.add_column("Date", style="dim", width=12)
    
    for d in decisions:
        table.add_row(d.id, d.title, d.project, d.created_at)
    
    return table


def decision_detail(decision: Decision) -> Panel:
    """Display detailed decision information."""
    alternatives = "\n".join(f"  • {alt}" for alt in decision.alternatives) if decision.alternatives else "  None listed"
    
    content = (
        f"[bold]{decision.title}[/bold]\n\n"
        f"[bold]Rationale:[/bold]\n{decision.rationale}\n\n"
        f"[bold]Alternatives Considered:[/bold]\n{alternatives}\n\n"
        f"Project: [cyan]{decision.project}[/cyan]\n"
        f"Logged: [dim]{decision.created_at}[/dim]"
    )
    
    return Panel(
        content,
        title=f"Decision: {decision.id}",
        border_style="blue",
        box=box.ROUNDED
    )


# ═══════════════════════════════════════════════════════════════════════════════
# GENERAL UTILITIES
# ═══════════════════════════════════════════════════════════════════════════════

def success_message(message: str, details: Optional[str] = None) -> None:
    """Display a success message."""
    console.print(f"[green]✓[/green] {message}")
    if details:
        console.print(f"  [dim]{details}[/dim]")


def error_message(message: str, details: Optional[str] = None) -> None:
    """Display an error message."""
    console.print(f"[red]✗[/red] {message}")
    if details:
        console.print(f"  [dim]{details}[/dim]")


def warning_message(message: str, details: Optional[str] = None) -> None:
    """Display a warning message."""
    console.print(f"[yellow]⚠[/yellow] {message}")
    if details:
        console.print(f"  [dim]{details}[/dim]")


def info_message(message: str, details: Optional[str] = None) -> None:
    """Display an info message."""
    console.print(f"[cyan]ℹ[/cyan] {message}")
    if details:
        console.print(f"  [dim]{details}[/dim]")


def code_block(code: str, language: str = "python") -> None:
    """Display syntax-highlighted code."""
    syntax = Syntax(code, language, theme="monokai", line_numbers=True)
    console.print(syntax)


def markdown_block(text: str) -> None:
    """Display markdown-formatted text."""
    md = Markdown(text)
    console.print(md)


def loading_spinner(message: str):
    """Return a console status context for loading animations."""
    return console.status(f"[bold cyan]{message}[/bold cyan]")


def divider(title: Optional[str] = None) -> None:
    """Print a divider line."""
    if title:
        console.rule(f"[bold]{title}[/bold]")
    else:
        console.rule()
