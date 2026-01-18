"""
CLI for Juniper Notes.

Commands organized by artifact type:
- note: Create and manage notes (rationale, context)
- debt: Track technical debt with severity and expiration
- log: Record resolution patterns (diagnosis, attempts, fix)
- decision: Document architectural decisions (ADRs)

Plus utility commands:
- list: List artifacts with filters
- search: Full-text search
- show: Display a single artifact
- stats: Summary statistics
- tags: Manage tags
- link: Manage cross-references
- history: View change history
- init: Initialize the database
- export/import: Bulk operations
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
import json

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.markdown import Markdown
from rich import box

from juniperware.cli import create_app, print_success, print_error, print_info, print_warning

from .database import (
    get_session,
    init_db,
    ArtifactRepository,
    DEFAULT_DB_PATH,
)
from .models import (
    ArtifactType,
    ArtifactStatus,
    DebtSeverity,
    LinkType,
    Artifact,
)

app = create_app("juniper-notes", help="Structured artifact system for institutional memory")
console = Console()

# Sub-apps for each artifact type
note_app = typer.Typer(help="Notes - rationale, context, 'why we did this'")
debt_app = typer.Typer(help="Debt - known compromises with risk and expiration")
log_app = typer.Typer(help="Logs - resolution records: diagnosis, attempts, fix")
decision_app = typer.Typer(help="Decisions - ADR-style architectural decisions")

app.add_typer(note_app, name="note")
app.add_typer(debt_app, name="debt")
app.add_typer(log_app, name="log")
app.add_typer(decision_app, name="decision")


# ---------- Shared Options ----------

def db_option():
    return typer.Option(None, "--db", help=f"Database path (default: {DEFAULT_DB_PATH})")


def parse_tags(tags: Optional[str]) -> Optional[list[str]]:
    """Parse comma-separated tags."""
    if not tags:
        return None
    return [t.strip() for t in tags.split(",") if t.strip()]


def parse_links(links: Optional[list[str]]) -> Optional[list[tuple[LinkType, str, Optional[str]]]]:
    """Parse link specifications (type:target or type:target:label)."""
    if not links:
        return None
    result = []
    for link in links:
        parts = link.split(":", 2)
        if len(parts) < 2:
            continue
        try:
            link_type = LinkType(parts[0].lower())
            target = parts[1]
            label = parts[2] if len(parts) > 2 else None
            result.append((link_type, target, label))
        except ValueError:
            print_warning(f"Unknown link type: {parts[0]}")
    return result if result else None


def format_artifact(artifact: Artifact, verbose: bool = False) -> Panel:
    """Format an artifact for display."""
    # Type-specific color
    type_colors = {
        ArtifactType.NOTE: "blue",
        ArtifactType.DEBT: "red",
        ArtifactType.LOG: "green",
        ArtifactType.DECISION: "yellow",
    }
    color = type_colors.get(artifact.type, "white")

    # Status indicator
    status_icon = artifact.status.value.upper()

    # Build content
    lines = [artifact.body]

    # Type-specific fields
    if artifact.type == ArtifactType.DEBT:
        if artifact.severity:
            lines.append(f"\n**Severity:** {artifact.severity.value.upper()}")
        if artifact.acceptance_criteria:
            lines.append(f"\n**Acceptance Criteria:**\n{artifact.acceptance_criteria}")
        if artifact.expires_at:
            lines.append(f"\n**Expires:** {artifact.expires_at.strftime('%Y-%m-%d')}")

    elif artifact.type == ArtifactType.DECISION:
        if artifact.context:
            lines.append(f"\n**Context:**\n{artifact.context}")
        if artifact.alternatives:
            lines.append(f"\n**Alternatives Considered:**\n{artifact.alternatives}")
        if artifact.consequences:
            lines.append(f"\n**Consequences:**\n{artifact.consequences}")

    elif artifact.type == ArtifactType.LOG:
        if artifact.diagnosis:
            lines.append(f"\n**Diagnosis:**\n{artifact.diagnosis}")
        if artifact.attempts:
            lines.append(f"\n**Attempts:**\n{artifact.attempts}")
        if artifact.resolution:
            lines.append(f"\n**Resolution:**\n{artifact.resolution}")
        if artifact.time_spent:
            lines.append(f"\n**Time Spent:** {artifact.time_spent} minutes")

    # Tags and links
    if artifact.tags:
        tag_str = " ".join(f"[dim]#{t.name}[/dim]" for t in artifact.tags)
        lines.append(f"\n{tag_str}")

    if verbose and artifact.links:
        lines.append("\n**Links:**")
        for link in artifact.links:
            label = f" ({link.label})" if link.label else ""
            lines.append(f"  • {link.link_type.value}: {link.target}{label}")

    content = "\n".join(lines)

    # Subtitle with metadata
    subtitle_parts = [
        f"#{artifact.id}",
        artifact.type.value.upper(),
        status_icon,
    ]
    if artifact.author:
        subtitle_parts.append(f"by {artifact.author}")
    subtitle_parts.append(artifact.created_at.strftime("%Y-%m-%d %H:%M"))

    return Panel(
        Markdown(content),
        title=f"[bold {color}]{artifact.title}[/bold {color}]",
        subtitle=" | ".join(subtitle_parts),
        border_style=color,
        box=box.ROUNDED,
    )


def format_artifact_row(artifact: Artifact) -> list:
    """Format artifact for table row."""
    status_icons = {
        ArtifactStatus.ACTIVE: "[green]ACTIVE[/green]",
        ArtifactStatus.RESOLVED: "[blue]RESOLVED[/blue]",
        ArtifactStatus.SUPERSEDED: "[yellow]SUPERSEDED[/yellow]",
        ArtifactStatus.ARCHIVED: "[dim]ARCHIVED[/dim]",
    }

    type_colors = {
        ArtifactType.NOTE: "blue",
        ArtifactType.DEBT: "red",
        ArtifactType.LOG: "green",
        ArtifactType.DECISION: "yellow",
    }

    tags = ", ".join(t.name for t in artifact.tags[:3])
    if len(artifact.tags) > 3:
        tags += f" +{len(artifact.tags) - 3}"

    return [
        str(artifact.id),
        f"[{type_colors[artifact.type]}]{artifact.type.value}[/{type_colors[artifact.type]}]",
        status_icons.get(artifact.status, "?"),
        artifact.title[:50] + ("..." if len(artifact.title) > 50 else ""),
        tags,
        artifact.created_at.strftime("%Y-%m-%d"),
    ]


# ---------- Main Commands ----------

@app.command()
def init(
    db: Optional[Path] = db_option(),
) -> None:
    """Initialize the notes database."""
    db_path = init_db(db)
    print_success(f"Database initialized: {db_path}")


@app.command("list")
def list_artifacts(
    type: Optional[str] = typer.Option(None, "--type", "-t", help="Filter by type: note, debt, log, decision"),
    status: Optional[str] = typer.Option(None, "--status", "-s", help="Filter by status: active, resolved, superseded, archived"),
    limit: int = typer.Option(50, "--limit", "-n", help="Maximum number of results"),
    format: str = typer.Option("table", "--format", "-f", help="Output format: table, json"),
    db: Optional[Path] = db_option(),
) -> None:
    """List all artifacts with optional filters."""
    artifact_type = ArtifactType(type) if type else None
    artifact_status = ArtifactStatus(status) if status else None

    with get_session(db) as session:
        repo = ArtifactRepository(session)
        artifacts = repo.list_all(
            artifact_type=artifact_type,
            status=artifact_status,
            limit=limit,
        )

        if not artifacts:
            print_info("No artifacts found")
            return

        if format == "json":
            data = [a.to_dict() for a in artifacts]
            console.print(json.dumps(data, indent=2, default=str))
        else:
            table = Table(box=box.SIMPLE)
            table.add_column("ID", style="dim")
            table.add_column("Type")
            table.add_column("Status")
            table.add_column("Title")
            table.add_column("Tags", style="dim")
            table.add_column("Created", style="dim")

            for artifact in artifacts:
                table.add_row(*format_artifact_row(artifact))

            console.print(table)
            console.print(f"\n[dim]Showing {len(artifacts)} artifacts[/dim]")


@app.command()
def show(
    artifact_id: int = typer.Argument(..., help="Artifact ID"),
    format: str = typer.Option("rich", "--format", "-f", help="Output format: rich, json"),
    db: Optional[Path] = db_option(),
) -> None:
    """Show a single artifact in detail."""
    with get_session(db) as session:
        repo = ArtifactRepository(session)
        artifact = repo.get(artifact_id)

        if not artifact:
            print_error(f"Artifact #{artifact_id} not found")
            raise typer.Exit(1)

        if format == "json":
            console.print(json.dumps(artifact.to_dict(), indent=2, default=str))
        else:
            console.print(format_artifact(artifact, verbose=True))


@app.command()
def search(
    query: str = typer.Argument(..., help="Search text"),
    type: Optional[str] = typer.Option(None, "--type", "-t", help="Filter by type"),
    tags: Optional[str] = typer.Option(None, "--tags", help="Filter by tags (comma-separated)"),
    limit: int = typer.Option(20, "--limit", "-n", help="Maximum results"),
    db: Optional[Path] = db_option(),
) -> None:
    """Search artifacts by text in title/body."""
    artifact_type = ArtifactType(type) if type else None
    tag_list = parse_tags(tags)

    with get_session(db) as session:
        repo = ArtifactRepository(session)
        artifacts = repo.search(
            query_text=query,
            artifact_type=artifact_type,
            tags=tag_list,
            limit=limit,
        )

        if not artifacts:
            print_info(f"No artifacts matching '{query}'")
            return

        table = Table(title=f"Search: {query}", box=box.SIMPLE)
        table.add_column("ID", style="dim")
        table.add_column("Type")
        table.add_column("Status")
        table.add_column("Title")
        table.add_column("Tags", style="dim")
        table.add_column("Created", style="dim")

        for artifact in artifacts:
            table.add_row(*format_artifact_row(artifact))

        console.print(table)


@app.command()
def stats(
    format: str = typer.Option("text", "--format", "-f", help="Output format: text, json"),
    db: Optional[Path] = db_option(),
) -> None:
    """Show summary statistics."""
    with get_session(db) as session:
        repo = ArtifactRepository(session)
        stats_data = repo.get_stats()

        if format == "json":
            console.print(json.dumps(stats_data, indent=2))
            return

        # Summary table
        console.print("\n[bold]Juniper Notes Statistics[/bold]\n")

        # By type
        type_table = Table(title="By Type", box=box.SIMPLE)
        type_table.add_column("Type")
        type_table.add_column("Count", justify="right")
        for type_name, count in stats_data["by_type"].items():
            type_table.add_row(type_name, str(count))
        console.print(type_table)

        # By status
        status_table = Table(title="By Status", box=box.SIMPLE)
        status_table.add_column("Status")
        status_table.add_column("Count", justify="right")
        for status_name, count in stats_data["by_status"].items():
            status_table.add_row(status_name, str(count))
        console.print(status_table)

        # Debt breakdown
        if stats_data["by_type"].get("debt", 0) > 0:
            console.print("\n[bold red]Active Debt by Severity[/bold red]")
            debt_table = Table(box=box.SIMPLE)
            debt_table.add_column("Severity")
            debt_table.add_column("Count", justify="right")
            for severity, count in stats_data["debt"]["by_severity"].items():
                debt_table.add_row(severity.upper(), str(count))
            if stats_data["debt"]["expired"] > 0:
                debt_table.add_row(
                    "[red]EXPIRED[/red]",
                    f"[red]{stats_data['debt']['expired']}[/red]"
                )
            console.print(debt_table)

        # Totals
        console.print(f"\nTotal: {stats_data['total_artifacts']} artifacts, "
                     f"{stats_data['total_tags']} tags, {stats_data['total_links']} links")


@app.command()
def history(
    artifact_id: int = typer.Argument(..., help="Artifact ID"),
    db: Optional[Path] = db_option(),
) -> None:
    """View change history for an artifact."""
    with get_session(db) as session:
        repo = ArtifactRepository(session)
        artifact = repo.get(artifact_id)

        if not artifact:
            print_error(f"Artifact #{artifact_id} not found")
            raise typer.Exit(1)

        history_entries = repo.get_history(artifact_id)

        if not history_entries:
            print_info(f"No history for artifact #{artifact_id}")
            return

        console.print(f"\n[bold]History for #{artifact_id}: {artifact.title}[/bold]\n")

        table = Table(box=box.SIMPLE)
        table.add_column("When", style="dim")
        table.add_column("Who")
        table.add_column("Field")
        table.add_column("Old Value")
        table.add_column("New Value")

        for entry in history_entries:
            table.add_row(
                entry.changed_at.strftime("%Y-%m-%d %H:%M"),
                entry.changed_by or "[dim]unknown[/dim]",
                entry.field,
                (entry.old_value[:30] + "...") if entry.old_value and len(entry.old_value) > 30 else (entry.old_value or "-"),
                (entry.new_value[:30] + "...") if entry.new_value and len(entry.new_value) > 30 else (entry.new_value or "-"),
            )

        console.print(table)


@app.command()
def resolve(
    artifact_id: int = typer.Argument(..., help="Artifact ID"),
    author: Optional[str] = typer.Option(None, "--author", "-a", help="Who resolved it"),
    db: Optional[Path] = db_option(),
) -> None:
    """Mark an artifact as resolved."""
    with get_session(db) as session:
        repo = ArtifactRepository(session)
        artifact = repo.resolve(artifact_id, changed_by=author)

        if not artifact:
            print_error(f"Artifact #{artifact_id} not found")
            raise typer.Exit(1)

        print_success(f"Resolved: #{artifact_id} {artifact.title}")


@app.command()
def archive(
    artifact_id: int = typer.Argument(..., help="Artifact ID"),
    author: Optional[str] = typer.Option(None, "--author", "-a", help="Who archived it"),
    db: Optional[Path] = db_option(),
) -> None:
    """Archive an artifact."""
    with get_session(db) as session:
        repo = ArtifactRepository(session)
        artifact = repo.archive(artifact_id, changed_by=author)

        if not artifact:
            print_error(f"Artifact #{artifact_id} not found")
            raise typer.Exit(1)

        print_success(f"Archived: #{artifact_id} {artifact.title}")


@app.command()
def tag(
    artifact_id: int = typer.Argument(..., help="Artifact ID"),
    add: Optional[str] = typer.Option(None, "--add", help="Tag to add"),
    remove: Optional[str] = typer.Option(None, "--remove", help="Tag to remove"),
    db: Optional[Path] = db_option(),
) -> None:
    """Add or remove tags from an artifact."""
    if not add and not remove:
        print_error("Must specify --add or --remove")
        raise typer.Exit(1)

    with get_session(db) as session:
        repo = ArtifactRepository(session)

        if add:
            if repo.add_tag(artifact_id, add):
                print_success(f"Added tag '{add}' to #{artifact_id}")
            else:
                print_error(f"Artifact #{artifact_id} not found")
                raise typer.Exit(1)

        if remove:
            if repo.remove_tag(artifact_id, remove):
                print_success(f"Removed tag '{remove}' from #{artifact_id}")
            else:
                print_error(f"Artifact #{artifact_id} not found")
                raise typer.Exit(1)


@app.command()
def tags(
    db: Optional[Path] = db_option(),
) -> None:
    """List all tags with usage counts."""
    with get_session(db) as session:
        repo = ArtifactRepository(session)
        all_tags = repo.get_all_tags()

        if not all_tags:
            print_info("No tags found")
            return

        table = Table(title="Tags", box=box.SIMPLE)
        table.add_column("Tag")
        table.add_column("Count", justify="right")

        for tag_name, count in all_tags:
            table.add_row(f"#{tag_name}", str(count))

        console.print(table)


@app.command()
def link(
    artifact_id: int = typer.Argument(..., help="Artifact ID"),
    link_spec: str = typer.Argument(..., help="Link spec: type:target[:label] (e.g., commit:abc123, file:src/foo.py:42)"),
    db: Optional[Path] = db_option(),
) -> None:
    """Add a link to an artifact."""
    parsed = parse_links([link_spec])
    if not parsed:
        print_error(f"Invalid link spec: {link_spec}")
        print_info("Format: type:target[:label]")
        print_info(f"Types: {', '.join(lt.value for lt in LinkType)}")
        raise typer.Exit(1)

    link_type, target, label = parsed[0]

    with get_session(db) as session:
        repo = ArtifactRepository(session)
        if repo.add_link(artifact_id, link_type, target, label):
            print_success(f"Added {link_type.value} link to #{artifact_id}")
        else:
            print_error(f"Artifact #{artifact_id} not found")
            raise typer.Exit(1)


@app.command("export")
def export_artifacts(
    output: Path = typer.Argument(..., help="Output JSON file"),
    type: Optional[str] = typer.Option(None, "--type", "-t", help="Filter by type"),
    db: Optional[Path] = db_option(),
) -> None:
    """Export artifacts to JSON file."""
    artifact_type = ArtifactType(type) if type else None

    with get_session(db) as session:
        repo = ArtifactRepository(session)
        artifacts = repo.list_all(artifact_type=artifact_type, limit=10000)

        data = {
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "count": len(artifacts),
            "artifacts": [a.to_dict() for a in artifacts],
        }

        output.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
        print_success(f"Exported {len(artifacts)} artifacts to {output}")


# ---------- Note Commands ----------

@note_app.command("add")
def note_add(
    title: str = typer.Argument(..., help="Note title"),
    body: str = typer.Option(..., "--body", "-b", help="Note content"),
    author: Optional[str] = typer.Option(None, "--author", "-a", help="Author name"),
    tags: Optional[str] = typer.Option(None, "--tags", "-t", help="Comma-separated tags"),
    link: Optional[list[str]] = typer.Option(None, "--link", "-l", help="Links (type:target[:label])"),
    db: Optional[Path] = db_option(),
) -> None:
    """Add a new note."""
    with get_session(db) as session:
        repo = ArtifactRepository(session)
        artifact = repo.create_note(
            title=title,
            body=body,
            author=author,
            tags=parse_tags(tags),
            links=parse_links(link),
        )
        print_success(f"Created note #{artifact.id}: {title}")


@note_app.command("list")
def note_list(
    limit: int = typer.Option(20, "--limit", "-n"),
    db: Optional[Path] = db_option(),
) -> None:
    """List notes."""
    with get_session(db) as session:
        repo = ArtifactRepository(session)
        artifacts = repo.get_by_type(ArtifactType.NOTE, limit=limit)

        if not artifacts:
            print_info("No notes found")
            return

        for artifact in artifacts:
            console.print(format_artifact(artifact))


# ---------- Debt Commands ----------

@debt_app.command("add")
def debt_add(
    title: str = typer.Argument(..., help="Debt title"),
    body: str = typer.Option(..., "--body", "-b", help="Description of the debt"),
    severity: str = typer.Option("medium", "--severity", "-s", help="Severity: critical, high, medium, low"),
    criteria: Optional[str] = typer.Option(None, "--criteria", "-c", help="Acceptance criteria for resolution"),
    expires: Optional[str] = typer.Option(None, "--expires", "-e", help="Expiration date (YYYY-MM-DD)"),
    author: Optional[str] = typer.Option(None, "--author", "-a", help="Author name"),
    tags: Optional[str] = typer.Option(None, "--tags", "-t", help="Comma-separated tags"),
    link: Optional[list[str]] = typer.Option(None, "--link", "-l", help="Links (type:target[:label])"),
    db: Optional[Path] = db_option(),
) -> None:
    """Add a new debt item."""
    expires_at = None
    if expires:
        try:
            expires_at = datetime.strptime(expires, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        except ValueError:
            print_error("Invalid date format. Use YYYY-MM-DD")
            raise typer.Exit(1)

    try:
        debt_severity = DebtSeverity(severity.lower())
    except ValueError:
        print_error(f"Invalid severity. Use: {', '.join(s.value for s in DebtSeverity)}")
        raise typer.Exit(1)

    with get_session(db) as session:
        repo = ArtifactRepository(session)
        artifact = repo.create_debt(
            title=title,
            body=body,
            severity=debt_severity,
            acceptance_criteria=criteria,
            expires_at=expires_at,
            author=author,
            tags=parse_tags(tags),
            links=parse_links(link),
        )
        print_success(f"Created debt #{artifact.id}: {title} [{severity.upper()}]")


@debt_app.command("list")
def debt_list(
    severity: Optional[str] = typer.Option(None, "--severity", "-s", help="Filter by severity"),
    expired: bool = typer.Option(False, "--expired", help="Show only expired debt"),
    limit: int = typer.Option(20, "--limit", "-n"),
    db: Optional[Path] = db_option(),
) -> None:
    """List debt items."""
    with get_session(db) as session:
        repo = ArtifactRepository(session)

        if expired:
            artifacts = repo.get_expired_debt()
        elif severity:
            try:
                debt_severity = DebtSeverity(severity.lower())
                artifacts = repo.get_debt_by_severity(debt_severity)
            except ValueError:
                print_error(f"Invalid severity. Use: {', '.join(s.value for s in DebtSeverity)}")
                raise typer.Exit(1)
        else:
            artifacts = repo.get_by_type(ArtifactType.DEBT, status=ArtifactStatus.ACTIVE, limit=limit)

        if not artifacts:
            print_info("No debt items found")
            return

        for artifact in artifacts:
            console.print(format_artifact(artifact))


@debt_app.command("pay")
def debt_pay(
    artifact_id: int = typer.Argument(..., help="Debt ID"),
    author: Optional[str] = typer.Option(None, "--author", "-a", help="Who paid it"),
    db: Optional[Path] = db_option(),
) -> None:
    """Mark debt as paid (resolved)."""
    with get_session(db) as session:
        repo = ArtifactRepository(session)
        artifact = repo.resolve(artifact_id, changed_by=author)

        if not artifact:
            print_error(f"Debt #{artifact_id} not found")
            raise typer.Exit(1)

        print_success(f"Debt paid: #{artifact_id} {artifact.title}")


# ---------- Log Commands ----------

@log_app.command("add")
def log_add(
    title: str = typer.Argument(..., help="Log title"),
    body: str = typer.Option(..., "--body", "-b", help="Summary of the issue"),
    diagnosis: Optional[str] = typer.Option(None, "--diagnosis", "-d", help="What was wrong"),
    attempts: Optional[str] = typer.Option(None, "--attempts", help="What was tried"),
    resolution: Optional[str] = typer.Option(None, "--resolution", "-r", help="What worked"),
    time: Optional[int] = typer.Option(None, "--time", "-m", help="Time spent in minutes"),
    author: Optional[str] = typer.Option(None, "--author", "-a", help="Author name"),
    tags: Optional[str] = typer.Option(None, "--tags", "-t", help="Comma-separated tags"),
    link: Optional[list[str]] = typer.Option(None, "--link", "-l", help="Links (type:target[:label])"),
    db: Optional[Path] = db_option(),
) -> None:
    """Add a new resolution log."""
    with get_session(db) as session:
        repo = ArtifactRepository(session)
        artifact = repo.create_log(
            title=title,
            body=body,
            diagnosis=diagnosis,
            attempts=attempts,
            resolution=resolution,
            time_spent=time,
            author=author,
            tags=parse_tags(tags),
            links=parse_links(link),
        )
        print_success(f"Created log #{artifact.id}: {title}")


@log_app.command("list")
def log_list(
    limit: int = typer.Option(20, "--limit", "-n"),
    db: Optional[Path] = db_option(),
) -> None:
    """List resolution logs."""
    with get_session(db) as session:
        repo = ArtifactRepository(session)
        artifacts = repo.get_by_type(ArtifactType.LOG, limit=limit)

        if not artifacts:
            print_info("No logs found")
            return

        for artifact in artifacts:
            console.print(format_artifact(artifact))


# ---------- Decision Commands ----------

@decision_app.command("add")
def decision_add(
    title: str = typer.Argument(..., help="Decision title"),
    body: str = typer.Option(..., "--body", "-b", help="The decision made"),
    context: Optional[str] = typer.Option(None, "--context", "-c", help="Background/situation"),
    alternatives: Optional[str] = typer.Option(None, "--alternatives", help="What else was considered"),
    consequences: Optional[str] = typer.Option(None, "--consequences", help="What this means"),
    author: Optional[str] = typer.Option(None, "--author", "-a", help="Author name"),
    tags: Optional[str] = typer.Option(None, "--tags", "-t", help="Comma-separated tags"),
    link: Optional[list[str]] = typer.Option(None, "--link", "-l", help="Links (type:target[:label])"),
    db: Optional[Path] = db_option(),
) -> None:
    """Add a new architectural decision record (ADR)."""
    with get_session(db) as session:
        repo = ArtifactRepository(session)
        artifact = repo.create_decision(
            title=title,
            body=body,
            context=context,
            alternatives=alternatives,
            consequences=consequences,
            author=author,
            tags=parse_tags(tags),
            links=parse_links(link),
        )
        print_success(f"Created decision #{artifact.id}: {title}")


@decision_app.command("list")
def decision_list(
    limit: int = typer.Option(20, "--limit", "-n"),
    db: Optional[Path] = db_option(),
) -> None:
    """List architectural decisions."""
    with get_session(db) as session:
        repo = ArtifactRepository(session)
        artifacts = repo.get_by_type(ArtifactType.DECISION, limit=limit)

        if not artifacts:
            print_info("No decisions found")
            return

        for artifact in artifacts:
            console.print(format_artifact(artifact))


@decision_app.command("supersede")
def decision_supersede(
    artifact_id: int = typer.Argument(..., help="Decision ID"),
    new_decision: Optional[int] = typer.Option(None, "--by", help="ID of superseding decision"),
    author: Optional[str] = typer.Option(None, "--author", "-a", help="Who made this change"),
    db: Optional[Path] = db_option(),
) -> None:
    """Mark a decision as superseded."""
    with get_session(db) as session:
        repo = ArtifactRepository(session)
        artifact = repo.set_status(artifact_id, ArtifactStatus.SUPERSEDED, changed_by=author)

        if not artifact:
            print_error(f"Decision #{artifact_id} not found")
            raise typer.Exit(1)

        # Link to new decision if provided
        if new_decision:
            repo.add_link(artifact_id, LinkType.ARTIFACT, str(new_decision), "superseded by")

        print_success(f"Decision superseded: #{artifact_id} {artifact.title}")


if __name__ == "__main__":
    app()
