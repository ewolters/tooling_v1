"""
CLI for Juniper Inv.

Commands:
- collect: Gather inventory from a codebase
- show: Display inventory information
- compare: Compare two inventory snapshots
- snapshot: Save/load inventory snapshots
- stats: Show detailed statistics
"""

from pathlib import Path
from typing import Optional
from datetime import datetime
import json

import typer
from rich.console import Console

from juniperware.cli import create_app, print_success, print_error, print_info

from .models import Inventory, Snapshot
from .collectors import (
    FileCollector,
    ModelCollector,
    EndpointCollector,
    ConfigCollector,
    DependencyCollector,
    RepoCollector,
)
from .analyzers.diff import InventoryDiffer
from .analyzers.stats import analyze_inventory
from .outputs.text import TextOutput
from .outputs.json_output import JsonOutput
from .outputs.markdown import MarkdownOutput

app = create_app("juniper-inv", help="Deep inventory and structural census tool for codebases")
console = Console()


@app.callback()
def main(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show detailed output"),
) -> None:
    """Juniper Inv - Know what you have."""
    pass


@app.command()
def collect(
    path: Path = typer.Argument(".", help="Path to the codebase"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Save to JSON file"),
    format: str = typer.Option("text", "--format", "-f", help="Output format: text, json, markdown"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show detailed output"),
    include_files: bool = typer.Option(False, "--include-files", help="Include full file list in output"),
) -> None:
    """Collect inventory from a codebase."""
    path = path.resolve()
    if not path.exists():
        print_error(f"Path does not exist: {path}")
        raise typer.Exit(1)

    print_info(f"Collecting inventory from {path}...")

    # Collect from all sources
    repo = RepoCollector(path).collect()
    files = FileCollector(path).collect()
    models = ModelCollector(path).collect()
    endpoints = EndpointCollector(path).collect()
    configs = ConfigCollector(path).collect()
    dependencies = DependencyCollector(path).collect()

    inventory = Inventory(
        repo=repo,
        files=files,
        models=models,
        endpoints=endpoints,
        configs=configs,
        dependencies=dependencies,
    )

    # Output
    if output:
        json_out = JsonOutput(include_files=include_files)
        json_out.save_inventory(inventory, output)
        print_success(f"Inventory saved to {output}")
    else:
        if format == "json":
            json_out = JsonOutput(include_files=include_files)
            console.print(json_out.format_inventory(inventory))
        elif format == "markdown":
            md_out = MarkdownOutput()
            console.print(md_out.format_inventory(inventory))
        else:
            text_out = TextOutput(console)
            text_out.print_inventory(inventory, verbose=verbose)


@app.command()
def models(
    path: Path = typer.Argument(".", help="Path to the codebase"),
    framework: Optional[str] = typer.Option(None, "--framework", "-fw", help="Filter by framework"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Save to JSON file"),
) -> None:
    """List all models/classes in a codebase."""
    path = path.resolve()
    if not path.exists():
        print_error(f"Path does not exist: {path}")
        raise typer.Exit(1)

    print_info(f"Scanning for models in {path}...")

    collector = ModelCollector(path)
    models_list = collector.collect()

    if framework:
        from .models import Framework
        try:
            fw = Framework(framework.lower())
            models_list = [m for m in models_list if m.framework == fw]
        except ValueError:
            print_error(f"Unknown framework: {framework}")
            raise typer.Exit(1)

    if output:
        data = [m.to_dict() for m in models_list]
        output.write_text(json.dumps(data, indent=2), encoding="utf-8")
        print_success(f"Saved {len(models_list)} models to {output}")
    else:
        repo = RepoCollector(path).collect()
        inventory = Inventory(repo=repo, models=models_list)
        TextOutput(console).print_models(inventory)


@app.command()
def endpoints(
    path: Path = typer.Argument(".", help="Path to the codebase"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Save to JSON file"),
) -> None:
    """List all API endpoints in a codebase."""
    path = path.resolve()
    if not path.exists():
        print_error(f"Path does not exist: {path}")
        raise typer.Exit(1)

    print_info(f"Scanning for endpoints in {path}...")

    collector = EndpointCollector(path)
    endpoints_list = collector.collect()

    if output:
        data = [e.to_dict() for e in endpoints_list]
        output.write_text(json.dumps(data, indent=2), encoding="utf-8")
        print_success(f"Saved {len(endpoints_list)} endpoints to {output}")
    else:
        repo = RepoCollector(path).collect()
        inventory = Inventory(repo=repo, endpoints=endpoints_list)
        TextOutput(console).print_endpoints(inventory)


@app.command()
def deps(
    path: Path = typer.Argument(".", help="Path to the codebase"),
    dev: bool = typer.Option(False, "--dev", "-d", help="Show only dev dependencies"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Save to JSON file"),
) -> None:
    """List all dependencies in a codebase."""
    path = path.resolve()
    if not path.exists():
        print_error(f"Path does not exist: {path}")
        raise typer.Exit(1)

    print_info(f"Scanning for dependencies in {path}...")

    collector = DependencyCollector(path)
    deps_list = collector.collect()

    if dev:
        deps_list = [d for d in deps_list if d.is_dev]

    if output:
        data = [d.to_dict() for d in deps_list]
        output.write_text(json.dumps(data, indent=2), encoding="utf-8")
        print_success(f"Saved {len(deps_list)} dependencies to {output}")
    else:
        repo = RepoCollector(path).collect()
        inventory = Inventory(repo=repo, dependencies=deps_list)
        TextOutput(console).print_dependencies(inventory)


@app.command()
def configs(
    path: Path = typer.Argument(".", help="Path to the codebase"),
    secrets: bool = typer.Option(False, "--secrets", "-s", help="Show only files with potential secrets"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Save to JSON file"),
) -> None:
    """List configuration files in a codebase."""
    path = path.resolve()
    if not path.exists():
        print_error(f"Path does not exist: {path}")
        raise typer.Exit(1)

    print_info(f"Scanning for config files in {path}...")

    collector = ConfigCollector(path)
    configs_list = collector.collect()

    if secrets:
        configs_list = [c for c in configs_list if c.has_secrets]

    if output:
        data = [c.to_dict() for c in configs_list]
        output.write_text(json.dumps(data, indent=2), encoding="utf-8")
        print_success(f"Saved {len(configs_list)} configs to {output}")
    else:
        repo = RepoCollector(path).collect()
        inventory = Inventory(repo=repo, configs=configs_list)
        TextOutput(console).print_configs(inventory)


@app.command()
def compare(
    before: Path = typer.Argument(..., help="Path to baseline inventory JSON"),
    after: Path = typer.Argument(..., help="Path to current inventory JSON"),
    format: str = typer.Option("text", "--format", "-f", help="Output format: text, json, markdown"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Save to file"),
) -> None:
    """Compare two inventory snapshots."""
    if not before.exists():
        print_error(f"Baseline file not found: {before}")
        raise typer.Exit(1)
    if not after.exists():
        print_error(f"Current file not found: {after}")
        raise typer.Exit(1)

    json_io = JsonOutput()
    before_inv = json_io.load_inventory(before)
    after_inv = json_io.load_inventory(after)

    differ = InventoryDiffer()
    diff = differ.diff(before_inv, after_inv)

    if format == "json":
        result = json_io.format_diff(diff)
    elif format == "markdown":
        result = MarkdownOutput().format_diff(diff)
    else:
        TextOutput(console).print_diff(diff)
        return

    if output:
        output.write_text(result, encoding="utf-8")
        print_success(f"Diff saved to {output}")
    else:
        console.print(result)


@app.command()
def stats(
    path: Path = typer.Argument(".", help="Path to codebase or inventory JSON"),
    format: str = typer.Option("text", "--format", "-f", help="Output format: text, json"),
) -> None:
    """Show detailed statistics for a codebase."""
    path = path.resolve()

    if path.suffix == ".json" and path.is_file():
        # Load from snapshot
        json_io = JsonOutput()
        inventory = json_io.load_inventory(path)
    else:
        # Collect fresh
        if not path.exists():
            print_error(f"Path does not exist: {path}")
            raise typer.Exit(1)

        print_info(f"Collecting statistics from {path}...")

        repo = RepoCollector(path).collect()
        files = FileCollector(path).collect()
        models = ModelCollector(path).collect()
        endpoints = EndpointCollector(path).collect()
        configs = ConfigCollector(path).collect()
        dependencies = DependencyCollector(path).collect()

        inventory = Inventory(
            repo=repo,
            files=files,
            models=models,
            endpoints=endpoints,
            configs=configs,
            dependencies=dependencies,
        )

    stats_data = analyze_inventory(inventory)

    if format == "json":
        console.print(json.dumps(stats_data.to_dict(), indent=2))
    else:
        TextOutput(console).print_inventory(inventory, verbose=True)


@app.command()
def tree(
    path: Path = typer.Argument(".", help="Path to the codebase"),
) -> None:
    """Show inventory as a tree structure."""
    path = path.resolve()
    if not path.exists():
        print_error(f"Path does not exist: {path}")
        raise typer.Exit(1)

    print_info(f"Building inventory tree for {path}...")

    repo = RepoCollector(path).collect()
    files = FileCollector(path).collect()
    models = ModelCollector(path).collect()
    endpoints = EndpointCollector(path).collect()
    dependencies = DependencyCollector(path).collect()

    inventory = Inventory(
        repo=repo,
        files=files,
        models=models,
        endpoints=endpoints,
        dependencies=dependencies,
    )

    TextOutput(console).print_tree(inventory)


@app.command()
def snapshot(
    path: Path = typer.Argument(".", help="Path to the codebase"),
    name: str = typer.Option(None, "--name", "-n", help="Snapshot name"),
    output: Path = typer.Option(None, "--output", "-o", help="Output file"),
    tags: str = typer.Option("", "--tags", "-t", help="Comma-separated tags"),
    notes: str = typer.Option(None, "--notes", help="Notes about this snapshot"),
) -> None:
    """Save a named inventory snapshot."""
    path = path.resolve()
    if not path.exists():
        print_error(f"Path does not exist: {path}")
        raise typer.Exit(1)

    print_info(f"Creating snapshot of {path}...")

    # Collect full inventory
    repo = RepoCollector(path).collect()
    files = FileCollector(path).collect()
    models = ModelCollector(path).collect()
    endpoints = EndpointCollector(path).collect()
    configs = ConfigCollector(path).collect()
    dependencies = DependencyCollector(path).collect()

    inventory = Inventory(
        repo=repo,
        files=files,
        models=models,
        endpoints=endpoints,
        configs=configs,
        dependencies=dependencies,
    )

    # Create snapshot
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    snapshot_id = f"{repo.name}_{timestamp}"
    snapshot_name = name or f"{repo.name} @ {timestamp}"

    snapshot_obj = Snapshot(
        id=snapshot_id,
        name=snapshot_name,
        inventory=inventory,
        tags=[t.strip() for t in tags.split(",") if t.strip()],
        notes=notes,
    )

    # Save
    output_path = output or Path(f"{snapshot_id}.json")
    json_io = JsonOutput(include_files=True)
    output_path.write_text(json_io.format_snapshot(snapshot_obj), encoding="utf-8")

    print_success(f"Snapshot saved: {output_path}")
    console.print(f"  ID: {snapshot_id}")
    console.print(f"  Name: {snapshot_name}")
    console.print(f"  Models: {len(models)}")
    console.print(f"  Endpoints: {len(endpoints)}")
    console.print(f"  Dependencies: {len(dependencies)}")


if __name__ == "__main__":
    app()
