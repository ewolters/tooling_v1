"""CLI interface for juniper-audit."""

from pathlib import Path

import typer

from juniperware.cli import create_app, print_success, print_error, print_warning, print_info, print_table, console
from juniperware.core import setup_logging, get_logger

from .models import Severity
from .scanners.file_scanner import FileScanner
from .scanners.python_scanner import PythonScanner
from .rules import RuleChecker, ALL_BUILTIN_RULES, get_all_rules
from .reporters import TextReporter, JsonReporter, MarkdownReporter, SarifReporter

app = create_app("juniper-audit", help="Repository audit tool - structural census for codebases")
logger = get_logger("audit")


@app.callback()
def main(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show debug output"),
):
    """Repository audit tool - structural census for codebases.

    A read-only observer that reports what exists without opinions.
    Deterministic. Snapshot-based. Truth extraction.
    """
    setup_logging(level="DEBUG" if verbose else "INFO")


@app.command()
def scan(
    path: Path = typer.Argument(
        ".",
        help="Path to scan (file or directory)",
        exists=True,
    ),
    output: Path | None = typer.Option(
        None, "--output", "-o",
        help="Output file (default: stdout)",
    ),
    format: str = typer.Option(
        "text",
        "--format", "-f",
        help="Output format: text, json, markdown, sarif",
    ),
    rules: str | None = typer.Option(
        None, "--rules", "-r",
        help="Comma-separated list of rule IDs to enable (default: all)",
    ),
    exclude_rules: str | None = typer.Option(
        None, "--exclude-rules", "-x",
        help="Comma-separated list of rule IDs to disable",
    ),
    min_severity: str = typer.Option(
        "info",
        "--min-severity", "-s",
        help="Minimum severity to report: critical, error, warning, info",
    ),
    include_models: bool = typer.Option(
        False, "--models", "-m",
        help="Include model inventory in output",
    ),
    fail_on: str = typer.Option(
        "error",
        "--fail-on",
        help="Exit with error code if findings at this severity or higher: critical, error, warning, none",
    ),
):
    """Scan a codebase and report findings.

    Examples:
        juniper-audit scan .
        juniper-audit scan ./src --format json --output report.json
        juniper-audit scan . --min-severity warning
        juniper-audit scan . --exclude-rules PY-004,PY-005
    """
    path = path.resolve()
    logger.info(f"Scanning {path}")

    # Parse severity threshold
    try:
        severity_threshold = Severity(min_severity.lower())
    except ValueError:
        print_error(f"Invalid severity: {min_severity}")
        raise typer.Exit(1)

    # Get rules to use
    all_rules = get_all_rules()

    # Filter rules by ID if specified
    if rules:
        rule_ids = set(r.strip() for r in rules.split(","))
        all_rules = [r for r in all_rules if r.id in rule_ids]

    # Exclude rules if specified
    if exclude_rules:
        exclude_ids = set(r.strip() for r in exclude_rules.split(","))
        all_rules = [r for r in all_rules if r.id not in exclude_ids]

    # Filter by severity
    severity_order = [Severity.CRITICAL, Severity.ERROR, Severity.WARNING, Severity.INFO]
    threshold_idx = severity_order.index(severity_threshold)
    allowed_severities = severity_order[: threshold_idx + 1]
    all_rules = [r for r in all_rules if r.severity in allowed_severities]

    if not all_rules:
        print_warning("No rules selected")
        raise typer.Exit(0)

    # Run scanners
    file_scanner = FileScanner()
    file_result = file_scanner.scan(path)

    python_scanner = PythonScanner()
    python_result = python_scanner.scan(path)

    # Merge results
    result = file_result
    result.models = python_result.models
    result.functions = python_result.functions
    result.imports = python_result.imports
    result.errors.extend(python_result.errors)

    # Run rule checker
    checker = RuleChecker(rules=all_rules)
    rule_result = checker.check_path(path)
    result.findings = rule_result.findings
    result.errors.extend(rule_result.errors)

    # Generate report
    format_lower = format.lower()
    if format_lower == "json":
        reporter = JsonReporter(include_all=include_models)
    elif format_lower == "markdown" or format_lower == "md":
        reporter = MarkdownReporter(include_models=include_models)
    elif format_lower == "sarif":
        reporter = SarifReporter()
    else:
        reporter = TextReporter()

    report = reporter.generate(result)

    # Output
    if output:
        output.write_text(report, encoding="utf-8")
        print_success(f"Report written to {output}")
    else:
        console.print(report)

    # Summary to stderr
    if output:
        print_info(f"Files scanned: {result.total_files}")
        print_info(f"Findings: {len(result.findings)}")

    # Exit code based on fail_on
    if fail_on.lower() != "none":
        try:
            fail_severity = Severity(fail_on.lower())
            fail_idx = severity_order.index(fail_severity)
            fail_severities = severity_order[: fail_idx + 1]

            for finding in result.findings:
                if finding.severity in fail_severities:
                    raise typer.Exit(1)
        except ValueError:
            pass


@app.command()
def rules(
    format: str = typer.Option(
        "table",
        "--format", "-f",
        help="Output format: table, json",
    ),
    tag: str | None = typer.Option(
        None, "--tag", "-t",
        help="Filter by tag",
    ),
    severity: str | None = typer.Option(
        None, "--severity", "-s",
        help="Filter by severity",
    ),
):
    """List available audit rules.

    Examples:
        juniper-audit rules
        juniper-audit rules --tag security
        juniper-audit rules --severity error
    """
    all_rules = get_all_rules()

    # Filter by tag
    if tag:
        all_rules = [r for r in all_rules if tag in r.tags]

    # Filter by severity
    if severity:
        try:
            sev = Severity(severity.lower())
            all_rules = [r for r in all_rules if r.severity == sev]
        except ValueError:
            print_error(f"Invalid severity: {severity}")
            raise typer.Exit(1)

    if format.lower() == "json":
        import json
        data = [r.to_dict() for r in all_rules]
        console.print(json.dumps(data, indent=2))
    else:
        data = [
            {
                "id": r.id,
                "severity": r.severity.value,
                "name": r.name[:30],
                "tags": ", ".join(r.tags[:3]),
            }
            for r in sorted(all_rules, key=lambda x: (x.severity.value, x.id))
        ]
        print_table(data, title=f"Available Rules ({len(all_rules)})")


@app.command()
def rulesets():
    """List available rule sets."""
    data = [
        {
            "name": rs.name,
            "rules": len(rs.rules),
            "enabled": "Yes" if rs.enabled else "No",
            "description": rs.description[:40],
        }
        for rs in ALL_BUILTIN_RULES
    ]
    print_table(data, title="Rule Sets")


@app.command()
def inventory(
    path: Path = typer.Argument(
        ".",
        help="Path to scan",
        exists=True,
    ),
    what: str = typer.Option(
        "all",
        "--what", "-w",
        help="What to inventory: all, files, models, functions, imports",
    ),
    format: str = typer.Option(
        "table",
        "--format", "-f",
        help="Output format: table, json",
    ),
    language: str | None = typer.Option(
        None, "--language", "-l",
        help="Filter files by language",
    ),
):
    """Show inventory of what exists in a codebase.

    Examples:
        juniper-audit inventory .
        juniper-audit inventory . --what models
        juniper-audit inventory . --language python
    """
    path = path.resolve()

    # Scan
    file_scanner = FileScanner()
    file_result = file_scanner.scan(path)

    python_scanner = PythonScanner()
    python_result = python_scanner.scan(path)

    what_lower = what.lower()

    if format.lower() == "json":
        import json
        data = {}
        if what_lower in ("all", "files"):
            files = file_result.files
            if language:
                files = [f for f in files if f.language == language.lower()]
            data["files"] = [f.to_dict() for f in files]
        if what_lower in ("all", "models"):
            data["models"] = [m.to_dict() for m in python_result.models]
        if what_lower in ("all", "functions"):
            data["functions"] = [f.to_dict() for f in python_result.functions]
        if what_lower in ("all", "imports"):
            data["imports"] = [i.to_dict() for i in python_result.imports]
        console.print(json.dumps(data, indent=2))
    else:
        if what_lower in ("all", "files"):
            files = file_result.files
            if language:
                files = [f for f in files if f.language == language.lower()]

            # Group by language
            by_lang: dict[str, int] = {}
            for f in files:
                lang = f.language or "other"
                by_lang[lang] = by_lang.get(lang, 0) + 1

            print_table(
                [{"language": k, "files": v} for k, v in sorted(by_lang.items())],
                title=f"Files by Language ({len(files)} total)",
            )

        if what_lower in ("all", "models"):
            data = [
                {
                    "name": m.name,
                    "location": str(m.location),
                    "bases": ", ".join(m.base_classes[:2]) or "-",
                    "fields": len(m.fields),
                }
                for m in python_result.models
            ]
            print_table(data, title=f"Models ({len(data)})")

        if what_lower in ("all", "functions") and what_lower != "all":
            data = [
                {
                    "name": f.name,
                    "location": str(f.location),
                    "params": len(f.parameters),
                    "async": "Yes" if f.is_async else "No",
                }
                for f in python_result.functions[:50]
            ]
            if len(python_result.functions) > 50:
                print_info(f"Showing 50 of {len(python_result.functions)} functions")
            print_table(data, title=f"Functions ({len(python_result.functions)})")


@app.command()
def compare(
    baseline: Path = typer.Argument(
        ...,
        help="Baseline snapshot (JSON file)",
        exists=True,
    ),
    current: Path = typer.Argument(
        ...,
        help="Current snapshot or path to scan",
    ),
):
    """Compare two audit snapshots to see what changed.

    Examples:
        juniper-audit compare baseline.json current.json
        juniper-audit compare baseline.json ./src
    """
    import json

    # Load baseline
    baseline_data = json.loads(baseline.read_text(encoding="utf-8"))

    # Get current
    if current.suffix == ".json" and current.exists():
        current_data = json.loads(current.read_text(encoding="utf-8"))
    elif current.exists():
        # Scan current path
        print_info(f"Scanning {current}...")
        file_scanner = FileScanner()
        python_scanner = PythonScanner()
        checker = RuleChecker(rulesets=ALL_BUILTIN_RULES)

        result = file_scanner.scan(current)
        py_result = python_scanner.scan(current)
        rule_result = checker.check_path(current)

        result.models = py_result.models
        result.functions = py_result.functions
        result.findings = rule_result.findings

        current_data = result.to_dict()
    else:
        print_error(f"Path does not exist: {current}")
        raise typer.Exit(1)

    # Compare findings
    baseline_findings = {
        (f["rule_id"], f["location"]["path"], f["location"]["line"])
        for f in baseline_data.get("findings", [])
    }
    current_findings = {
        (f["rule_id"], f["location"]["path"], f["location"]["line"])
        for f in current_data.get("findings", [])
    }

    new_findings = current_findings - baseline_findings
    fixed_findings = baseline_findings - current_findings

    # Report
    console.print("\n[bold]Comparison Results[/bold]\n")

    baseline_summary = baseline_data.get("summary", {})
    current_summary = current_data.get("summary", {})

    data = [
        {
            "metric": "Files",
            "baseline": baseline_summary.get("total_files", 0),
            "current": current_summary.get("total_files", 0),
            "change": current_summary.get("total_files", 0) - baseline_summary.get("total_files", 0),
        },
        {
            "metric": "Lines",
            "baseline": baseline_summary.get("total_lines", 0),
            "current": current_summary.get("total_lines", 0),
            "change": current_summary.get("total_lines", 0) - baseline_summary.get("total_lines", 0),
        },
        {
            "metric": "Findings",
            "baseline": baseline_summary.get("total_findings", 0),
            "current": current_summary.get("total_findings", 0),
            "change": current_summary.get("total_findings", 0) - baseline_summary.get("total_findings", 0),
        },
    ]
    print_table(data, title="Summary Comparison")

    if new_findings:
        print_warning(f"\nNew findings: {len(new_findings)}")
        for rule_id, path, line in list(new_findings)[:10]:
            console.print(f"  [red]+[/red] {rule_id} at {path}:{line}")
        if len(new_findings) > 10:
            console.print(f"  ... and {len(new_findings) - 10} more")

    if fixed_findings:
        print_success(f"\nFixed findings: {len(fixed_findings)}")
        for rule_id, path, line in list(fixed_findings)[:10]:
            console.print(f"  [green]-[/green] {rule_id} at {path}:{line}")
        if len(fixed_findings) > 10:
            console.print(f"  ... and {len(fixed_findings) - 10} more")

    if not new_findings and not fixed_findings:
        print_info("\nNo changes in findings")


if __name__ == "__main__":
    app()
