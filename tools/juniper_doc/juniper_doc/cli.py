"""
CLI for Juniper Doc - documentation generator.

Commands:
- generate: Generate documentation from code
- module: Generate docs for a single module
- cli: Generate CLI command documentation
- api: Generate API documentation
"""

from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

from juniperware.cli import create_app, print_success, print_error, print_warning, print_info

from .models import Documentation
from .extractors import PythonExtractor, CLIExtractor, APIExtractor
from .renderer import MarkdownRenderer

app = create_app("juniper-doc", help="Auto-generate documentation from code - documentation that can't drift")
console = Console()


@app.callback()
def main(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show verbose output"),
) -> None:
    """Juniper Doc - Auto-generate documentation from code."""
    pass


@app.command()
def generate(
    path: Path = typer.Argument(".", help="Path to document"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output file"),
    format: str = typer.Option("markdown", "--format", "-f", help="Output format: markdown, json"),
    name: Optional[str] = typer.Option(None, "--name", "-n", help="Project name"),
    include_private: bool = typer.Option(False, "--private", help="Include private members"),
) -> None:
    """Generate full documentation for a project.

    Examples:
        juniper-doc generate src/
        juniper-doc generate . -o docs/API.md
        juniper-doc generate . --format json
    """
    path = path.resolve()
    if not path.exists():
        print_error(f"Path does not exist: {path}")
        raise typer.Exit(1)

    project_name = name or path.name

    print_info(f"Generating documentation for {project_name}...")

    # Initialize extractors
    py_extractor = PythonExtractor(path)
    cli_extractor = CLIExtractor(path)
    api_extractor = APIExtractor(path)

    # Find Python files
    python_files = list(path.rglob("*.py"))
    skip_dirs = {"__pycache__", ".venv", "venv", "node_modules", ".git", "build", "dist"}
    python_files = [
        f for f in python_files
        if not any(skip in f.parts for skip in skip_dirs)
    ]

    if not python_files:
        print_warning("No Python files found")
        raise typer.Exit(0)

    # Extract documentation
    modules = []
    cli_commands = []
    api_endpoints = []

    for file_path in python_files:
        # Extract module docs
        module_doc = py_extractor.extract_module(file_path)
        if module_doc:
            if not include_private:
                # Filter private classes and functions
                module_doc.classes = [c for c in module_doc.classes if not c.name.startswith("_")]
                module_doc.functions = [f for f in module_doc.functions if not f.name.startswith("_")]
            modules.append(module_doc)

        # Extract CLI docs
        cli_cmds = cli_extractor.extract_cli(file_path)
        cli_commands.extend(cli_cmds)

        # Extract API docs
        api_eps = api_extractor.extract_api(file_path)
        api_endpoints.extend(api_eps)

    print_info(f"Found {len(modules)} modules, {len(cli_commands)} CLI commands, {len(api_endpoints)} API endpoints")

    # Create documentation
    doc = Documentation(
        name=project_name,
        path=path,
        modules=modules,
        cli_commands=cli_commands,
        api_endpoints=api_endpoints,
    )

    # Render
    if format.lower() == "json":
        content = doc.to_json()
    else:
        renderer = MarkdownRenderer()
        content = renderer.render(doc)

    # Output
    if output:
        output.write_text(content, encoding="utf-8")
        print_success(f"Documentation saved to {output}")
    else:
        console.print(content, markup=False)


@app.command()
def module(
    path: Path = typer.Argument(..., help="Path to Python file"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output file"),
    format: str = typer.Option("markdown", "--format", "-f", help="Output format: markdown, json"),
) -> None:
    """Generate documentation for a single module.

    Examples:
        juniper-doc module src/models.py
        juniper-doc module mymodule.py -o docs/mymodule.md
    """
    path = path.resolve()
    if not path.exists():
        print_error(f"File does not exist: {path}")
        raise typer.Exit(1)

    if not path.suffix == ".py":
        print_error("File must be a Python file (.py)")
        raise typer.Exit(1)

    extractor = PythonExtractor(path.parent)
    module_doc = extractor.extract_module(path)

    if not module_doc:
        print_error("Could not extract documentation from file")
        raise typer.Exit(1)

    # Render
    if format.lower() == "json":
        import json
        content = json.dumps(module_doc.to_dict(), indent=2)
    else:
        renderer = MarkdownRenderer()
        content = renderer.render_module(module_doc)

    # Output
    if output:
        output.write_text(content, encoding="utf-8")
        print_success(f"Documentation saved to {output}")
    else:
        console.print(content, markup=False)


@app.command("cli")
def cli_docs(
    path: Path = typer.Argument(".", help="Path to search for CLI files"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output file"),
) -> None:
    """Generate CLI command documentation.

    Examples:
        juniper-doc cli src/
        juniper-doc cli . -o docs/CLI.md
    """
    path = path.resolve()
    if not path.exists():
        print_error(f"Path does not exist: {path}")
        raise typer.Exit(1)

    extractor = CLIExtractor(path)

    # Find CLI files
    python_files = list(path.rglob("*.py")) if path.is_dir() else [path]

    commands = []
    for file_path in python_files:
        cmds = extractor.extract_cli(file_path)
        commands.extend(cmds)

    if not commands:
        print_warning("No CLI commands found")
        raise typer.Exit(0)

    print_info(f"Found {len(commands)} CLI commands")

    # Render
    doc = Documentation(
        name=path.name,
        path=path,
        cli_commands=commands,
    )
    renderer = MarkdownRenderer()
    content = renderer.render(doc)

    # Output
    if output:
        output.write_text(content, encoding="utf-8")
        print_success(f"Documentation saved to {output}")
    else:
        console.print(content, markup=False)


@app.command()
def api(
    path: Path = typer.Argument(".", help="Path to search for API files"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output file"),
) -> None:
    """Generate API endpoint documentation.

    Examples:
        juniper-doc api src/routes/
        juniper-doc api . -o docs/API.md
    """
    path = path.resolve()
    if not path.exists():
        print_error(f"Path does not exist: {path}")
        raise typer.Exit(1)

    extractor = APIExtractor(path)

    # Find API files
    python_files = list(path.rglob("*.py")) if path.is_dir() else [path]

    endpoints = []
    for file_path in python_files:
        eps = extractor.extract_api(file_path)
        endpoints.extend(eps)

    if not endpoints:
        print_warning("No API endpoints found")
        raise typer.Exit(0)

    print_info(f"Found {len(endpoints)} API endpoints")

    # Render
    doc = Documentation(
        name=path.name,
        path=path,
        api_endpoints=endpoints,
    )
    renderer = MarkdownRenderer()
    content = renderer.render(doc)

    # Output
    if output:
        output.write_text(content, encoding="utf-8")
        print_success(f"Documentation saved to {output}")
    else:
        console.print(content, markup=False)


@app.command()
def stats(
    path: Path = typer.Argument(".", help="Path to analyze"),
) -> None:
    """Show documentation statistics.

    Examples:
        juniper-doc stats src/
    """
    path = path.resolve()
    if not path.exists():
        print_error(f"Path does not exist: {path}")
        raise typer.Exit(1)

    py_extractor = PythonExtractor(path)

    # Find Python files
    python_files = list(path.rglob("*.py")) if path.is_dir() else [path]
    skip_dirs = {"__pycache__", ".venv", "venv", "node_modules", ".git"}
    python_files = [
        f for f in python_files
        if not any(skip in f.parts for skip in skip_dirs)
    ]

    total_modules = 0
    total_classes = 0
    total_functions = 0
    documented_modules = 0
    documented_classes = 0
    documented_functions = 0

    for file_path in python_files:
        module_doc = py_extractor.extract_module(file_path)
        if module_doc:
            total_modules += 1
            if module_doc.docstring:
                documented_modules += 1

            for cls in module_doc.classes:
                total_classes += 1
                if cls.docstring:
                    documented_classes += 1

            for func in module_doc.functions:
                if not func.name.startswith("_"):
                    total_functions += 1
                    if func.docstring:
                        documented_functions += 1

    # Calculate percentages
    def pct(a, b):
        return f"{(a / b * 100):.1f}%" if b > 0 else "N/A"

    console.print("\nDocumentation Statistics")
    console.print("=" * 40)
    console.print(f"Modules:   {documented_modules}/{total_modules} ({pct(documented_modules, total_modules)})")
    console.print(f"Classes:   {documented_classes}/{total_classes} ({pct(documented_classes, total_classes)})")
    console.print(f"Functions: {documented_functions}/{total_functions} ({pct(documented_functions, total_functions)})")

    total = total_modules + total_classes + total_functions
    documented = documented_modules + documented_classes + documented_functions
    console.print("-" * 40)
    console.print(f"Overall:   {documented}/{total} ({pct(documented, total)})")


if __name__ == "__main__":
    app()
