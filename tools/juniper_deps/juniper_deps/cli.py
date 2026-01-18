"""
CLI for Juniper Deps.

Commands:
- audit: Full dependency audit (outdated, vulnerabilities, licenses)
- outdated: Check for outdated packages
- vulnerabilities: Check for known vulnerabilities
- licenses: Check license compatibility
- list: List all dependencies
- tree: Show dependency tree
"""

from pathlib import Path
from typing import Optional
import json
import re

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn

from juniperware.cli import create_app, print_success, print_error, print_warning, print_info

from .models import Dependency, DependencyCheck, CheckResult, CheckSeverity, CheckType
from .checkers import PyPIChecker, OutdatedChecker, VulnerabilityChecker, LicenseChecker, InstalledChecker

app = create_app("juniper-deps", help="Dependency auditing tool - find outdated, vulnerable, and problematic packages")
console = Console()


def parse_dependencies(path: Path) -> list[Dependency]:
    """Parse dependencies from project files."""
    deps: dict[str, Dependency] = {}

    # Check pyproject.toml
    pyproject = path / "pyproject.toml"
    if pyproject.exists():
        try:
            import toml
            data = toml.loads(pyproject.read_text(encoding="utf-8"))

            # Standard dependencies
            for dep_str in data.get("project", {}).get("dependencies", []):
                dep = _parse_requirement(dep_str)
                if dep:
                    dep.source = "pyproject.toml"
                    deps[dep.name] = dep

            # Optional dependencies
            for group, group_deps in data.get("project", {}).get("optional-dependencies", {}).items():
                is_dev = group in ("dev", "test", "testing", "development")
                for dep_str in group_deps:
                    dep = _parse_requirement(dep_str)
                    if dep:
                        dep.source = f"pyproject.toml [{group}]"
                        dep.is_dev = is_dev
                        if dep.name not in deps:
                            deps[dep.name] = dep

            # Poetry dependencies
            poetry = data.get("tool", {}).get("poetry", {})
            for name, version in poetry.get("dependencies", {}).items():
                if name == "python":
                    continue
                dep = Dependency(
                    name=name.lower().replace("_", "-"),
                    version_spec=str(version) if isinstance(version, str) else None,
                    source="pyproject.toml (poetry)",
                )
                deps[dep.name] = dep

            for name, version in poetry.get("dev-dependencies", {}).items():
                dep = Dependency(
                    name=name.lower().replace("_", "-"),
                    version_spec=str(version) if isinstance(version, str) else None,
                    source="pyproject.toml (poetry)",
                    is_dev=True,
                )
                deps[dep.name] = dep

        except Exception:
            pass

    # Check requirements.txt files
    for req_file in path.glob("requirements*.txt"):
        is_dev = "dev" in req_file.name.lower() or "test" in req_file.name.lower()
        try:
            content = req_file.read_text(encoding="utf-8")
            for line in content.splitlines():
                line = line.strip()
                if not line or line.startswith("#") or line.startswith("-"):
                    continue
                dep = _parse_requirement(line)
                if dep:
                    dep.source = req_file.name
                    dep.is_dev = is_dev
                    if dep.name not in deps:
                        deps[dep.name] = dep
        except Exception:
            pass

    return list(deps.values())


def _parse_requirement(req: str) -> Optional[Dependency]:
    """Parse a requirement string into a Dependency."""
    req = req.strip()
    if not req or req.startswith("#"):
        return None

    # Handle extras: package[extra1,extra2]
    if "[" in req:
        match = re.match(r"([^\[]+)\[([^\]]+)\](.*)", req)
        if match:
            req = match.group(1) + match.group(3)

    # Parse name and version specifier
    match = re.match(r"([a-zA-Z0-9_-]+)\s*(.*)$", req)
    if not match:
        return None

    name = match.group(1).lower().replace("_", "-")
    version_spec = match.group(2).strip() if match.group(2) else None

    # Remove environment markers
    if version_spec and ";" in version_spec:
        version_spec = version_spec.split(";")[0].strip()

    return Dependency(name=name, version_spec=version_spec or None)


@app.callback()
def main(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show detailed output"),
) -> None:
    """Juniper Deps - Dependency auditing tool."""
    pass


@app.command()
def audit(
    path: Path = typer.Argument(".", help="Path to the project"),
    check_outdated: bool = typer.Option(True, "--outdated/--no-outdated", help="Check for outdated packages"),
    check_vulns: bool = typer.Option(True, "--vulns/--no-vulns", help="Check for vulnerabilities"),
    check_licenses: bool = typer.Option(True, "--licenses/--no-licenses", help="Check licenses"),
    allow_copyleft: bool = typer.Option(False, "--allow-copyleft", help="Allow copyleft licenses"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Save results to JSON"),
    fail_on: str = typer.Option("critical", "--fail-on", help="Exit with error on severity: critical, high, medium, low"),
) -> None:
    """Run full dependency audit."""
    path = path.resolve()
    if not path.exists():
        print_error(f"Path does not exist: {path}")
        raise typer.Exit(1)

    print_info(f"Auditing dependencies in {path}...")

    # Parse dependencies
    deps = parse_dependencies(path)
    if not deps:
        print_warning("No dependencies found")
        raise typer.Exit(0)

    # Enrich with installed versions
    installed_checker = InstalledChecker()
    installed = installed_checker.get_installed_packages()
    for dep in deps:
        installed_checker.enrich_dependency(dep, installed)

    # Initialize checkers
    pypi = PyPIChecker()
    results: list[CheckResult] = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Checking dependencies...", total=len(deps))

        for dep in deps:
            progress.update(task, description=f"Checking {dep.name}...")

            if check_outdated and dep.installed_version:
                outdated_checker = OutdatedChecker(pypi)
                results.extend(outdated_checker.check(dep))

            if check_vulns and dep.installed_version:
                vuln_checker = VulnerabilityChecker()
                results.extend(vuln_checker.check(dep))

            if check_licenses:
                license_checker = LicenseChecker(pypi, allow_copyleft=allow_copyleft)
                results.extend(license_checker.check(dep))

            # Get additional info
            dep.summary = pypi.get_package_summary(dep.name)
            dep.homepage = pypi.get_homepage(dep.name)

            progress.advance(task)

    # Create check result
    check = DependencyCheck(dependencies=deps, results=results)

    # Display results
    _display_results(check)

    # Save if requested
    if output:
        output.write_text(check.to_json(), encoding="utf-8")
        print_success(f"Results saved to {output}")

    # Exit with error if issues found
    severity_order = ["low", "medium", "high", "critical"]
    fail_level = severity_order.index(fail_on.lower()) if fail_on.lower() in severity_order else 0

    for result in results:
        result_level = severity_order.index(result.severity.value) if result.severity.value in severity_order else 0
        if result_level >= fail_level:
            raise typer.Exit(1)


@app.command()
def outdated(
    path: Path = typer.Argument(".", help="Path to the project"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Save results to JSON"),
) -> None:
    """Check for outdated packages."""
    path = path.resolve()
    deps = parse_dependencies(path)

    if not deps:
        print_warning("No dependencies found")
        raise typer.Exit(0)

    # Enrich with installed versions
    installed_checker = InstalledChecker()
    installed = installed_checker.get_installed_packages()
    for dep in deps:
        installed_checker.enrich_dependency(dep, installed)

    pypi = PyPIChecker()
    outdated_checker = OutdatedChecker(pypi)
    results: list[CheckResult] = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Checking for updates...", total=len(deps))

        for dep in deps:
            progress.update(task, description=f"Checking {dep.name}...")
            if dep.installed_version:
                results.extend(outdated_checker.check(dep))
            progress.advance(task)

    # Display
    outdated_deps = [d for d in deps if d.is_outdated]

    if not outdated_deps:
        print_success("All packages are up to date!")
        return

    table = Table(title=f"Outdated Packages ({len(outdated_deps)})")
    table.add_column("Package", style="cyan")
    table.add_column("Installed", style="yellow")
    table.add_column("Latest", style="green")
    table.add_column("Severity")

    for dep in outdated_deps:
        if dep.version_info:
            severity_style = _get_severity_style(
                next((r.severity for r in results if r.package == dep.name), CheckSeverity.LOW)
            )
            table.add_row(
                dep.name,
                dep.installed_version or "?",
                dep.version_info.latest or "?",
                severity_style,
            )

    console.print(table)


@app.command()
def vulnerabilities(
    path: Path = typer.Argument(".", help="Path to the project"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Save results to JSON"),
) -> None:
    """Check for known vulnerabilities."""
    path = path.resolve()
    deps = parse_dependencies(path)

    if not deps:
        print_warning("No dependencies found")
        raise typer.Exit(0)

    # Enrich with installed versions
    installed_checker = InstalledChecker()
    installed = installed_checker.get_installed_packages()
    for dep in deps:
        installed_checker.enrich_dependency(dep, installed)

    vuln_checker = VulnerabilityChecker()
    results: list[CheckResult] = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Checking for vulnerabilities...", total=len(deps))

        for dep in deps:
            progress.update(task, description=f"Checking {dep.name}...")
            if dep.installed_version:
                results.extend(vuln_checker.check(dep))
            progress.advance(task)

    if not results:
        print_success("No known vulnerabilities found!")
        return

    console.print(Panel(f"[red]Found {len(results)} vulnerabilities[/red]", border_style="red"))

    for result in sorted(results, key=lambda r: r.severity.value, reverse=True):
        severity_style = _get_severity_style(result.severity)
        console.print(f"\n[{severity_style}]{result.severity.value.upper()}[/{severity_style}]: {result.package}")
        console.print(f"  {result.message}")
        if result.details:
            console.print(f"  [dim]{result.details}[/dim]")
        if result.fix_suggestion:
            console.print(f"  [green]Fix:[/green] {result.fix_suggestion}")
        if result.url:
            console.print(f"  [blue]{result.url}[/blue]")


@app.command()
def licenses(
    path: Path = typer.Argument(".", help="Path to the project"),
    allow_copyleft: bool = typer.Option(False, "--allow-copyleft", help="Allow copyleft licenses"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Save results to JSON"),
) -> None:
    """Check license compatibility."""
    path = path.resolve()
    deps = parse_dependencies(path)

    if not deps:
        print_warning("No dependencies found")
        raise typer.Exit(0)

    pypi = PyPIChecker()
    license_checker = LicenseChecker(pypi, allow_copyleft=allow_copyleft)
    results: list[CheckResult] = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Checking licenses...", total=len(deps))

        for dep in deps:
            progress.update(task, description=f"Checking {dep.name}...")
            results.extend(license_checker.check(dep))
            progress.advance(task)

    # Display license summary
    summary = license_checker.get_license_summary(deps)

    table = Table(title="License Summary")
    table.add_column("License", style="cyan")
    table.add_column("Packages", justify="right")
    table.add_column("Package Names")

    for license_name, packages in sorted(summary.items(), key=lambda x: -len(x[1])):
        pkg_list = ", ".join(packages[:5])
        if len(packages) > 5:
            pkg_list += f", +{len(packages) - 5} more"
        table.add_row(license_name, str(len(packages)), pkg_list)

    console.print(table)

    # Show issues
    if results:
        console.print()
        console.print(f"[yellow]Found {len(results)} license issues:[/yellow]")
        for result in results:
            console.print(f"  - {result.package}: {result.message}")


@app.command("list")
def list_deps(
    path: Path = typer.Argument(".", help="Path to the project"),
    dev: bool = typer.Option(False, "--dev", "-d", help="Show only dev dependencies"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Save to JSON"),
) -> None:
    """List all dependencies."""
    path = path.resolve()
    deps = parse_dependencies(path)

    if dev:
        deps = [d for d in deps if d.is_dev]

    if not deps:
        print_warning("No dependencies found")
        raise typer.Exit(0)

    # Enrich with installed versions
    installed_checker = InstalledChecker()
    installed = installed_checker.get_installed_packages()
    for dep in deps:
        installed_checker.enrich_dependency(dep, installed)

    if output:
        data = [d.to_dict() for d in deps]
        output.write_text(json.dumps(data, indent=2), encoding="utf-8")
        print_success(f"Saved {len(deps)} dependencies to {output}")
        return

    table = Table(title=f"Dependencies ({len(deps)})")
    table.add_column("Package", style="cyan")
    table.add_column("Required")
    table.add_column("Installed", style="green")
    table.add_column("Source")
    table.add_column("Dev", justify="center")

    for dep in sorted(deps, key=lambda d: d.name):
        table.add_row(
            dep.name,
            dep.version_spec or "*",
            dep.installed_version or "-",
            dep.source,
            "Yes" if dep.is_dev else "",
        )

    console.print(table)


def _display_results(check: DependencyCheck) -> None:
    """Display audit results."""
    # Summary panel
    summary = f"""
Total Dependencies: {check.total_dependencies}
Outdated: {check.outdated_count}
Vulnerable: {check.vulnerable_count}
Critical Issues: {check.critical_count}
High Issues: {check.high_count}
    """.strip()

    border_style = "green"
    if check.critical_count > 0:
        border_style = "red"
    elif check.high_count > 0:
        border_style = "yellow"

    console.print(Panel(summary, title="Dependency Audit", border_style=border_style))

    if not check.results:
        print_success("No issues found!")
        return

    # Group results by severity
    by_severity: dict[CheckSeverity, list[CheckResult]] = {}
    for result in check.results:
        if result.severity not in by_severity:
            by_severity[result.severity] = []
        by_severity[result.severity].append(result)

    # Display in severity order
    for severity in [CheckSeverity.CRITICAL, CheckSeverity.HIGH, CheckSeverity.MEDIUM, CheckSeverity.LOW]:
        if severity not in by_severity:
            continue

        results = by_severity[severity]
        style = _get_severity_style(severity)

        console.print(f"\n[{style}]{severity.value.upper()} ({len(results)})[/{style}]")

        for result in results:
            console.print(f"  [{style}]>[/{style}] {result.package}: {result.message}")
            if result.fix_suggestion:
                console.print(f"      [dim]Fix: {result.fix_suggestion}[/dim]")


def _get_severity_style(severity: CheckSeverity) -> str:
    """Get Rich style for severity level."""
    return {
        CheckSeverity.CRITICAL: "red bold",
        CheckSeverity.HIGH: "red",
        CheckSeverity.MEDIUM: "yellow",
        CheckSeverity.LOW: "dim",
        CheckSeverity.INFO: "blue",
    }.get(severity, "white")


if __name__ == "__main__":
    app()
