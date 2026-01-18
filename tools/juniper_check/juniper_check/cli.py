"""
CLI for Juniper Check - pre-commit and CI hooks.

Commands:
- run: Run checks on files
- install: Install git hooks
- uninstall: Remove git hooks
- init: Create config file
- status: Show hook status
"""

from pathlib import Path
from typing import Optional
import json
import subprocess
import stat

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from juniperware.cli import create_app, print_success, print_error, print_warning, print_info

from .models import (
    CheckConfig,
    HookConfig,
    HookType,
    CheckStatus,
    CheckSeverity,
)
from .hooks import PreCommitHook, PrePushHook, CommitMsgHook

app = create_app("juniper-check", help="Pre-commit and CI hooks - tie audit rules to git workflows")
console = Console()


def find_repo_root(path: Path) -> Optional[Path]:
    """Find git repository root."""
    current = path.resolve()
    while current != current.parent:
        if (current / ".git").exists():
            return current
        current = current.parent
    return None


def load_config(path: Path) -> CheckConfig:
    """Load configuration from various sources."""
    # Try various config file locations
    config_files = [
        path / ".juniper-check.yaml",
        path / ".juniper-check.yml",
        path / ".juniper-check.json",
        path / "juniper-check.yaml",
        path / "juniper-check.yml",
        path / "pyproject.toml",
    ]

    for config_file in config_files:
        if config_file.exists():
            return CheckConfig.load(config_file)

    return CheckConfig()


@app.callback()
def main(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show verbose output"),
) -> None:
    """Juniper Check - Pre-commit and CI hooks."""
    pass


@app.command()
def run(
    hook: str = typer.Argument("pre-commit", help="Hook to run: pre-commit, pre-push, commit-msg"),
    path: Path = typer.Option(".", "--path", "-p", help="Repository path"),
    files: Optional[str] = typer.Option(None, "--files", "-f", help="Comma-separated list of files to check"),
    message: Optional[str] = typer.Option(None, "--message", "-m", help="Commit message (for commit-msg hook)"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Save results to JSON file"),
    fail_fast: bool = typer.Option(False, "--fail-fast", help="Stop on first failure"),
    ci: bool = typer.Option(False, "--ci", help="CI mode - stricter output"),
) -> None:
    """Run checks as if triggered by a git hook.

    Examples:
        juniper-check run pre-commit
        juniper-check run pre-commit --files "src/main.py,src/utils.py"
        juniper-check run commit-msg --message "feat: add new feature"
    """
    # Find repo root
    repo_path = find_repo_root(path)
    if not repo_path:
        print_error("Not a git repository")
        raise typer.Exit(1)

    # Load config
    config = load_config(repo_path)
    config.ci_mode = ci

    # Parse files
    file_list = None
    if files:
        file_list = [repo_path / f.strip() for f in files.split(",")]

    # Get the right hook
    hook_lower = hook.lower()
    hook_configs = {
        "pre-commit": (PreCommitHook, config.pre_commit),
        "pre-push": (PrePushHook, config.pre_push),
        "commit-msg": (CommitMsgHook, config.commit_msg),
    }

    if hook_lower not in hook_configs:
        print_error(f"Unknown hook: {hook}")
        print_info("Available hooks: pre-commit, pre-push, commit-msg")
        raise typer.Exit(1)

    hook_cls, hook_config = hook_configs[hook_lower]
    hook_config.fail_fast = fail_fast

    # Create and run hook
    hook_instance = hook_cls(hook_config, repo_path)

    if hook_lower == "commit-msg":
        result = hook_instance.run(message=message)
    else:
        result = hook_instance.run(files=file_list)

    # Display results
    _display_results(result, ci)

    # Save output
    if output:
        output.write_text(result.to_json(), encoding="utf-8")
        print_info(f"Results saved to {output}")

    # Exit with appropriate code
    if not result.passed:
        raise typer.Exit(1)


@app.command()
def install(
    path: Path = typer.Option(".", "--path", "-p", help="Repository path"),
    hooks: Optional[str] = typer.Option(None, "--hooks", help="Comma-separated hooks to install (default: all)"),
    force: bool = typer.Option(False, "--force", "-f", help="Overwrite existing hooks"),
) -> None:
    """Install git hooks.

    Examples:
        juniper-check install
        juniper-check install --hooks pre-commit,pre-push
    """
    repo_path = find_repo_root(path)
    if not repo_path:
        print_error("Not a git repository")
        raise typer.Exit(1)

    hooks_dir = repo_path / ".git" / "hooks"
    hooks_dir.mkdir(exist_ok=True)

    # Determine which hooks to install
    all_hooks = ["pre-commit", "pre-push", "commit-msg"]
    if hooks:
        hooks_to_install = [h.strip() for h in hooks.split(",")]
    else:
        hooks_to_install = all_hooks

    installed = []
    for hook_name in hooks_to_install:
        if hook_name not in all_hooks:
            print_warning(f"Unknown hook: {hook_name}")
            continue

        hook_path = hooks_dir / hook_name

        # Check if exists
        if hook_path.exists() and not force:
            print_warning(f"Hook {hook_name} already exists (use --force to overwrite)")
            continue

        # Create hook script
        script = _generate_hook_script(hook_name)
        hook_path.write_text(script, encoding="utf-8")

        # Make executable
        hook_path.chmod(hook_path.stat().st_mode | stat.S_IEXEC)

        installed.append(hook_name)

    if installed:
        print_success(f"Installed hooks: {', '.join(installed)}")
    else:
        print_info("No hooks installed")


@app.command()
def uninstall(
    path: Path = typer.Option(".", "--path", "-p", help="Repository path"),
    hooks: Optional[str] = typer.Option(None, "--hooks", help="Comma-separated hooks to remove (default: all)"),
) -> None:
    """Remove installed git hooks.

    Examples:
        juniper-check uninstall
        juniper-check uninstall --hooks pre-commit
    """
    repo_path = find_repo_root(path)
    if not repo_path:
        print_error("Not a git repository")
        raise typer.Exit(1)

    hooks_dir = repo_path / ".git" / "hooks"

    all_hooks = ["pre-commit", "pre-push", "commit-msg"]
    if hooks:
        hooks_to_remove = [h.strip() for h in hooks.split(",")]
    else:
        hooks_to_remove = all_hooks

    removed = []
    for hook_name in hooks_to_remove:
        hook_path = hooks_dir / hook_name

        if hook_path.exists():
            # Check if it's our hook
            content = hook_path.read_text(encoding="utf-8")
            if "juniper-check" in content:
                hook_path.unlink()
                removed.append(hook_name)
            else:
                print_warning(f"Hook {hook_name} was not installed by juniper-check")

    if removed:
        print_success(f"Removed hooks: {', '.join(removed)}")
    else:
        print_info("No hooks removed")


@app.command()
def init(
    path: Path = typer.Option(".", "--path", "-p", help="Repository path"),
    format: str = typer.Option("yaml", "--format", "-f", help="Config format: yaml, json, toml"),
) -> None:
    """Create a config file with defaults.

    Examples:
        juniper-check init
        juniper-check init --format json
    """
    repo_path = find_repo_root(path)
    if not repo_path:
        repo_path = path.resolve()

    # Determine output file
    extensions = {"yaml": ".yaml", "yml": ".yml", "json": ".json", "toml": ".toml"}
    ext = extensions.get(format.lower(), ".yaml")
    config_path = repo_path / f".juniper-check{ext}"

    if config_path.exists():
        print_warning(f"Config already exists: {config_path}")
        raise typer.Exit(1)

    # Create default config
    config = CheckConfig()
    config.save(config_path)

    print_success(f"Created config: {config_path}")


@app.command()
def status(
    path: Path = typer.Option(".", "--path", "-p", help="Repository path"),
) -> None:
    """Show status of installed hooks and configuration."""
    repo_path = find_repo_root(path)
    if not repo_path:
        print_error("Not a git repository")
        raise typer.Exit(1)

    hooks_dir = repo_path / ".git" / "hooks"
    config = load_config(repo_path)

    # Check installed hooks
    all_hooks = ["pre-commit", "pre-push", "commit-msg"]

    table = Table(title="Git Hooks Status")
    table.add_column("Hook", style="cyan")
    table.add_column("Installed")
    table.add_column("Enabled")
    table.add_column("Checks")

    hook_configs = {
        "pre-commit": config.pre_commit,
        "pre-push": config.pre_push,
        "commit-msg": config.commit_msg,
    }

    for hook_name in all_hooks:
        hook_path = hooks_dir / hook_name
        installed = "No"

        if hook_path.exists():
            content = hook_path.read_text(encoding="utf-8")
            if "juniper-check" in content:
                installed = "[green]Yes[/green]"
            else:
                installed = "[yellow]Other[/yellow]"

        hook_config = hook_configs[hook_name]
        enabled = "[green]Yes[/green]" if hook_config.enabled else "[red]No[/red]"
        checks = ", ".join(hook_config.checks[:3]) if hook_config.checks else "default"

        table.add_row(hook_name, installed, enabled, checks)

    console.print(table)

    # Show config file location
    config_files = [
        repo_path / ".juniper-check.yaml",
        repo_path / ".juniper-check.yml",
        repo_path / ".juniper-check.json",
        repo_path / "pyproject.toml",
    ]

    for cf in config_files:
        if cf.exists():
            print_info(f"Config: {cf}")
            break
    else:
        print_info("Config: (defaults)")


@app.command()
def check(
    path: Path = typer.Argument(".", help="Path to check"),
    checks: Optional[str] = typer.Option(None, "--checks", "-c", help="Comma-separated checks to run"),
    severity: str = typer.Option("warning", "--severity", "-s", help="Minimum severity: error, warning, info"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Save results to JSON"),
) -> None:
    """Run checks on specific files or directories.

    Examples:
        juniper-check check src/
        juniper-check check src/main.py --checks python-syntax,security
    """
    path = path.resolve()

    # Find repo root
    repo_path = find_repo_root(path)
    if not repo_path:
        repo_path = path if path.is_dir() else path.parent

    # Get files
    if path.is_file():
        files = [path]
    else:
        files = list(path.rglob("*.py"))

    if not files:
        print_warning("No files to check")
        raise typer.Exit(0)

    # Create hook config
    hook_config = HookConfig(
        checks=checks.split(",") if checks else [],
        severity_threshold=CheckSeverity(severity.lower()),
    )

    # Run checks
    hook = PreCommitHook(hook_config, repo_path)
    result = hook.run(files=files)

    _display_results(result, ci=False)

    if output:
        output.write_text(result.to_json(), encoding="utf-8")

    if not result.passed:
        raise typer.Exit(1)


def _display_results(result, ci: bool = False) -> None:
    """Display check results."""
    if ci:
        # CI mode - simple output
        for r in result.results:
            if r.status == CheckStatus.FAILED:
                file_info = f"{r.file_path}:{r.line}" if r.file_path else ""
                print(f"::error file={file_info}::{r.name}: {r.message}")
            elif r.status == CheckStatus.PASSED and r.message:
                print(f"PASS: {r.name}")
        return

    # Rich output
    passed = [r for r in result.results if r.status == CheckStatus.PASSED]
    failed = [r for r in result.results if r.status == CheckStatus.FAILED]
    skipped = [r for r in result.results if r.status == CheckStatus.SKIPPED]

    # Summary
    summary = f"""
Files checked: {result.files_checked}
Passed: {len(passed)}
Failed: {len(failed)}
Skipped: {len(skipped)}
Duration: {result.duration_ms:.0f}ms
    """.strip()

    border_style = "green" if result.passed else "red"
    console.print(Panel(summary, title=f"{result.hook_type.value} Results", border_style=border_style))

    # Show failures
    if failed:
        console.print("\n[red bold]Failures:[/red bold]")
        for r in failed:
            severity_color = {"error": "red", "warning": "yellow", "info": "blue"}.get(r.severity.value, "white")
            console.print(f"  [{severity_color}]{r.severity.value.upper()}[/{severity_color}] {r.name}")
            if r.message:
                console.print(f"    {r.message}")
            if r.file_path:
                loc = f"{r.file_path}"
                if r.line:
                    loc += f":{r.line}"
                console.print(f"    [dim]{loc}[/dim]")
            if r.details:
                for detail in r.details[:3]:
                    console.print(f"    [dim]- {detail}[/dim]")

    if result.passed:
        print_success("All checks passed!")


def _generate_hook_script(hook_name: str) -> str:
    """Generate hook script content."""
    return f'''#!/bin/sh
# Juniper Check - {hook_name} hook
# Installed by juniper-check

# Run juniper-check
juniper-check run {hook_name}

# Exit with the same code
exit $?
'''


if __name__ == "__main__":
    app()
