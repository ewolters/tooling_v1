"""
CLI for Juniper Explain.

Commands:
- why: Ask "why does X exist?" or "why is X allowed?"
- what: Ask "what was decided about X?"
- how: Ask "how was X resolved?"
- search: Search all sources for evidence
- sources: Show available data sources
"""

from datetime import datetime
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

from .models import (
    Query,
    QueryType,
    Evidence,
    EvidenceSource,
    Explanation,
)
from .explainer import Explainer, parse_query
from .collectors import NotesCollector, AuditCollector, InventoryCollector


app = create_app("juniper-explain", help="Answer 'why did the system do this?' - trace-based explanations")
console = Console()


# ---------- Helpers ----------

def get_explainer(
    notes_db: Optional[Path] = None,
    drift_dir: Optional[Path] = None,
) -> Explainer:
    """Create an Explainer instance."""
    return Explainer(notes_db=notes_db, drift_dir=drift_dir)


def format_confidence(confidence: float) -> str:
    """Format confidence as colored text."""
    if confidence >= 0.8:
        return f"[green]{confidence:.0%}[/green]"
    elif confidence >= 0.5:
        return f"[yellow]{confidence:.0%}[/yellow]"
    else:
        return f"[red]{confidence:.0%}[/red]"


def format_source(source: EvidenceSource) -> str:
    """Format source with color."""
    colors = {
        EvidenceSource.NOTES: "blue",
        EvidenceSource.AUDIT: "yellow",
        EvidenceSource.INVENTORY: "green",
        EvidenceSource.DRIFT: "magenta",
        EvidenceSource.CANON: "cyan",
        EvidenceSource.GIT: "dim",
    }
    color = colors.get(source, "white")
    return f"[{color}]{source.value}[/{color}]"


def display_explanation(explanation: Explanation, verbose: bool = False) -> None:
    """Display an explanation in a nice format."""
    # Header
    console.print()
    console.print(Panel(
        f"[bold]{explanation.query.text}[/bold]",
        title="Question",
        border_style="blue",
    ))

    # Summary
    conf_str = format_confidence(explanation.confidence)
    console.print(Panel(
        f"{explanation.summary}\n\n[dim]Confidence: {conf_str} | Evidence: {explanation.evidence_count} items | Sources: {', '.join(explanation.sources_used)}[/dim]",
        title="Answer",
        border_style="green" if explanation.confidence >= 0.5 else "yellow",
    ))

    # Evidence chain
    if explanation.steps:
        console.print("\n[bold]Evidence:[/bold]")

        table = Table(box=box.SIMPLE)
        table.add_column("Source")
        table.add_column("Type")
        table.add_column("Evidence")
        table.add_column("Confidence")

        for step in explanation.steps[:10]:  # Show top 10
            e = step.evidence
            table.add_row(
                format_source(e.source),
                e.type.value,
                e.title[:50] + ("..." if len(e.title) > 50 else ""),
                format_confidence(step.confidence),
            )

        console.print(table)

        if verbose:
            console.print("\n[bold]Details:[/bold]")
            for step in explanation.steps[:5]:
                e = step.evidence
                console.print(Panel(
                    f"[bold]{step.interpretation}[/bold]\n\n{e.content[:300]}{'...' if len(e.content) > 300 else ''}\n\n[dim]Location: {e.location or 'N/A'}[/dim]",
                    title=e.title,
                    border_style="dim",
                ))

    # Gaps
    if explanation.gaps:
        console.print("\n[bold yellow]Gaps in Evidence:[/bold yellow]")
        for gap in explanation.gaps:
            console.print(f"  - {gap}")

    # Suggestions
    if explanation.suggestions:
        console.print("\n[bold]Suggestions:[/bold]")
        for suggestion in explanation.suggestions:
            console.print(f"  [dim]>[/dim] {suggestion}")

    console.print()


# ---------- Commands ----------

@app.command()
def why(
    question: str = typer.Argument(..., help="What to explain (e.g., 'UserModel exists' or 'no validation')"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show detailed evidence"),
    format: str = typer.Option("text", "--format", "-f", help="Output format: text, json"),
    notes_db: Optional[Path] = typer.Option(None, "--notes-db", help="Path to notes database"),
    drift_dir: Optional[Path] = typer.Option(None, "--drift-dir", help="Path to drift storage"),
) -> None:
    """Ask why something exists or is allowed."""
    full_question = f"Why {question}?"
    query = parse_query(full_question, subject=question)

    explainer = get_explainer(notes_db, drift_dir)
    explanation = explainer.explain(query)

    if format == "json":
        console.print(explanation.to_json())
    else:
        display_explanation(explanation, verbose)


@app.command()
def what(
    question: str = typer.Argument(..., help="What was decided (e.g., 'about authentication')"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show detailed evidence"),
    format: str = typer.Option("text", "--format", "-f", help="Output format: text, json"),
    notes_db: Optional[Path] = typer.Option(None, "--notes-db", help="Path to notes database"),
    drift_dir: Optional[Path] = typer.Option(None, "--drift-dir", help="Path to drift storage"),
) -> None:
    """Ask what was decided about something."""
    full_question = f"What was decided {question}?"
    query = parse_query(full_question, subject=question)
    query.query_type = QueryType.WHAT_DECIDED

    explainer = get_explainer(notes_db, drift_dir)
    explanation = explainer.explain(query)

    if format == "json":
        console.print(explanation.to_json())
    else:
        display_explanation(explanation, verbose)


@app.command()
def how(
    question: str = typer.Argument(..., help="What was resolved (e.g., 'the memory leak')"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show detailed evidence"),
    format: str = typer.Option("text", "--format", "-f", help="Output format: text, json"),
    notes_db: Optional[Path] = typer.Option(None, "--notes-db", help="Path to notes database"),
    drift_dir: Optional[Path] = typer.Option(None, "--drift-dir", help="Path to drift storage"),
) -> None:
    """Ask how something was resolved or fixed."""
    full_question = f"How was {question} resolved?"
    query = parse_query(full_question, subject=question)
    query.query_type = QueryType.HOW_RESOLVED

    explainer = get_explainer(notes_db, drift_dir)
    explanation = explainer.explain(query)

    if format == "json":
        console.print(explanation.to_json())
    else:
        display_explanation(explanation, verbose)


@app.command()
def ask(
    question: str = typer.Argument(..., help="Free-form question"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show detailed evidence"),
    format: str = typer.Option("text", "--format", "-f", help="Output format: text, json"),
    notes_db: Optional[Path] = typer.Option(None, "--notes-db", help="Path to notes database"),
    drift_dir: Optional[Path] = typer.Option(None, "--drift-dir", help="Path to drift storage"),
) -> None:
    """Ask any question about the codebase."""
    query = parse_query(question)

    explainer = get_explainer(notes_db, drift_dir)
    explanation = explainer.explain(query)

    if format == "json":
        console.print(explanation.to_json())
    else:
        display_explanation(explanation, verbose)


@app.command()
def search(
    terms: str = typer.Argument(..., help="Search terms (comma-separated)"),
    source: Optional[str] = typer.Option(None, "--source", "-s", help="Limit to source: notes, audit, inventory"),
    limit: int = typer.Option(20, "--limit", "-n", help="Maximum results"),
    format: str = typer.Option("text", "--format", "-f", help="Output format: text, json"),
    notes_db: Optional[Path] = typer.Option(None, "--notes-db", help="Path to notes database"),
    drift_dir: Optional[Path] = typer.Option(None, "--drift-dir", help="Path to drift storage"),
) -> None:
    """Search all sources for evidence."""
    search_terms = [t.strip() for t in terms.split(",") if t.strip()]

    collectors = []
    if source:
        source_lower = source.lower()
        if source_lower == "notes":
            collectors.append(NotesCollector(notes_db))
        elif source_lower == "audit":
            collectors.append(AuditCollector(drift_dir))
        elif source_lower == "inventory":
            collectors.append(InventoryCollector(drift_dir))
        else:
            print_error(f"Unknown source: {source}. Use: notes, audit, inventory")
            raise typer.Exit(1)
    else:
        collectors = [
            NotesCollector(notes_db),
            AuditCollector(drift_dir),
            InventoryCollector(drift_dir),
        ]

    all_evidence = []
    for collector in collectors:
        try:
            result = collector.search(search_terms, limit=limit)
            all_evidence.extend(result.evidence)
        except Exception as e:
            print_warning(f"Error searching {collector.source.value}: {e}")

    all_evidence.sort(key=lambda e: e.relevance, reverse=True)
    all_evidence = all_evidence[:limit]

    if format == "json":
        data = [e.to_dict() for e in all_evidence]
        console.print(json.dumps(data, indent=2, default=str))
        return

    if not all_evidence:
        print_info(f"No evidence found for: {terms}")
        return

    table = Table(title=f"Search: {terms}", box=box.SIMPLE)
    table.add_column("Source")
    table.add_column("Type")
    table.add_column("Title")
    table.add_column("Relevance")
    table.add_column("Location")

    for e in all_evidence:
        table.add_row(
            format_source(e.source),
            e.type.value,
            e.title[:40] + ("..." if len(e.title) > 40 else ""),
            f"{e.relevance:.0%}",
            (e.location or "")[:30],
        )

    console.print(table)
    console.print(f"\n[dim]Found {len(all_evidence)} results[/dim]")


@app.command()
def sources(
    notes_db: Optional[Path] = typer.Option(None, "--notes-db", help="Path to notes database"),
    drift_dir: Optional[Path] = typer.Option(None, "--drift-dir", help="Path to drift storage"),
) -> None:
    """Show status of available data sources."""
    console.print("\n[bold]Data Sources[/bold]\n")

    # Notes
    notes = NotesCollector(notes_db)
    notes_path = notes.db_path
    notes_exists = notes_path.exists()

    console.print(f"[bold blue]juniper-notes[/bold blue]")
    console.print(f"  Path: {notes_path}")
    console.print(f"  Status: {'[green]Available[/green]' if notes_exists else '[red]Not found[/red]'}")

    if notes_exists:
        # Try to count artifacts
        try:
            import sqlite3
            conn = sqlite3.connect(str(notes_path))
            count = conn.execute("SELECT COUNT(*) FROM artifacts").fetchone()[0]
            conn.close()
            console.print(f"  Artifacts: {count}")
        except Exception:
            pass

    # Audit snapshots
    audit = AuditCollector(drift_dir)
    index = audit._load_index()
    audit_count = len([s for s in index.get("snapshots", {}).values() if s.get("type") == "audit"])

    console.print(f"\n[bold yellow]juniper-audit (via drift)[/bold yellow]")
    console.print(f"  Path: {audit.drift_dir}")
    console.print(f"  Snapshots: {audit_count}")

    # Inventory snapshots
    inv = InventoryCollector(drift_dir)
    inv_count = len([s for s in index.get("snapshots", {}).values() if s.get("type") == "inventory"])

    console.print(f"\n[bold green]juniper-inv (via drift)[/bold green]")
    console.print(f"  Snapshots: {inv_count}")

    console.print()

    if not notes_exists and audit_count == 0 and inv_count == 0:
        print_warning("No data sources available. Import some data first:")
        console.print("  juniper-notes init")
        console.print("  juniper-drift import <audit.json> --type audit")
        console.print("  juniper-drift import <inventory.json> --type inventory")


@app.command()
def about(
    subject: str = typer.Argument(..., help="Subject to explain (model name, file, concept)"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show detailed evidence"),
    notes_db: Optional[Path] = typer.Option(None, "--notes-db", help="Path to notes database"),
    drift_dir: Optional[Path] = typer.Option(None, "--drift-dir", help="Path to drift storage"),
) -> None:
    """Get all available information about a subject."""
    query = Query(
        text=f"Tell me about {subject}",
        query_type=QueryType.WHY_EXISTS,
        subject=subject,
        search_terms=[subject],
    )

    explainer = get_explainer(notes_db, drift_dir)
    explanation = explainer.explain(query)

    display_explanation(explanation, verbose)


if __name__ == "__main__":
    app()
