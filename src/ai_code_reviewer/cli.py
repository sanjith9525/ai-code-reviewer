"""Click-based CLI for AI Code Reviewer."""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .config import get_settings
from .core.profiles import list_profiles
from .core.reviewer import CodeReviewer
from .models.enums import Severity
from .storage.sqlite import ReviewStorage

console = Console()

_SEVERITY_STYLE: dict[Severity, str] = {
    Severity.CRITICAL: "bold red",
    Severity.HIGH: "red",
    Severity.MEDIUM: "yellow",
    Severity.LOW: "blue",
    Severity.INFO: "cyan",
}

_SEVERITY_ICON: dict[Severity, str] = {
    Severity.CRITICAL: "●",
    Severity.HIGH: "●",
    Severity.MEDIUM: "◆",
    Severity.LOW: "○",
    Severity.INFO: "·",
}


# ---------------------------------------------------------------------------
# CLI group
# ---------------------------------------------------------------------------


@click.group()
@click.version_option(version="1.0.0", prog_name="ai-review")
def cli() -> None:
    """AI Code Reviewer — LLM-powered review for unified diffs."""


# ---------------------------------------------------------------------------
# review
# ---------------------------------------------------------------------------


@cli.command("review")
@click.argument("diff_file", type=click.Path(path_type=Path), required=False)
@click.option("--profile", "-p", default="general", show_default=True, help="Review profile")
@click.option("--model", "-m", default=None, help="LLM model override")
@click.option(
    "--output", "-o",
    type=click.Choice(["pretty", "json"]),
    default="pretty",
    show_default=True,
)
@click.option("--save/--no-save", default=True, help="Persist result to history")
def review_cmd(
    diff_file: Optional[Path],
    profile: str,
    model: Optional[str],
    output: str,
    save: bool,
) -> None:
    """Review a diff FILE (or stdin if omitted / piped).

    Examples:

    \b
        ai-review review changes.patch
        git diff HEAD~1 | ai-review review --profile security
        ai-review review changes.patch --output json
    """
    if diff_file is not None:
        if not diff_file.exists():
            raise click.UsageError(f"File not found: {diff_file}")
        diff_text = diff_file.read_text()
    elif not sys.stdin.isatty():
        diff_text = sys.stdin.read()
    else:
        raise click.UsageError(
            "Provide a diff file path or pipe diff content via stdin."
        )

    async def _run():
        settings = get_settings()
        reviewer = CodeReviewer(settings=settings)
        result = await reviewer.review(diff_text, profile_name=profile, model=model)
        if save:
            storage = ReviewStorage(db_path=settings.db_path)
            await storage.initialize()
            await storage.save(result)
        return result

    with console.status("[bold green]Reviewing…"):
        result = asyncio.run(_run())

    if output == "json":
        click.echo(result.model_dump_json(indent=2))
        return

    _render_result(result)


# ---------------------------------------------------------------------------
# review-pr
# ---------------------------------------------------------------------------


@cli.command("review-pr")
@click.argument("pr_ref")
@click.option(
    "--repo", "-r", default=None,
    help="GitHub repo as owner/repo (required if PR_REF is a number)",
)
@click.option("--profile", "-p", default="general", show_default=True)
@click.option("--model", "-m", default=None)
@click.option("--post-comment", is_flag=True, help="Post review as a GitHub PR comment")
@click.option(
    "--output", "-o",
    type=click.Choice(["pretty", "json"]),
    default="pretty",
    show_default=True,
)
def review_pr_cmd(
    pr_ref: str,
    repo: Optional[str],
    profile: str,
    model: Optional[str],
    post_comment: bool,
    output: str,
) -> None:
    """Review a GitHub pull request.

    PR_REF can be a full URL or a PR number (requires --repo owner/repo).

    Examples:

    \b
        ai-review review-pr https://github.com/org/repo/pull/42
        ai-review review-pr 42 --repo org/repo --profile security
        ai-review review-pr 42 --repo org/repo --post-comment
    """
    from .integrations.github import review_github_pr

    if pr_ref.startswith("https://github.com"):
        parts = pr_ref.rstrip("/").split("/")
        owner, repo_name, pr_number = parts[-4], parts[-3], int(parts[-1])
    elif repo:
        owner, repo_name = repo.split("/", 1)
        pr_number = int(pr_ref)
    else:
        raise click.UsageError(
            "Pass a full GitHub PR URL, or provide --repo owner/repo with a PR number."
        )

    async def _run():
        settings = get_settings()
        reviewer = CodeReviewer(settings=settings)
        return await review_github_pr(
            owner=owner,
            repo=repo_name,
            pr_number=pr_number,
            reviewer=reviewer,
            post_comment=post_comment,
        )

    with console.status(f"[bold green]Reviewing PR #{pr_number}…"):
        result = asyncio.run(_run())

    if output == "json":
        click.echo(result.model_dump_json(indent=2))
    else:
        _render_result(result)


# ---------------------------------------------------------------------------
# history
# ---------------------------------------------------------------------------


@cli.command("history")
@click.option("--limit", "-n", default=10, show_default=True, help="Number of reviews to show")
@click.option(
    "--output", "-o",
    type=click.Choice(["pretty", "json"]),
    default="pretty",
    show_default=True,
)
def history_cmd(limit: int, output: str) -> None:
    """Show recent review history."""

    async def _run():
        settings = get_settings()
        storage = ReviewStorage(db_path=settings.db_path)
        await storage.initialize()
        return await storage.list_recent(limit=limit)

    reviews = asyncio.run(_run())

    if output == "json":
        data = [r.model_dump(mode="json") for r in reviews]
        click.echo(json.dumps(data, indent=2, default=str))
        return

    if not reviews:
        console.print("[yellow]No reviews found.[/yellow]")
        return

    table = Table(title="Review History", show_lines=False)
    table.add_column("ID", style="dim", max_width=10, no_wrap=True)
    table.add_column("Created", style="cyan")
    table.add_column("Profile")
    table.add_column("Model", style="dim", no_wrap=True)
    table.add_column("Issues", justify="right")
    table.add_column("Score", justify="right")
    table.add_column("Status")

    for r in reviews:
        score = f"{r.summary.overall_score:.1f}" if r.summary else "—"
        issues = str(r.summary.total_issues) if r.summary else "—"
        status_color = "green" if r.status.value == "completed" else "red"
        table.add_row(
            r.id[:8],
            r.created_at.strftime("%Y-%m-%d %H:%M"),
            r.profile,
            r.model,
            issues,
            score,
            f"[{status_color}]{r.status.value}[/{status_color}]",
        )

    console.print(table)


# ---------------------------------------------------------------------------
# profiles
# ---------------------------------------------------------------------------


@cli.command("profiles")
def profiles_cmd() -> None:
    """List available review profiles."""
    table = Table(title="Review Profiles")
    table.add_column("Name", style="bold cyan")
    table.add_column("Description")
    table.add_column("Focus Areas", style="dim")

    for p in list_profiles():
        table.add_row(p.name, p.description, ", ".join(p.focus_areas))

    console.print(table)


# ---------------------------------------------------------------------------
# serve
# ---------------------------------------------------------------------------


@cli.command("serve")
@click.option("--host", default=None, help="Bind host (overrides API_HOST env var)")
@click.option("--port", default=None, type=int, help="Bind port (overrides API_PORT env var)")
@click.option("--reload", is_flag=True, help="Enable auto-reload (dev mode)")
def serve_cmd(host: Optional[str], port: Optional[int], reload: bool) -> None:
    """Start the FastAPI HTTP server."""
    import uvicorn

    settings = get_settings()
    bind_host = host or settings.api_host
    bind_port = port or settings.api_port

    console.print(
        f"[bold green]Starting AI Code Reviewer API on "
        f"http://{bind_host}:{bind_port}[/bold green]"
    )
    uvicorn.run(
        "ai_code_reviewer.main:app",
        host=bind_host,
        port=bind_port,
        reload=reload or settings.api_debug,
    )


# ---------------------------------------------------------------------------
# Rich rendering helper
# ---------------------------------------------------------------------------


def _render_result(result) -> None:  # noqa: ANN001
    status_color = "green" if result.status.value == "completed" else "red"
    cost_line = f"\n[bold]Cost:[/bold] ${result.cost_usd:.4f}" if result.cost_usd else ""
    tokens_line = f"\n[bold]Tokens:[/bold] {result.tokens_used:,}" if result.tokens_used else ""

    console.print()
    console.print(
        Panel(
            f"[bold]Review ID:[/bold]  {result.id}\n"
            f"[bold]Model:[/bold]      {result.model}\n"
            f"[bold]Profile:[/bold]    {result.profile}\n"
            f"[bold]Status:[/bold]     [{status_color}]{result.status.value}[/{status_color}]\n"
            f"[bold]Duration:[/bold]   {result.duration_seconds or 0:.2f}s"
            f"{cost_line}{tokens_line}",
            title="[bold blue]AI Code Review[/bold blue]",
            border_style="blue",
        )
    )

    if result.summary:
        s = result.summary
        score_color = (
            "green" if s.overall_score >= 7 else ("yellow" if s.overall_score >= 4 else "red")
        )
        console.print(
            f"\n[bold]Quality Score:[/bold] "
            f"[{score_color}]{s.overall_score}/10.0[/{score_color}]"
        )
        console.print(
            f"[red]{s.critical_count} critical[/red]  "
            f"[orange1]{s.high_count} high[/orange1]  "
            f"[yellow]{s.medium_count} medium[/yellow]  "
            f"[blue]{s.low_count} low[/blue]  "
            f"[cyan]{s.info_count} info[/cyan]"
        )

    if not result.issues:
        console.print("\n[green]✓ No issues found![/green]")
        return

    console.print(f"\n[bold]Issues ({len(result.issues)}):[/bold]\n")
    for issue in result.issues:
        style = _SEVERITY_STYLE[issue.severity]
        icon = _SEVERITY_ICON[issue.severity]
        loc = f":{issue.line_number}" if issue.line_number else ""
        console.print(
            f"[{style}]{icon} {issue.severity.value.upper()}[/{style}]  "
            f"[dim]{issue.file_path}{loc}[/dim]  "
            f"[bold]{issue.title}[/bold]  "
            f"[dim]({issue.category.value})[/dim]"
        )
        console.print(f"  {issue.description}")
        if issue.suggestion:
            console.print(f"  [green]→ {issue.suggestion}[/green]")
        console.print()


def main() -> None:
    cli()


if __name__ == "__main__":
    main()
