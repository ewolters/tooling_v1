"""
CLI for Juniper Migrate.

Commands:
- plan: Preview changes without applying
- apply: Apply a migration
- rollback: Restore from backup
- status: Show backup status
- validate: Check file syntax
- init: Create example YAML files
"""

from __future__ import annotations
from pathlib import Path
from typing import Optional
import json

import typer
from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table
from rich.markdown import Markdown

from .models import ChangeSet, MigrationPlan
from .executor import MigrateExecutor

app = typer.Typer(
    name="juniper-migrate",
    help="Safe Python code migration tool with AST editing, backup, and rollback.",
    no_args_is_help=True,
)

console = Console()


def print_success(msg: str) -> None:
    console.print(f"[green][+][/green] {msg}")


def print_error(msg: str) -> None:
    console.print(f"[red][x][/red] {msg}")


def print_warning(msg: str) -> None:
    console.print(f"[yellow][!][/yellow] {msg}")


def print_info(msg: str) -> None:
    console.print(f"[blue][i][/blue] {msg}")


def show_plan(plan: MigrationPlan) -> None:
    """Display a migration plan."""
    console.print()
    console.print(Panel(
        f"[bold]{plan.change_set.id}[/bold]\n{plan.change_set.description}",
        title="Migration Plan",
        border_style="blue",
    ))

    console.print(f"\n[dim]Target:[/dim] {plan.target_file}")

    if plan.errors:
        console.print("\n[red]Errors:[/red]")
        for error in plan.errors:
            print_error(error)
        return

    # Show changes
    console.print("\n[bold]Changes to apply:[/bold]")
    table = Table(show_header=True)
    table.add_column("#", style="dim")
    table.add_column("Type", style="cyan")
    table.add_column("Description")
    table.add_column("Line", justify="right")
    table.add_column("Status")

    for i, (change, edit) in enumerate(zip(plan.change_set.changes, plan.edits), 1):
        status = "[green][+][/green]" if edit.success else f"[red][x] {edit.error}[/red]"
        line = str(edit.line_number) if edit.line_number else "-"
        table.add_row(
            str(i),
            change.change_type.value,
            change.description,
            line,
            status,
        )

    console.print(table)

    # Show preview of changes
    if plan.preview:
        console.print("\n[bold]Preview of modified file:[/bold]")
        preview = plan.preview
        if len(preview) > 3000:
            preview = preview[:3000] + "\n... (truncated)"
        console.print(Syntax(preview, "python", line_numbers=True, theme="monokai"))


@app.command()
def plan(
    yaml_file: Path = typer.Argument(..., help="YAML file with change specification"),
    project_root: Optional[Path] = typer.Option(None, "--root", "-r", help="Project root directory"),
) -> None:
    """
    Preview a migration without applying changes.

    Shows what changes would be made and validates the plan.
    """
    if not yaml_file.exists():
        print_error(f"File not found: {yaml_file}")
        raise typer.Exit(1)

    try:
        change_set = ChangeSet.from_file(yaml_file)
    except Exception as e:
        print_error(f"Failed to parse YAML: {e}")
        raise typer.Exit(1)

    executor = MigrateExecutor(project_root or Path.cwd())
    migration_plan = executor.plan(change_set)

    show_plan(migration_plan)

    if migration_plan.is_valid:
        print_success("Plan is valid and ready to apply")
        console.print("\n[dim]Run with 'juniper-migrate apply' to apply changes[/dim]")
    else:
        print_error("Plan has errors - cannot apply")
        raise typer.Exit(1)


@app.command()
def apply(
    yaml_file: Path = typer.Argument(..., help="YAML file with change specification"),
    project_root: Optional[Path] = typer.Option(None, "--root", "-r", help="Project root directory"),
    dry_run: bool = typer.Option(False, "--dry-run", "-n", help="Show what would happen without making changes"),
    skip_backup: bool = typer.Option(False, "--no-backup", help="Skip creating backup (use with caution)"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation prompt"),
) -> None:
    """
    Apply a migration from a YAML specification.

    Creates a backup before making changes.
    """
    if not yaml_file.exists():
        print_error(f"File not found: {yaml_file}")
        raise typer.Exit(1)

    try:
        change_set = ChangeSet.from_file(yaml_file)
    except Exception as e:
        print_error(f"Failed to parse YAML: {e}")
        raise typer.Exit(1)

    executor = MigrateExecutor(project_root or Path.cwd())
    migration_plan = executor.plan(change_set)

    show_plan(migration_plan)

    if not migration_plan.is_valid:
        print_error("Plan has errors - cannot apply")
        raise typer.Exit(1)

    if dry_run:
        print_info("Dry run - no changes made")
        return

    if not yes:
        if skip_backup:
            print_warning("Backup is disabled!")
        confirm = typer.confirm("\nApply these changes?")
        if not confirm:
            print_info("Cancelled")
            raise typer.Exit(0)

    result = executor.apply(migration_plan, dry_run=False, skip_backup=skip_backup)

    if result.success:
        print_success(f"Migration applied successfully")
        if migration_plan.backup_path:
            print_info(f"Backup created: {migration_plan.backup_path}")
    else:
        print_error(f"Migration failed: {result.error}")
        if result.rolled_back:
            print_warning("Changes were rolled back")
        raise typer.Exit(1)


@app.command()
def rollback(
    backup_file: Path = typer.Argument(..., help="Backup file to restore from"),
    target_file: Optional[Path] = typer.Option(None, "--target", "-t", help="Target file to restore (auto-detected if not specified)"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation prompt"),
) -> None:
    """
    Restore a file from backup.
    """
    if not backup_file.exists():
        print_error(f"Backup file not found: {backup_file}")
        raise typer.Exit(1)

    # Try to detect target file from backup name
    if not target_file:
        # Backup names are like: filename_20240101_120000.py.bak
        stem = backup_file.stem  # filename_20240101_120000.py
        if stem.endswith(".py"):
            parts = stem.rsplit("_", 2)
            if len(parts) >= 3:
                original_name = parts[0] + ".py"
                # Try to find it relative to backup dir
                target_file = backup_file.parent / original_name
                if not target_file.exists():
                    print_error("Could not auto-detect target file. Use --target to specify.")
                    raise typer.Exit(1)
            else:
                print_error("Could not parse backup filename. Use --target to specify.")
                raise typer.Exit(1)
        else:
            print_error("Could not auto-detect target file. Use --target to specify.")
            raise typer.Exit(1)

    print_info(f"Restore: {backup_file}")
    print_info(f"     To: {target_file}")

    if not yes:
        confirm = typer.confirm("\nRestore from backup?")
        if not confirm:
            print_info("Cancelled")
            raise typer.Exit(0)

    executor = MigrateExecutor()
    if executor.rollback(backup_file, target_file):
        print_success("Restored successfully")
    else:
        print_error("Rollback failed")
        raise typer.Exit(1)


@app.command()
def status(
    project_root: Optional[Path] = typer.Option(None, "--root", "-r", help="Project root directory"),
    json_output: bool = typer.Option(False, "--json", help="Output as JSON"),
) -> None:
    """
    Show backup status and recent migrations.
    """
    executor = MigrateExecutor(project_root or Path.cwd())
    status_data = executor.status()

    if json_output:
        console.print(json.dumps(status_data, indent=2))
        return

    console.print(Panel(
        f"Backup directory: {status_data['backup_dir']}\n"
        f"Total backups: {status_data['backup_count']}",
        title="Migration Status",
        border_style="blue",
    ))

    if status_data['recent_backups']:
        console.print("\n[bold]Recent backups:[/bold]")
        table = Table(show_header=True)
        table.add_column("File", style="cyan")
        table.add_column("Modified", style="dim")
        table.add_column("Size", justify="right")

        for backup in status_data['recent_backups']:
            table.add_row(
                Path(backup['path']).name,
                backup['modified'],
                f"{backup['size']:,} bytes",
            )

        console.print(table)
    else:
        print_info("No backups found")


@app.command()
def validate(
    file_path: Path = typer.Argument(..., help="Python file to validate"),
) -> None:
    """
    Validate that a Python file has valid syntax.
    """
    if not file_path.exists():
        print_error(f"File not found: {file_path}")
        raise typer.Exit(1)

    executor = MigrateExecutor()
    is_valid, errors = executor.validate_file(file_path)

    if is_valid:
        print_success(f"File is valid: {file_path}")
    else:
        print_error(f"File has syntax errors:")
        for error in errors:
            console.print(f"  {error}")
        raise typer.Exit(1)


@app.command()
def cleanup(
    project_root: Optional[Path] = typer.Option(None, "--root", "-r", help="Project root directory"),
    keep: int = typer.Option(10, "--keep", "-k", help="Number of recent backups to keep"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation prompt"),
) -> None:
    """
    Remove old backup files.
    """
    executor = MigrateExecutor(project_root or Path.cwd())
    backups = executor.list_backups()

    if len(backups) <= keep:
        print_info(f"Only {len(backups)} backups exist, nothing to clean up")
        return

    to_remove = len(backups) - keep
    print_info(f"Will remove {to_remove} old backups (keeping {keep} most recent)")

    if not yes:
        confirm = typer.confirm("\nProceed with cleanup?")
        if not confirm:
            print_info("Cancelled")
            raise typer.Exit(0)

    removed = executor.cleanup_backups(keep)
    print_success(f"Removed {removed} backup files")


@app.command()
def init(
    output_dir: Path = typer.Option(Path("."), "--output", "-o", help="Output directory for example files"),
) -> None:
    """
    Create example YAML migration files.
    """
    examples = {
        "add_field.yaml": '''# Example: Add a field to an existing class
id: add-status-field
description: Add a status field to the User model
target_file: models.py

changes:
  - id: add-status
    change_type: add_field
    description: Add status field with default value
    target_class: User
    field:
      name: status
      field_type: str
      default: '"active"'
      nullable: false
''',
        "add_class.yaml": '''# Example: Add a new class
id: add-config-class
description: Add a new configuration dataclass
target_file: config.py

changes:
  - id: add-settings-class
    change_type: add_class
    description: Add AppSettings dataclass
    class_spec:
      name: AppSettings
      bases: []
      decorators:
        - dataclass
      docstring: Application settings with defaults.
      style: dataclass
      fields:
        - name: debug
          field_type: bool
          default: "False"
        - name: database_url
          field_type: str
          default: '"sqlite:///app.db"'
        - name: api_key
          field_type: Optional[str]
          nullable: true
''',
        "rename_field.yaml": '''# Example: Rename a field
id: rename-field
description: Rename 'name' to 'full_name' in User model
target_file: models.py

changes:
  - id: rename-name-field
    change_type: rename_field
    description: Rename name to full_name for clarity
    target_class: User
    old_name: name
    new_name: full_name
''',
        "add_method.yaml": '''# Example: Add a method to a class
id: add-method
description: Add a validation method to User
target_file: models.py

changes:
  - id: add-validate-email
    change_type: add_method
    description: Add email validation method
    target_class: User
    method:
      name: validate_email
      args:
        - "self"
      return_type: bool
      body: |
        import re
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}$'
        return bool(re.match(pattern, self.email))
      docstring: Validate the email format.
''',
    }

    output_dir.mkdir(parents=True, exist_ok=True)

    for filename, content in examples.items():
        filepath = output_dir / filename
        filepath.write_text(content, encoding="utf-8")
        print_success(f"Created: {filepath}")

    console.print("\n[dim]Edit these files and run 'juniper-migrate plan <file>' to preview changes[/dim]")


if __name__ == "__main__":
    app()
