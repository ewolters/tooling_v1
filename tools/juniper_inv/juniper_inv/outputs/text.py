"""
Text output formatter for terminal display.
"""

from rich.console import Console
from rich.table import Table
from rich.tree import Tree
from rich.panel import Panel

from ..models import Inventory, InventoryDiff
from ..analyzers.stats import InventoryStats, analyze_inventory


class TextOutput:
    """Generates text output for terminal display using Rich."""

    def __init__(self, console: Console | None = None):
        self.console = console or Console()

    def print_inventory(self, inventory: Inventory, verbose: bool = False) -> None:
        """Print inventory summary."""
        stats = analyze_inventory(inventory)

        # Header
        self.console.print()
        self.console.print(
            Panel(
                f"[bold]{inventory.repo.name}[/bold]\n{inventory.repo.path}",
                title="Inventory",
                border_style="blue",
            )
        )

        # Summary table
        summary = Table(title="Summary", show_header=False, box=None)
        summary.add_column("Metric", style="cyan")
        summary.add_column("Value", style="green")

        summary.add_row("Files", str(stats.total_files))
        summary.add_row("Lines", f"{stats.total_lines:,}")
        summary.add_row("Models", str(stats.total_models))
        summary.add_row("Endpoints", str(stats.total_endpoints))
        summary.add_row("Dependencies", str(stats.total_dependencies))
        summary.add_row("Configs", str(stats.total_configs))

        self.console.print(summary)
        self.console.print()

        # Languages
        if stats.languages:
            lang_table = Table(title="Languages")
            lang_table.add_column("Language", style="cyan")
            lang_table.add_column("Files", justify="right")
            lang_table.add_column("Lines", justify="right")
            lang_table.add_column("%", justify="right")

            for lang, ls in sorted(
                stats.languages.items(), key=lambda x: x[1].lines, reverse=True
            ):
                lang_table.add_row(
                    lang, str(ls.files), f"{ls.lines:,}", f"{ls.percentage}%"
                )

            self.console.print(lang_table)
            self.console.print()

        # Frameworks
        if stats.frameworks:
            fw_table = Table(title="Frameworks Detected")
            fw_table.add_column("Framework", style="cyan")
            fw_table.add_column("Models", justify="right")
            fw_table.add_column("Endpoints", justify="right")

            for fw, fs in stats.frameworks.items():
                if fs.models or fs.endpoints:
                    fw_table.add_row(fw, str(fs.models), str(fs.endpoints))

            self.console.print(fw_table)
            self.console.print()

        if verbose:
            self._print_verbose(inventory, stats)

    def _print_verbose(self, inventory: Inventory, stats: InventoryStats) -> None:
        """Print detailed inventory information."""
        # Models
        if inventory.models:
            model_table = Table(title=f"Models ({len(inventory.models)})")
            model_table.add_column("Name", style="cyan")
            model_table.add_column("Location")
            model_table.add_column("Framework")
            model_table.add_column("Fields", justify="right")
            model_table.add_column("Methods", justify="right")

            for model in sorted(inventory.models, key=lambda m: m.name):
                model_table.add_row(
                    model.name,
                    f"{model.location.file}:{model.location.line}",
                    model.framework.value,
                    str(len(model.fields)),
                    str(len(model.methods)),
                )

            self.console.print(model_table)
            self.console.print()

        # Endpoints
        if inventory.endpoints:
            ep_table = Table(title=f"Endpoints ({len(inventory.endpoints)})")
            ep_table.add_column("Method", style="cyan")
            ep_table.add_column("Path")
            ep_table.add_column("Function")
            ep_table.add_column("Location")

            for ep in sorted(inventory.endpoints, key=lambda e: e.path):
                ep_table.add_row(
                    ep.method.value,
                    ep.path,
                    ep.function_name,
                    f"{ep.location.file}:{ep.location.line}",
                )

            self.console.print(ep_table)
            self.console.print()

        # Dependencies
        if inventory.dependencies:
            dep_table = Table(title=f"Dependencies ({len(inventory.dependencies)})")
            dep_table.add_column("Name", style="cyan")
            dep_table.add_column("Version")
            dep_table.add_column("Source")
            dep_table.add_column("Type")

            for dep in sorted(inventory.dependencies, key=lambda d: d.name):
                dep_type = ""
                if dep.is_dev:
                    dep_type = "dev"
                elif dep.is_optional:
                    dep_type = "optional"

                dep_table.add_row(
                    dep.name,
                    dep.version_spec or "-",
                    dep.source,
                    dep_type,
                )

            self.console.print(dep_table)
            self.console.print()

        # Configs with secrets
        if stats.configs_with_secrets:
            self.console.print(
                f"[yellow][!] {stats.configs_with_secrets} config file(s) may contain secrets[/yellow]"
            )
            for config in inventory.configs:
                if config.has_secrets:
                    self.console.print(f"    - {config.path}: {', '.join(config.secret_keys)}")
            self.console.print()

    def print_models(self, inventory: Inventory) -> None:
        """Print just the models."""
        table = Table(title=f"Models ({len(inventory.models)})")
        table.add_column("Name", style="cyan")
        table.add_column("Location")
        table.add_column("Framework")
        table.add_column("Fields", justify="right")
        table.add_column("Bases")

        for model in sorted(inventory.models, key=lambda m: m.name):
            table.add_row(
                model.name,
                f"{model.location.file}:{model.location.line}",
                model.framework.value,
                str(len(model.fields)),
                ", ".join(model.bases) if model.bases else "-",
            )

        self.console.print(table)

    def print_endpoints(self, inventory: Inventory) -> None:
        """Print just the endpoints."""
        table = Table(title=f"Endpoints ({len(inventory.endpoints)})")
        table.add_column("Method", style="cyan")
        table.add_column("Path")
        table.add_column("Function")
        table.add_column("Async")
        table.add_column("Location")

        for ep in sorted(inventory.endpoints, key=lambda e: (e.path, e.method.value)):
            table.add_row(
                ep.method.value,
                ep.path,
                ep.function_name,
                "Yes" if ep.is_async else "No",
                f"{ep.location.file}:{ep.location.line}",
            )

        self.console.print(table)

    def print_dependencies(self, inventory: Inventory) -> None:
        """Print just the dependencies."""
        table = Table(title=f"Dependencies ({len(inventory.dependencies)})")
        table.add_column("Name", style="cyan")
        table.add_column("Version")
        table.add_column("Source")
        table.add_column("Dev", justify="center")
        table.add_column("Optional", justify="center")

        for dep in sorted(inventory.dependencies, key=lambda d: d.name):
            table.add_row(
                dep.name,
                dep.version_spec or "-",
                dep.source,
                "Yes" if dep.is_dev else "",
                "Yes" if dep.is_optional else "",
            )

        self.console.print(table)

    def print_configs(self, inventory: Inventory) -> None:
        """Print configuration files."""
        table = Table(title=f"Configuration Files ({len(inventory.configs)})")
        table.add_column("Path", style="cyan")
        table.add_column("Format")
        table.add_column("Keys", justify="right")
        table.add_column("Secrets", justify="center")

        for config in sorted(inventory.configs, key=lambda c: c.path):
            table.add_row(
                config.path,
                config.format.value,
                str(len(config.keys)),
                "[red]Yes[/red]" if config.has_secrets else "",
            )

        self.console.print(table)

    def print_diff(self, diff: InventoryDiff) -> None:
        """Print inventory comparison."""
        if not diff.has_changes:
            self.console.print("[green]No changes detected[/green]")
            return

        self.console.print(Panel("Inventory Changes", border_style="yellow"))

        # Models
        if diff.added_models:
            self.console.print("[green]+ Added models:[/green]")
            for name in diff.added_models:
                self.console.print(f"    {name}")

        if diff.removed_models:
            self.console.print("[red]- Removed models:[/red]")
            for name in diff.removed_models:
                self.console.print(f"    {name}")

        if diff.modified_models:
            self.console.print("[yellow]~ Modified models:[/yellow]")
            for name in diff.modified_models:
                self.console.print(f"    {name}")

        # Endpoints
        if diff.added_endpoints:
            self.console.print("[green]+ Added endpoints:[/green]")
            for ep in diff.added_endpoints:
                self.console.print(f"    {ep}")

        if diff.removed_endpoints:
            self.console.print("[red]- Removed endpoints:[/red]")
            for ep in diff.removed_endpoints:
                self.console.print(f"    {ep}")

        # Dependencies
        if diff.added_dependencies:
            self.console.print("[green]+ Added dependencies:[/green]")
            for name in diff.added_dependencies:
                self.console.print(f"    {name}")

        if diff.removed_dependencies:
            self.console.print("[red]- Removed dependencies:[/red]")
            for name in diff.removed_dependencies:
                self.console.print(f"    {name}")

        if diff.version_changes:
            self.console.print("[yellow]~ Version changes:[/yellow]")
            for name, (old, new) in diff.version_changes.items():
                self.console.print(f"    {name}: {old} -> {new}")

        # Summary
        self.console.print()
        if diff.file_count_delta:
            sign = "+" if diff.file_count_delta > 0 else ""
            self.console.print(f"Files: {sign}{diff.file_count_delta}")
        if diff.line_count_delta:
            sign = "+" if diff.line_count_delta > 0 else ""
            self.console.print(f"Lines: {sign}{diff.line_count_delta:,}")

    def print_tree(self, inventory: Inventory) -> None:
        """Print inventory as a tree structure."""
        tree = Tree(f"[bold]{inventory.repo.name}[/bold]")

        # Files by directory
        files_tree = tree.add("[cyan]Files[/cyan]")
        dirs: dict[str, list] = {}
        for f in inventory.files:
            parts = f.path.split("/") if "/" in f.path else f.path.split("\\")
            dir_path = "/".join(parts[:-1]) if len(parts) > 1 else "."
            if dir_path not in dirs:
                dirs[dir_path] = []
            dirs[dir_path].append(parts[-1])

        for dir_path in sorted(dirs.keys()):
            dir_node = files_tree.add(f"[blue]{dir_path}/[/blue]")
            for fname in sorted(dirs[dir_path])[:5]:  # Limit files shown
                dir_node.add(fname)
            if len(dirs[dir_path]) > 5:
                dir_node.add(f"... and {len(dirs[dir_path]) - 5} more")

        # Models
        if inventory.models:
            models_tree = tree.add(f"[cyan]Models ({len(inventory.models)})[/cyan]")
            for model in sorted(inventory.models, key=lambda m: m.name)[:10]:
                models_tree.add(f"{model.name} ({model.framework.value})")
            if len(inventory.models) > 10:
                models_tree.add(f"... and {len(inventory.models) - 10} more")

        # Endpoints
        if inventory.endpoints:
            ep_tree = tree.add(f"[cyan]Endpoints ({len(inventory.endpoints)})[/cyan]")
            for ep in sorted(inventory.endpoints, key=lambda e: e.path)[:10]:
                ep_tree.add(f"{ep.method.value} {ep.path}")
            if len(inventory.endpoints) > 10:
                ep_tree.add(f"... and {len(inventory.endpoints) - 10} more")

        # Dependencies
        if inventory.dependencies:
            deps_tree = tree.add(f"[cyan]Dependencies ({len(inventory.dependencies)})[/cyan]")
            for dep in sorted(inventory.dependencies, key=lambda d: d.name)[:10]:
                deps_tree.add(f"{dep.name} {dep.version_spec or ''}")
            if len(inventory.dependencies) > 10:
                deps_tree.add(f"... and {len(inventory.dependencies) - 10} more")

        self.console.print(tree)
