"""
CLI for Juniper Drift.

Commands:
- import: Import snapshots from juniper-audit or juniper-inv
- compare: Compare two snapshots and show drift
- report: Generate a drift report
- trend: Show trends over multiple snapshots
- snapshots: List stored snapshots
- stats: Show storage statistics
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
import json

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import box

from juniperware.cli import create_app, print_success, print_error, print_info, print_warning

from .models import (
    SnapshotType,
    DriftReport,
    DriftDirection,
    DriftCategory,
    Severity,
    Trend,
    TrendPoint,
)
from .storage import SnapshotStore, DEFAULT_DRIFT_DIR
from .analyzers import InventoryAnalyzer, AuditAnalyzer, DriftScorer


app = create_app("juniper-drift", help="Detect architectural entropy over time")
console = Console()


# ---------- Helpers ----------

def get_store(base_dir: Optional[Path] = None) -> SnapshotStore:
    """Get snapshot store instance."""
    return SnapshotStore(base_dir)


def parse_snapshot_type(type_str: str) -> SnapshotType:
    """Parse snapshot type from string."""
    try:
        return SnapshotType(type_str.lower())
    except ValueError:
        valid = ", ".join(t.value for t in SnapshotType)
        print_error(f"Invalid snapshot type: {type_str}. Valid: {valid}")
        raise typer.Exit(1)


def get_analyzer(snapshot_type: SnapshotType):
    """Get appropriate analyzer for snapshot type."""
    if snapshot_type == SnapshotType.AUDIT:
        return AuditAnalyzer()
    elif snapshot_type == SnapshotType.INVENTORY:
        return InventoryAnalyzer()
    else:
        print_error(f"No analyzer for type: {snapshot_type.value}")
        raise typer.Exit(1)


def format_direction(direction: DriftDirection) -> str:
    """Format direction with color."""
    if direction == DriftDirection.IMPROVING:
        return "[green]IMPROVING[/green]"
    elif direction == DriftDirection.DEGRADING:
        return "[red]DEGRADING[/red]"
    else:
        return "[dim]STABLE[/dim]"


def format_severity(severity: Severity) -> str:
    """Format severity with color."""
    colors = {
        Severity.CRITICAL: "red bold",
        Severity.HIGH: "red",
        Severity.MEDIUM: "yellow",
        Severity.LOW: "dim",
        Severity.INFO: "dim",
    }
    return f"[{colors.get(severity, 'white')}]{severity.value.upper()}[/{colors.get(severity, 'white')}]"


def format_score(score: float) -> str:
    """Format score with color based on value."""
    if score >= 90:
        return f"[green bold]{score:.1f}[/green bold]"
    elif score >= 70:
        return f"[green]{score:.1f}[/green]"
    elif score >= 50:
        return f"[yellow]{score:.1f}[/yellow]"
    elif score >= 30:
        return f"[red]{score:.1f}[/red]"
    else:
        return f"[red bold]{score:.1f}[/red bold]"


# ---------- Commands ----------

@app.command("import")
def import_snapshot(
    json_file: Path = typer.Argument(..., help="JSON file from juniper-audit or juniper-inv"),
    type: str = typer.Option(..., "--type", "-t", help="Snapshot type: audit, inventory"),
    tags: Optional[str] = typer.Option(None, "--tags", help="Comma-separated tags"),
    notes: Optional[str] = typer.Option(None, "--notes", "-n", help="Notes about this snapshot"),
    base_dir: Optional[Path] = typer.Option(None, "--dir", help="Storage directory"),
) -> None:
    """Import a snapshot from juniper-audit or juniper-inv JSON output."""
    if not json_file.exists():
        print_error(f"File not found: {json_file}")
        raise typer.Exit(1)

    snapshot_type = parse_snapshot_type(type)
    tag_list = [t.strip() for t in tags.split(",")] if tags else None

    store = get_store(base_dir)

    if snapshot_type == SnapshotType.AUDIT:
        snapshot = store.import_audit_snapshot(json_file, tags=tag_list, notes=notes)
    elif snapshot_type == SnapshotType.INVENTORY:
        snapshot = store.import_inventory_snapshot(json_file, tags=tag_list, notes=notes)
    else:
        print_error(f"Import not supported for type: {type}")
        raise typer.Exit(1)

    print_success(f"Imported snapshot: {snapshot.id}")
    console.print(f"  Type: {snapshot.type.value}")
    console.print(f"  Source: {snapshot.source_path}")
    console.print(f"  Captured: {snapshot.captured_at.strftime('%Y-%m-%d %H:%M')}")


@app.command()
def compare(
    baseline_id: Optional[str] = typer.Argument(None, help="Baseline snapshot ID (or use --auto)"),
    current_id: Optional[str] = typer.Argument(None, help="Current snapshot ID (or use --auto)"),
    auto: bool = typer.Option(False, "--auto", "-a", help="Auto-select two most recent snapshots"),
    type: Optional[str] = typer.Option(None, "--type", "-t", help="Snapshot type for --auto"),
    source: Optional[str] = typer.Option(None, "--source", "-s", help="Source path filter for --auto"),
    format: str = typer.Option("text", "--format", "-f", help="Output format: text, json"),
    base_dir: Optional[Path] = typer.Option(None, "--dir", help="Storage directory"),
) -> None:
    """Compare two snapshots and show drift vectors."""
    store = get_store(base_dir)

    # Get snapshots
    if auto:
        if not type:
            print_error("--type required with --auto")
            raise typer.Exit(1)

        snapshot_type = parse_snapshot_type(type)
        baseline, current = store.get_snapshot_pair(snapshot_type, source)

        if not current:
            print_error("No snapshots found")
            raise typer.Exit(1)
        if not baseline:
            print_error("Only one snapshot found - need at least two for comparison")
            raise typer.Exit(1)
    else:
        if not baseline_id or not current_id:
            print_error("Provide baseline and current snapshot IDs, or use --auto")
            raise typer.Exit(1)

        baseline = store.load_snapshot(baseline_id)
        current = store.load_snapshot(current_id)

        if not baseline:
            print_error(f"Baseline snapshot not found: {baseline_id}")
            raise typer.Exit(1)
        if not current:
            print_error(f"Current snapshot not found: {current_id}")
            raise typer.Exit(1)

        if baseline.type != current.type:
            print_error("Cannot compare snapshots of different types")
            raise typer.Exit(1)

    # Analyze
    analyzer = get_analyzer(baseline.type)
    vectors = analyzer.analyze(baseline, current)

    # Score
    scorer = DriftScorer()
    score = scorer.calculate(vectors)

    # Calculate time span
    days_between = (current.captured_at - baseline.captured_at).total_seconds() / 86400

    if format == "json":
        output = {
            "baseline": {"id": baseline.id, "captured_at": baseline.captured_at.isoformat()},
            "current": {"id": current.id, "captured_at": current.captured_at.isoformat()},
            "days_between": days_between,
            "score": score.to_dict(),
            "vectors": [v.to_dict() for v in vectors],
        }
        console.print(json.dumps(output, indent=2, default=str))
        return

    # Text output
    console.print()
    console.print(Panel(
        f"[bold]Baseline:[/bold] {baseline.id}\n"
        f"  Captured: {baseline.captured_at.strftime('%Y-%m-%d %H:%M')}\n\n"
        f"[bold]Current:[/bold] {current.id}\n"
        f"  Captured: {current.captured_at.strftime('%Y-%m-%d %H:%M')}\n\n"
        f"[bold]Time Span:[/bold] {days_between:.1f} days",
        title="Drift Comparison",
        border_style="blue",
    ))

    # Score summary
    grade = scorer.get_grade(score.overall)
    interpretation = scorer.interpret_score(score.overall)

    console.print(Panel(
        f"[bold]Score:[/bold] {format_score(score.overall)} ({grade})\n"
        f"[bold]Direction:[/bold] {format_direction(score.direction)}\n"
        f"[bold]Assessment:[/bold] {interpretation}\n\n"
        f"Improving: {score.improving_count} | "
        f"Stable: {score.stable_count} | "
        f"Degrading: {score.degrading_count}",
        title="Drift Score",
        border_style="green" if score.overall >= 70 else ("yellow" if score.overall >= 50 else "red"),
    ))

    # Vectors table
    if vectors:
        # Show degrading first, then others
        degrading = [v for v in vectors if v.direction == DriftDirection.DEGRADING]
        improving = [v for v in vectors if v.direction == DriftDirection.IMPROVING]
        stable = [v for v in vectors if v.direction == DriftDirection.STABLE]

        if degrading:
            console.print("\n[bold red]Degrading[/bold red]")
            table = Table(box=box.SIMPLE)
            table.add_column("Metric")
            table.add_column("Severity")
            table.add_column("Change")
            table.add_column("Description")

            for v in degrading:
                delta_str = f"{v.old_value} -> {v.new_value}"
                if v.delta_percent:
                    delta_str += f" ({v.delta_percent:+.1f}%)"
                table.add_row(
                    v.name,
                    format_severity(v.severity),
                    delta_str,
                    v.description[:50],
                )
            console.print(table)

        if improving:
            console.print("\n[bold green]Improving[/bold green]")
            table = Table(box=box.SIMPLE)
            table.add_column("Metric")
            table.add_column("Change")
            table.add_column("Description")

            for v in improving:
                delta_str = f"{v.old_value} -> {v.new_value}"
                if v.delta_percent:
                    delta_str += f" ({v.delta_percent:+.1f}%)"
                table.add_row(v.name, delta_str, v.description[:50])
            console.print(table)

        if stable and len(stable) <= 10:
            console.print(f"\n[dim]Stable metrics: {len(stable)}[/dim]")
    else:
        print_info("No significant drift detected")


@app.command()
def report(
    type: str = typer.Option(..., "--type", "-t", help="Snapshot type: audit, inventory"),
    source: Optional[str] = typer.Option(None, "--source", "-s", help="Source path filter"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Save report to file"),
    base_dir: Optional[Path] = typer.Option(None, "--dir", help="Storage directory"),
) -> None:
    """Generate a drift report from the two most recent snapshots."""
    store = get_store(base_dir)
    snapshot_type = parse_snapshot_type(type)

    baseline, current = store.get_snapshot_pair(snapshot_type, source)

    if not current:
        print_error("No snapshots found")
        raise typer.Exit(1)
    if not baseline:
        print_error("Only one snapshot - need at least two for a report")
        raise typer.Exit(1)

    # Analyze
    analyzer = get_analyzer(snapshot_type)
    vectors = analyzer.analyze(baseline, current)

    # Score
    scorer = DriftScorer()
    score = scorer.calculate(vectors)

    # Create report
    days_between = (current.captured_at - baseline.captured_at).total_seconds() / 86400
    report_id = f"drift_{current.id}"

    drift_report = DriftReport(
        id=report_id,
        generated_at=datetime.now(timezone.utc),
        baseline_snapshot_id=baseline.id,
        current_snapshot_id=current.id,
        baseline_time=baseline.captured_at,
        current_time=current.captured_at,
        source_path=current.source_path,
        snapshot_type=snapshot_type,
        days_between=days_between,
        vectors=vectors,
        score=score,
        summary={
            "degrading_count": score.degrading_count,
            "improving_count": score.improving_count,
            "stable_count": score.stable_count,
            "grade": scorer.get_grade(score.overall),
            "interpretation": scorer.interpret_score(score.overall),
        },
    )

    # Save report
    report_path = store.save_report(drift_report)

    if output:
        output.write_text(drift_report.to_json(), encoding="utf-8")
        print_success(f"Report saved to: {output}")
    else:
        print_success(f"Report generated: {report_id}")
        console.print(f"  Stored at: {report_path}")

    # Show summary
    console.print(f"\n  Score: {format_score(score.overall)} ({scorer.get_grade(score.overall)})")
    console.print(f"  Direction: {format_direction(score.direction)}")
    console.print(f"  Vectors: {score.degrading_count} degrading, {score.improving_count} improving")


@app.command()
def snapshots(
    type: Optional[str] = typer.Option(None, "--type", "-t", help="Filter by type"),
    source: Optional[str] = typer.Option(None, "--source", "-s", help="Filter by source path"),
    limit: int = typer.Option(20, "--limit", "-n", help="Maximum results"),
    base_dir: Optional[Path] = typer.Option(None, "--dir", help="Storage directory"),
) -> None:
    """List stored snapshots."""
    store = get_store(base_dir)

    snapshot_type = parse_snapshot_type(type) if type else None
    results = store.list_snapshots(snapshot_type, source, limit=limit)

    if not results:
        print_info("No snapshots found")
        return

    table = Table(title="Snapshots", box=box.SIMPLE)
    table.add_column("ID")
    table.add_column("Type")
    table.add_column("Source")
    table.add_column("Captured")
    table.add_column("Tags")

    for snap in results:
        table.add_row(
            snap["id"][:40],
            snap["type"],
            snap["source_path"][:30] + "..." if len(snap["source_path"]) > 30 else snap["source_path"],
            snap["captured_at"][:16],
            ", ".join(snap.get("tags", []))[:20],
        )

    console.print(table)
    console.print(f"\n[dim]Showing {len(results)} snapshots[/dim]")


@app.command()
def trend(
    type: str = typer.Option(..., "--type", "-t", help="Snapshot type: audit, inventory"),
    metric: str = typer.Option(..., "--metric", "-m", help="Metric to track (e.g., total_findings, total_files)"),
    source: Optional[str] = typer.Option(None, "--source", "-s", help="Source path filter"),
    limit: int = typer.Option(10, "--limit", "-n", help="Number of snapshots to include"),
    base_dir: Optional[Path] = typer.Option(None, "--dir", help="Storage directory"),
) -> None:
    """Show trend for a specific metric over time."""
    store = get_store(base_dir)
    snapshot_type = parse_snapshot_type(type)

    snapshots = store.get_snapshots_in_range(snapshot_type, source, limit=limit)

    if len(snapshots) < 2:
        print_error("Need at least 2 snapshots to show trends")
        raise typer.Exit(1)

    # Extract metric values
    points = []
    for snap in reversed(snapshots):  # Oldest first
        data = snap.data
        summary = data.get("summary", {})

        # Try to find the metric
        value = summary.get(metric)
        if value is None:
            # Try findings_by_severity
            by_sev = summary.get("findings_by_severity", {})
            if metric in by_sev:
                value = by_sev[metric]

        if value is not None:
            points.append(TrendPoint(
                timestamp=snap.captured_at,
                value=float(value),
                snapshot_id=snap.id,
            ))

    if not points:
        print_error(f"Metric '{metric}' not found in snapshots")
        raise typer.Exit(1)

    # Create trend
    trend_obj = Trend(
        metric_name=metric,
        category=DriftCategory.QUALITY,  # Guess
        points=points,
    )

    # Display
    console.print(Panel(
        f"[bold]Metric:[/bold] {metric}\n"
        f"[bold]Points:[/bold] {len(points)}\n"
        f"[bold]Direction:[/bold] {format_direction(trend_obj.direction)}\n"
        f"[bold]Latest Value:[/bold] {trend_obj.latest_value}\n"
        f"[bold]Change:[/bold] {trend_obj.change_from_start:+.1f}" if trend_obj.change_from_start else "",
        title="Trend Analysis",
        border_style="blue",
    ))

    # Simple ASCII chart
    if points:
        min_val = min(p.value for p in points)
        max_val = max(p.value for p in points)
        range_val = max_val - min_val if max_val != min_val else 1

        console.print("\n[bold]History:[/bold]")
        for p in points:
            bar_len = int(((p.value - min_val) / range_val) * 30) if range_val > 0 else 15
            bar = "#" * max(1, bar_len)
            date_str = p.timestamp.strftime("%Y-%m-%d")
            console.print(f"  {date_str} | {bar} {p.value:.0f}")


@app.command()
def stats(
    base_dir: Optional[Path] = typer.Option(None, "--dir", help="Storage directory"),
) -> None:
    """Show storage statistics."""
    store = get_store(base_dir)
    stats_data = store.get_stats()

    console.print(Panel(
        f"[bold]Total Snapshots:[/bold] {stats_data['total_snapshots']}\n"
        f"[bold]Total Reports:[/bold] {stats_data['total_reports']}\n\n"
        f"[bold]By Type:[/bold]\n" +
        "\n".join(f"  {t}: {c}" for t, c in stats_data['by_type'].items()) +
        f"\n\n[bold]Storage Path:[/bold] {stats_data['storage_path']}",
        title="Drift Storage Stats",
        border_style="blue",
    ))


@app.command()
def reports(
    type: Optional[str] = typer.Option(None, "--type", "-t", help="Filter by snapshot type"),
    limit: int = typer.Option(10, "--limit", "-n", help="Maximum results"),
    base_dir: Optional[Path] = typer.Option(None, "--dir", help="Storage directory"),
) -> None:
    """List generated drift reports."""
    store = get_store(base_dir)
    snapshot_type = parse_snapshot_type(type) if type else None

    results = store.list_reports(snapshot_type, limit=limit)

    if not results:
        print_info("No reports found")
        return

    table = Table(title="Drift Reports", box=box.SIMPLE)
    table.add_column("ID")
    table.add_column("Type")
    table.add_column("Score")
    table.add_column("Direction")
    table.add_column("Generated")

    for r in results:
        score_str = format_score(r["score"]) if r.get("score") else "-"
        dir_str = format_direction(DriftDirection(r["direction"])) if r.get("direction") else "-"
        table.add_row(
            r["id"][:35],
            r["snapshot_type"],
            score_str,
            dir_str,
            r["generated_at"][:16],
        )

    console.print(table)


@app.command()
def delete(
    snapshot_id: str = typer.Argument(..., help="Snapshot ID to delete"),
    force: bool = typer.Option(False, "--force", "-f", help="Skip confirmation"),
    base_dir: Optional[Path] = typer.Option(None, "--dir", help="Storage directory"),
) -> None:
    """Delete a snapshot."""
    store = get_store(base_dir)

    if not force:
        confirm = typer.confirm(f"Delete snapshot {snapshot_id}?")
        if not confirm:
            raise typer.Exit(0)

    if store.delete_snapshot(snapshot_id):
        print_success(f"Deleted: {snapshot_id}")
    else:
        print_error(f"Snapshot not found: {snapshot_id}")
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
