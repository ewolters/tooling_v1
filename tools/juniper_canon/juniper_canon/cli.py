"""
CLI for Juniper Canon.

Commands:
- parse: Parse and validate .canon files
- export: Export to various formats (markdown, json, yaml, html)
- validate: Validate a standard or canon
- list: List standards in a canon
- requirements: List all requirements
- init: Create example .canon files
"""

from __future__ import annotations
from pathlib import Path
from typing import Optional
import sys

import typer
from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table
from rich.tree import Tree

from .parser import Parser, ParseError, parse, parse_canon
from .lexer import LexerError
from .ast import Canon, Standard
from .exporters import get_exporter

app = typer.Typer(
    name="juniper-canon",
    help="Standards and specification management DSL with validation and export.",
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


def load_canon_files(paths: list[Path]) -> Canon:
    """Load multiple .canon files into a Canon."""
    canon = Canon()

    for path in paths:
        if not path.exists():
            print_error(f"File not found: {path}")
            continue

        try:
            source = path.read_text(encoding="utf-8")
            parser = Parser(source, str(path))

            # Check if it's a multi-standard file
            if source.count("standard ") > 1:
                file_canon = parser.parse_canon()
                for code, std in file_canon.standards.items():
                    canon.add(std)
            else:
                std = parser.parse_standard()
                canon.add(std)

        except (LexerError, ParseError) as e:
            print_error(f"Parse error in {path}: {e}")
            continue

    return canon


@app.command()
def parse_cmd(
    files: list[Path] = typer.Argument(..., help="Canon files to parse"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show detailed output"),
) -> None:
    """
    Parse and validate .canon files.

    Checks syntax and reports any errors.
    """
    errors = 0
    success = 0

    for path in files:
        if not path.exists():
            print_error(f"File not found: {path}")
            errors += 1
            continue

        try:
            source = path.read_text(encoding="utf-8")
            parser = Parser(source, str(path))

            if source.count("standard ") > 1:
                canon = parser.parse_canon()
                for code, std in canon.standards.items():
                    print_success(f"{path}: {code} - {std.title}")
                    success += 1
            else:
                std = parser.parse_standard()
                print_success(f"{path}: {std.code} - {std.title}")
                success += 1

                if verbose:
                    show_standard_summary(std)

        except (LexerError, ParseError) as e:
            print_error(f"{path}: {e}")
            errors += 1

    console.print()
    if errors:
        print_warning(f"Parsed {success} standards with {errors} errors")
    else:
        print_success(f"Successfully parsed {success} standards")


def show_standard_summary(std: Standard) -> None:
    """Show a summary of a parsed standard."""
    console.print()
    console.print(Panel(
        f"[bold]{std.code}[/bold]: {std.title}\n"
        f"Stage: {std.stage.value}\n"
        f"Sections: {len(std.sections)}\n"
        f"Requirements: {len(std.all_requirements())}\n"
        f"Relationships: {len(std.relationships)}",
        title="Standard Summary",
        border_style="blue",
    ))


@app.command("export")
def export_cmd(
    files: list[Path] = typer.Argument(..., help="Canon files to export"),
    format: str = typer.Option("markdown", "--format", "-f", help="Output format (markdown, json, yaml, html, requirements)"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output file (stdout if not specified)"),
) -> None:
    """
    Export standards to various formats.

    Supported formats: markdown, json, yaml, html, requirements
    """
    canon = load_canon_files(files)

    if not canon.standards:
        print_error("No standards loaded")
        raise typer.Exit(1)

    try:
        exporter = get_exporter(format)
    except ValueError as e:
        print_error(str(e))
        raise typer.Exit(1)

    # Export
    if len(canon.standards) == 1:
        result = exporter.export_standard(list(canon.standards.values())[0])
    else:
        result = exporter.export_canon(canon)

    # Output
    if output:
        output.write_text(result, encoding="utf-8")
        print_success(f"Exported to {output}")
    else:
        console.print(result)


@app.command("list")
def list_cmd(
    files: list[Path] = typer.Argument(..., help="Canon files to list"),
) -> None:
    """
    List all standards in canon files.
    """
    canon = load_canon_files(files)

    if not canon.standards:
        print_error("No standards loaded")
        raise typer.Exit(1)

    table = Table(title="Standards")
    table.add_column("Code", style="cyan")
    table.add_column("Title")
    table.add_column("Stage", style="dim")
    table.add_column("Status")
    table.add_column("Sections", justify="right")
    table.add_column("Requirements", justify="right")

    for code, std in canon.standards.items():
        status = std.metadata.status.value if std.metadata else "draft"
        table.add_row(
            code,
            std.title,
            std.stage.value,
            status,
            str(len(std.sections)),
            str(len(std.all_requirements())),
        )

    console.print(table)


@app.command("requirements")
def requirements_cmd(
    files: list[Path] = typer.Argument(..., help="Canon files to extract requirements from"),
    format: str = typer.Option("table", "--format", "-f", help="Output format (table, list, json)"),
    keywords: Optional[str] = typer.Option(None, "--keywords", "-k", help="Filter by keywords (comma-separated)"),
) -> None:
    """
    List all requirements from standards.
    """
    canon = load_canon_files(files)

    if not canon.standards:
        print_error("No standards loaded")
        raise typer.Exit(1)

    # Filter by keywords
    keyword_filter = None
    if keywords:
        keyword_filter = [k.strip().upper() for k in keywords.split(",")]

    all_reqs = []
    for code, req in canon.all_requirements():
        if keyword_filter:
            if not any(kw in req.keywords for kw in keyword_filter):
                continue
        all_reqs.append((code, req))

    if format == "json":
        import json
        data = [
            {
                "standard": code,
                "id": req.id,
                "text": req.text,
                "keywords": req.keywords,
                "invariant": req.invariant,
            }
            for code, req in all_reqs
        ]
        console.print(json.dumps(data, indent=2))
    elif format == "list":
        for code, req in all_reqs:
            console.print(f"[cyan]{code}/{req.id}[/cyan]: {req.text}")
            if req.keywords:
                console.print(f"  [dim]Keywords: {', '.join(req.keywords)}[/dim]")
    else:  # table
        table = Table(title=f"Requirements ({len(all_reqs)} total)")
        table.add_column("Standard", style="cyan")
        table.add_column("ID", style="green")
        table.add_column("Text")
        table.add_column("Keywords", style="dim")

        for code, req in all_reqs:
            keywords_str = ", ".join(req.keywords) if req.keywords else ""
            # Truncate long text
            text = req.text[:80] + "..." if len(req.text) > 80 else req.text
            table.add_row(code, req.id, text, keywords_str)

        console.print(table)


@app.command("tree")
def tree_cmd(
    files: list[Path] = typer.Argument(..., help="Canon files to visualize"),
) -> None:
    """
    Show structure of standards as a tree.
    """
    canon = load_canon_files(files)

    if not canon.standards:
        print_error("No standards loaded")
        raise typer.Exit(1)

    root = Tree("[bold]Standards Canon[/bold]")

    for code, std in canon.standards.items():
        std_tree = root.add(f"[cyan]{code}[/cyan] {std.title} [dim][{std.stage.value}][/dim]")

        if std.relationships:
            rel_tree = std_tree.add("[yellow]Relationships[/yellow]")
            for rel in std.relationships:
                rel_tree.add(f"{rel.relation_type.value}: {rel.target.code}")

        for section in std.sections:
            _add_section_to_tree(std_tree, section)

    console.print(root)


def _add_section_to_tree(parent: Tree, section) -> None:
    """Recursively add sections to tree."""
    section_node = parent.add(f"[green]@{section.number}[/green] {section.title}")

    for req in section.requirements:
        section_node.add(f"[blue]req {req.id}[/blue]")

    for anti in section.antipatterns:
        section_node.add(f"[red]anti {anti.id}[/red]")

    for sub in section.subsections:
        _add_section_to_tree(section_node, sub)


@app.command()
def validate(
    files: list[Path] = typer.Argument(..., help="Canon files to validate"),
    strict: bool = typer.Option(False, "--strict", "-s", help="Strict validation mode"),
) -> None:
    """
    Validate standards for completeness and consistency.
    """
    canon = load_canon_files(files)

    if not canon.standards:
        print_error("No standards loaded")
        raise typer.Exit(1)

    issues = []

    for code, std in canon.standards.items():
        # Check metadata
        if not std.metadata:
            issues.append(("warning", code, "Missing metadata (version, status)"))
        else:
            if not std.metadata.version:
                issues.append(("error", code, "Missing version"))
            if not std.metadata.date:
                issues.append(("info", code, "Missing date"))

        # Check sections
        if not std.sections:
            issues.append(("warning", code, "No sections defined"))

        # Check requirements
        reqs = std.all_requirements()
        if not reqs and std.stage != "concept":
            issues.append(("warning", code, "No requirements defined"))

        # Check requirement IDs are unique
        req_ids = [r.id for r in reqs]
        if len(req_ids) != len(set(req_ids)):
            issues.append(("error", code, "Duplicate requirement IDs"))

        # Check relationship targets exist (if in same canon)
        for rel in std.relationships:
            if rel.target.code not in canon.standards and not rel.target.code.startswith("ISO"):
                if strict:
                    issues.append(("error", code, f"Relationship target not found: {rel.target.code}"))
                else:
                    issues.append(("info", code, f"External reference: {rel.target.code}"))

    # Report
    if not issues:
        print_success("All standards valid")
    else:
        table = Table(title="Validation Results")
        table.add_column("Level", style="bold")
        table.add_column("Standard")
        table.add_column("Issue")

        for level, std_code, msg in issues:
            style = {"error": "red", "warning": "yellow", "info": "blue"}.get(level, "")
            table.add_row(f"[{style}]{level}[/{style}]", std_code, msg)

        console.print(table)

        errors = sum(1 for i in issues if i[0] == "error")
        if errors > 0:
            raise typer.Exit(1)


@app.command()
def init(
    output_dir: Path = typer.Option(Path("."), "--output", "-o", help="Output directory"),
    template: str = typer.Option("basic", "--template", "-t", help="Template type (basic, security, api)"),
) -> None:
    """
    Create example .canon files.
    """
    templates = {
        "basic": '''# Example Standard
standard EXAMPLE-001 "Example Standard" [concept] {
    version: 1.0
    status: draft
    author: "Your Name"
    date: "2024-01-01"

    @1 "Introduction" {
        "This is an example standard demonstrating the Canon DSL syntax."
        "It covers the basic structure and available elements."
    }

    @2 "Requirements" [normative] {
        "This section contains normative requirements."

        req REQ-01: "All components MUST follow this standard"
        req REQ-02: "Components SHOULD implement best practices"
            invariant: "check_best_practices()"
    }

    @3 "Anti-Patterns" {
        anti BAD-PRACTICE {
            description: "Description of what not to do"
            detect: "grep -r 'bad_pattern' ."
            severity: warning
        }
    }

    @4 "References" [informative] {
        "Additional reading and references."
    }
}
''',
        "security": '''# Security Standard
standard SEC-001 "Security Architecture" [specification] {
    version: 1.0
    status: draft
    author: "Security Team"

    complies: ISO-27001:2022

    @1 "Authentication" [normative] {
        "Authentication requirements for all system components."

        req AUTH-01: "All endpoints MUST require authentication"
            invariant: "no_public_endpoints()"

        req AUTH-02: "Passwords MUST be hashed using bcrypt or argon2"

        req AUTH-03: "Sessions MUST expire after 24 hours of inactivity"
    }

    @2 "Authorization" [normative] {
        "Authorization and access control requirements."

        req AUTHZ-01: "All resources MUST check user permissions"
        req AUTHZ-02: "Admin actions MUST be logged"
    }

    @3 "Data Protection" [normative] {
        "Requirements for protecting sensitive data."

        req DATA-01: "PII MUST be encrypted at rest"
        req DATA-02: "All external communications MUST use TLS 1.2+"

        anti HARDCODED-SECRETS {
            description: "Secrets hardcoded in source code"
            detect: "trufflehog filesystem src/"
            severity: critical
        }
    }
}
''',
        "api": '''# API Standard
standard API-001 "API Design Guidelines" [specification] {
    version: 2.0
    status: approved
    author: "Platform Team"
    date: "2024-06-15"

    @1 "REST Conventions" [normative] {
        "RESTful API design requirements."

        req REST-01: "All endpoints MUST use proper HTTP methods"
        req REST-02: "Resources MUST use plural nouns in URLs"
        req REST-03: "API versions MUST be specified in the URL path"

        @1.1 "Request Format" {
            req REQ-01: "Request bodies MUST be JSON"
            req REQ-02: "Content-Type header MUST be application/json"
        }

        @1.2 "Response Format" {
            req RESP-01: "Responses MUST include appropriate status codes"
            req RESP-02: "Error responses MUST include error details"
        }
    }

    @2 "Documentation" [normative] {
        "API documentation requirements."

        req DOC-01: "All endpoints MUST have OpenAPI documentation"
        req DOC-02: "All request/response schemas MUST be documented"
    }

    @3 "Security" [normative] {
        "API security requirements."

        req SEC-01: "All endpoints MUST require authentication"
        req SEC-02: "Rate limiting MUST be implemented"
        req SEC-03: "CORS MUST be configured appropriately"
    }
}
''',
    }

    if template not in templates:
        print_error(f"Unknown template: {template}")
        print_info(f"Available templates: {', '.join(templates.keys())}")
        raise typer.Exit(1)

    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"{template}.canon"
    output_file.write_text(templates[template], encoding="utf-8")

    print_success(f"Created: {output_file}")
    console.print("\n[dim]Parse with: juniper-canon parse " + str(output_file) + "[/dim]")
    console.print("[dim]Export with: juniper-canon export " + str(output_file) + " -f markdown[/dim]")


@app.command()
def dataset(
    files: list[Path] = typer.Argument(..., help="Canon files to generate dataset from"),
    output: Path = typer.Option(Path("training_data.json"), "--output", "-o", help="Output JSON file"),
    format: str = typer.Option("alpaca", "--format", "-f", help="Dataset format (alpaca, chat, raw)"),
    shuffle: bool = typer.Option(True, "--shuffle/--no-shuffle", help="Shuffle the dataset"),
) -> None:
    """
    Generate LLM training dataset from .canon files.

    Creates instruction/response pairs for fine-tuning models on standards knowledge.

    Formats:
    - alpaca: {"instruction": ..., "input": ..., "output": ...}
    - chat: {"messages": [{"role": "user", ...}, {"role": "assistant", ...}]}
    - raw: {"prompt": ..., "completion": ...}
    """
    import json
    import random

    canon = load_canon_files(files)

    if not canon.standards:
        print_error("No standards loaded")
        raise typer.Exit(1)

    pairs = []

    for code, std in canon.standards.items():
        # Type 1: Standard lookup by ID
        pairs.append(_make_pair(
            f"What is {code}?",
            f"{code} is the {std.title} standard. Stage: {std.stage.value}, "
            f"Status: {std.metadata.status.value if std.metadata else 'draft'}.",
            format
        ))

        pairs.append(_make_pair(
            f"Describe the {code} standard.",
            f"{code} ({std.title}) is a {std.stage.value}-level standard that defines requirements and rules.",
            format
        ))

        # Type 2: Section queries
        for section in std.sections:
            pairs.append(_make_pair(
                f"What does {code} section {section.number} cover?",
                f"Section {section.number} \"{section.title}\" in {code} is {section.section_type.value}. "
                f"It contains {len(section.requirements)} requirements.",
                format
            ))

            # Type 3: Requirement lookups
            for req in section.requirements[:15]:  # Limit per section
                pairs.append(_make_pair(
                    f"What does requirement {req.id} specify?",
                    f"Requirement {req.id} in {code}: {req.text}",
                    format
                ))

                # Reverse lookup
                if len(req.text) > 20:
                    words = req.text.split()[:4]
                    pairs.append(_make_pair(
                        f"What is the requirement for {' '.join(words).lower()} in {code}?",
                        f"{req.id}: {req.text}",
                        format
                    ))

            # Type 4: Anti-pattern queries
            for anti in section.antipatterns:
                pairs.append(_make_pair(
                    f"What is the {anti.id} anti-pattern?",
                    f"{anti.id} (severity: {anti.severity.value if anti.severity else 'unspecified'}): "
                    f"{anti.description or 'No description'}. Defined in {code}.",
                    format
                ))

                if anti.description:
                    pairs.append(_make_pair(
                        f"Is {anti.description.lower()} allowed in Synara?",
                        f"No. This is anti-pattern {anti.id} in {code}.",
                        format
                    ))

        # Type 5: Cross-references
        for ref in std.crossrefs:
            pairs.append(_make_pair(
                f"How does {code} relate to {ref.target.code}?",
                f"{code} references {ref.target.code}: {ref.target.description or 'related standard'}",
                format
            ))

        # Type 6: Compliance
        for rel in std.relationships:
            if rel.relation_type.value == "complies":
                pairs.append(_make_pair(
                    f"What does {code} comply with?",
                    f"{code} complies with {rel.target.code}.",
                    format
                ))

    # Cross-standard queries
    all_codes = list(canon.standards.keys())
    pairs.append(_make_pair(
        "List all standards.",
        f"Standards: {', '.join(sorted(all_codes))}",
        format
    ))

    total_reqs = sum(len(s.all_requirements()) for s in canon.standards.values())
    pairs.append(_make_pair(
        "How many requirements are defined?",
        f"There are {total_reqs} requirements across {len(canon.standards)} standards.",
        format
    ))

    # Shuffle if requested
    if shuffle:
        random.shuffle(pairs)

    # Write output
    output.write_text(json.dumps(pairs, indent=2), encoding="utf-8")
    print_success(f"Generated {len(pairs)} training pairs")
    print_info(f"Saved to: {output}")

    # Stats
    table = Table(title="Dataset Statistics")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", justify="right")
    table.add_row("Standards", str(len(canon.standards)))
    table.add_row("Total requirements", str(total_reqs))
    table.add_row("Training pairs", str(len(pairs)))
    table.add_row("Format", format)
    console.print(table)


def _make_pair(instruction: str, output: str, format: str) -> dict:
    """Create a training pair in the specified format."""
    if format == "chat":
        return {
            "messages": [
                {"role": "user", "content": instruction},
                {"role": "assistant", "content": output}
            ]
        }
    elif format == "raw":
        return {
            "prompt": instruction,
            "completion": output
        }
    else:  # alpaca
        return {
            "instruction": instruction,
            "input": "",
            "output": output
        }


if __name__ == "__main__":
    app()
