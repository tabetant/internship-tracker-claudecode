"""
Tracker CLI — view and manage application status.

Commands:
    python -m tracker.cli list                        # all applications
    python -m tracker.cli list --status applied
    python -m tracker.cli list --eligible             # eligible postings not yet applied
    python -m tracker.cli update <id> <status>        # update stage
    python -m tracker.cli followup                    # apps with no response after 7 days
    python -m tracker.cli stats                       # summary stats
    python -m tracker.cli postings                    # show raw postings (pre-application)
"""
from __future__ import annotations

import sys
import click
from datetime import datetime, timezone
from rich.console import Console
from rich.table import Table
from rich import box

from db.client import (
    get_all_applications, update_application,
    get_stale_applications, get_eligible_postings,
    get_client,
)

console = Console()

VALID_STAGES = ["not_applied", "applied", "interviewing", "offer", "rejected", "withdrawn"]
STAGE_COLORS = {
    "not_applied":  "dim",
    "applied":      "cyan",
    "interviewing": "yellow",
    "offer":        "green",
    "rejected":     "red",
    "withdrawn":    "dim",
}


def _short_id(uid: str) -> str:
    return uid[:8]


def _fmt_date(val: str | None) -> str:
    if not val:
        return "—"
    try:
        d = datetime.fromisoformat(val.replace("Z", "+00:00"))
        return d.strftime("%b %d")
    except Exception:
        return val[:10]


@click.group()
def cli():
    """Internship application tracker."""
    pass


# ──────────────────────────────────────────────────────────────
# list
# ──────────────────────────────────────────────────────────────

@cli.command("list")
@click.option("--status", "-s", default=None, help="Filter by stage (e.g. applied, offer)")
@click.option("--eligible", "-e", is_flag=True, help="Show eligible postings not yet applied to")
def list_cmd(status, eligible):
    """List all applications (or eligible postings)."""
    if eligible:
        postings = get_eligible_postings(limit=200)
        _show_postings_table(postings)
        return

    apps = get_all_applications()
    if status:
        apps = [a for a in apps if a.get("stage") == status]

    if not apps:
        console.print("[dim]No applications found.[/dim]")
        return

    _show_applications_table(apps)


def _show_applications_table(apps: list[dict]) -> None:
    table = Table(box=box.ROUNDED, show_header=True, header_style="bold magenta")
    table.add_column("ID",       style="dim",    width=9)
    table.add_column("Company",               width=22)
    table.add_column("Role",                  width=28)
    table.add_column("Stage",                 width=14)
    table.add_column("Applied",               width=8)
    table.add_column("Outreach",              width=9)
    table.add_column("Response",              width=12)

    for a in apps:
        p = a.get("postings") or {}
        stage = a.get("stage", "applied")
        color = STAGE_COLORS.get(stage, "white")
        table.add_row(
            _short_id(a["id"]),
            p.get("company", "—")[:22],
            p.get("role", "—")[:28],
            f"[{color}]{stage}[/{color}]",
            _fmt_date(a.get("date_applied")),
            "✓" if a.get("outreach_sent") else "✗",
            a.get("response") or "—",
        )

    console.print(table)
    console.print(f"[dim]{len(apps)} application(s)[/dim]")


def _show_postings_table(postings: list[dict]) -> None:
    table = Table(box=box.ROUNDED, show_header=True, header_style="bold cyan")
    table.add_column("ID",       style="dim",    width=9)
    table.add_column("Company",               width=22)
    table.add_column("Role",                  width=28)
    table.add_column("Source",                width=12)
    table.add_column("Location",              width=18)
    table.add_column("Score",                 width=6)
    table.add_column("Found",                 width=8)
    table.add_column("URL",                   width=60, no_wrap=True)

    for p in postings:
        score = p.get("ai_score") or 0
        score_color = "green" if score >= 80 else "yellow" if score >= 65 else "white"
        table.add_row(
            _short_id(p["id"]),
            p.get("company", "—")[:22],
            p.get("role", "—")[:28],
            p.get("source", "—"),
            (p.get("location") or "—")[:18],
            f"[{score_color}]{score}[/{score_color}]",
            _fmt_date(p.get("date_found")),
            p.get("url") or "—",
        )

    console.print(table)
    console.print(f"[dim]{len(postings)} eligible posting(s) not yet applied to[/dim]")


# ──────────────────────────────────────────────────────────────
# update
# ──────────────────────────────────────────────────────────────

@cli.command("update")
@click.argument("app_id")
@click.argument("stage")
@click.option("--response", "-r", default=None, help="Set response field")
@click.option("--notes", "-n", default=None, help="Append notes")
def update_cmd(app_id, stage, response, notes):
    """Update the stage of an application. APP_ID can be a short prefix."""
    if stage not in VALID_STAGES:
        console.print(f"[red]Invalid stage. Choose from: {', '.join(VALID_STAGES)}[/red]")
        sys.exit(1)

    # Resolve short ID
    apps = get_all_applications()
    matches = [a for a in apps if a["id"].startswith(app_id)]
    if not matches:
        console.print(f"[red]No application found with ID starting '{app_id}'[/red]")
        sys.exit(1)
    if len(matches) > 1:
        console.print(f"[red]Ambiguous ID '{app_id}' matches {len(matches)} applications. Use more characters.[/red]")
        sys.exit(1)

    app = matches[0]
    updates: dict = {"status": stage}
    if response:
        updates["response"] = response
    if notes:
        existing = app.get("notes") or ""
        updates["notes"] = (existing + "\n" + notes).strip()

    update_application(app["id"], updates)

    p = app.get("postings") or {}
    color = STAGE_COLORS.get(stage, "white")
    console.print(
        f"[green]Updated[/green] {p.get('company')} / {p.get('role')} → "
        f"[{color}]{stage}[/{color}]"
    )


# ──────────────────────────────────────────────────────────────
# followup
# ──────────────────────────────────────────────────────────────

@cli.command("followup")
@click.option("--days", default=7, show_default=True, help="Days since outreach without response")
def followup_cmd(days):
    """Show applications needing a follow-up."""
    stale = get_stale_applications(days=days)

    if not stale:
        console.print(f"[green]No applications need follow-up (threshold: {days} days).[/green]")
        return

    console.print(f"[yellow]{len(stale)} application(s) with no response after {days} days:[/yellow]\n")

    table = Table(box=box.SIMPLE, header_style="bold yellow")
    table.add_column("ID",       style="dim", width=9)
    table.add_column("Company",              width=22)
    table.add_column("Role",                 width=28)
    table.add_column("Outreach sent",        width=14)
    table.add_column("URL",                  width=40)

    for a in stale:
        p = a.get("postings") or {}
        table.add_row(
            _short_id(a["id"]),
            p.get("company", "—")[:22],
            p.get("role", "—")[:28],
            _fmt_date(a.get("outreach_date")),
            p.get("url", "—")[:40],
        )

    console.print(table)


# ──────────────────────────────────────────────────────────────
# stats
# ──────────────────────────────────────────────────────────────

@cli.command("stats")
def stats_cmd():
    """Show a summary of your pipeline."""
    apps = get_all_applications()

    from collections import Counter
    by_stage = Counter(a.get("status", "unknown") for a in apps)
    by_source = Counter(
        (a.get("postings") or {}).get("source", "unknown") for a in apps
    )
    sent = sum(1 for a in apps if a.get("outreach_sent"))

    console.print("\n[bold]Pipeline summary[/bold]")
    console.rule()

    table = Table(box=box.SIMPLE, show_header=False)
    table.add_column("Stage",  style="bold", width=16)
    table.add_column("Count",  justify="right", width=6)
    for stage in VALID_STAGES:
        count = by_stage.get(stage, 0)
        if count:
            color = STAGE_COLORS.get(stage, "white")
            table.add_row(f"[{color}]{stage}[/{color}]", str(count))
    console.print(table)

    console.print(f"\n[dim]Outreach sent:[/dim] {sent}/{len(apps)}")
    console.print(f"[dim]Total applications:[/dim] {len(apps)}\n")

    if by_source:
        console.print("[bold]By source[/bold]")
        src_table = Table(box=box.SIMPLE, show_header=False)
        src_table.add_column("Source", width=16)
        src_table.add_column("Count", justify="right", width=6)
        for src, cnt in by_source.most_common():
            src_table.add_row(src, str(cnt))
        console.print(src_table)


# ──────────────────────────────────────────────────────────────
# postings (raw view)
# ──────────────────────────────────────────────────────────────

@cli.command("postings")
@click.option("--all", "show_all", is_flag=True, help="Show all postings including filtered-out")
@click.option("--limit", default=50, show_default=True)
def postings_cmd(show_all, limit):
    """Show discovered postings (before applications are created)."""
    client = get_client()
    q = client.table("postings").select("*").order("date_found", desc=True).limit(limit)
    if not show_all:
        q = q.eq("eligible", True)
    result = q.execute()
    postings = result.data or []
    _show_postings_table(postings)


def main():
    cli()


if __name__ == "__main__":
    main()
