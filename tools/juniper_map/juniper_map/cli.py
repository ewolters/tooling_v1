"""
CLI for Juniper Map - codebase visualization.

Commands:
- imports: Generate module import graph
- classes: Generate class hierarchy diagram
- tree: Show dependency tree
- matrix: Show dependency matrix
- stats: Show graph statistics
"""

from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

from juniperware.cli import create_app, print_success, print_error, print_warning, print_info

from .models import DependencyGraph
from .analyzer import PythonAnalyzer, ClassAnalyzer
from .renderers import MermaidRenderer, DotRenderer, ASCIIRenderer

app = create_app("juniper-map", help="Codebase visualization - module dependencies, import maps, architecture")
console = Console()


@app.callback()
def main(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show verbose output"),
) -> None:
    """Juniper Map - Codebase visualization tool."""
    pass


@app.command()
def imports(
    path: Path = typer.Argument(".", help="Path to analyze"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output file"),
    format: str = typer.Option("mermaid", "--format", "-f", help="Output format: mermaid, dot, ascii, json"),
    include_external: bool = typer.Option(False, "--external", "-e", help="Include external dependencies"),
    direction: str = typer.Option("TB", "--direction", "-d", help="Graph direction: TB, BT, LR, RL"),
) -> None:
    """Generate module import dependency graph.

    Examples:
        juniper-map imports src/
        juniper-map imports . --format dot -o deps.dot
        juniper-map imports . --external
    """
    path = path.resolve()
    if not path.exists():
        print_error(f"Path does not exist: {path}")
        raise typer.Exit(1)

    print_info(f"Analyzing imports in {path}...")

    analyzer = PythonAnalyzer(path)
    graph = analyzer.analyze(include_external=include_external)

    if graph.node_count == 0:
        print_warning("No Python modules found")
        raise typer.Exit(0)

    print_info(f"Found {graph.node_count} modules, {graph.edge_count} imports")

    # Render
    content = _render_graph(graph, format, direction)

    if output:
        output.write_text(content, encoding="utf-8")
        print_success(f"Saved to {output}")
    else:
        # Use markup=False to avoid Rich interpreting diagram syntax
        console.print(content, markup=False)


@app.command()
def classes(
    path: Path = typer.Argument(".", help="Path to analyze"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output file"),
    format: str = typer.Option("mermaid", "--format", "-f", help="Output format: mermaid, dot, ascii, json"),
) -> None:
    """Generate class hierarchy diagram.

    Examples:
        juniper-map classes src/
        juniper-map classes . --format dot
    """
    path = path.resolve()
    if not path.exists():
        print_error(f"Path does not exist: {path}")
        raise typer.Exit(1)

    print_info(f"Analyzing classes in {path}...")

    analyzer = ClassAnalyzer(path)
    graph = analyzer.analyze()

    if graph.node_count == 0:
        print_warning("No classes found")
        raise typer.Exit(0)

    print_info(f"Found {graph.node_count} classes, {graph.edge_count} relationships")

    # Render
    format_lower = format.lower()
    if format_lower == "mermaid":
        renderer = MermaidRenderer()
        content = renderer.render_class_diagram(graph)
    elif format_lower == "json":
        content = graph.to_json()
    else:
        content = _render_graph(graph, format, "BT")

    if output:
        output.write_text(content, encoding="utf-8")
        print_success(f"Saved to {output}")
    else:
        console.print(content, markup=False)


@app.command()
def tree(
    path: Path = typer.Argument(".", help="Path to analyze"),
    module: Optional[str] = typer.Option(None, "--module", "-m", help="Start from specific module"),
    include_external: bool = typer.Option(False, "--external", "-e", help="Include external dependencies"),
) -> None:
    """Show dependency tree in ASCII.

    Examples:
        juniper-map tree src/
        juniper-map tree . --module myapp.main
    """
    path = path.resolve()
    if not path.exists():
        print_error(f"Path does not exist: {path}")
        raise typer.Exit(1)

    analyzer = PythonAnalyzer(path)
    graph = analyzer.analyze(include_external=include_external)

    if graph.node_count == 0:
        print_warning("No Python modules found")
        raise typer.Exit(0)

    renderer = ASCIIRenderer()
    content = renderer.render(graph)
    console.print(content)


@app.command()
def matrix(
    path: Path = typer.Argument(".", help="Path to analyze"),
    max_nodes: int = typer.Option(20, "--max", "-n", help="Maximum nodes to show"),
) -> None:
    """Show dependency matrix.

    Examples:
        juniper-map matrix src/
        juniper-map matrix . --max 30
    """
    path = path.resolve()
    if not path.exists():
        print_error(f"Path does not exist: {path}")
        raise typer.Exit(1)

    analyzer = PythonAnalyzer(path)
    graph = analyzer.analyze()

    if graph.node_count == 0:
        print_warning("No Python modules found")
        raise typer.Exit(0)

    renderer = ASCIIRenderer()
    content = renderer.render_matrix(graph, max_nodes=max_nodes)
    console.print(content)


@app.command()
def stats(
    path: Path = typer.Argument(".", help="Path to analyze"),
    include_external: bool = typer.Option(False, "--external", "-e", help="Include external dependencies"),
) -> None:
    """Show graph statistics.

    Examples:
        juniper-map stats src/
    """
    path = path.resolve()
    if not path.exists():
        print_error(f"Path does not exist: {path}")
        raise typer.Exit(1)

    analyzer = PythonAnalyzer(path)
    graph = analyzer.analyze(include_external=include_external)

    if graph.node_count == 0:
        print_warning("No Python modules found")
        raise typer.Exit(0)

    renderer = ASCIIRenderer()
    content = renderer.render_stats(graph)
    console.print(content)


@app.command()
def mermaid(
    path: Path = typer.Argument(".", help="Path to analyze"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output file"),
    direction: str = typer.Option("TB", "--direction", "-d", help="Direction: TB, BT, LR, RL"),
    include_external: bool = typer.Option(False, "--external", "-e", help="Include external deps"),
) -> None:
    """Generate Mermaid diagram (shortcut for imports --format mermaid).

    Examples:
        juniper-map mermaid src/
        juniper-map mermaid . --direction LR -o diagram.md
    """
    # Delegate to imports command
    imports(
        path=path,
        output=output,
        format="mermaid",
        include_external=include_external,
        direction=direction,
    )


@app.command()
def dot(
    path: Path = typer.Argument(".", help="Path to analyze"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output file"),
    clustered: bool = typer.Option(False, "--clustered", "-c", help="Group by package"),
    include_external: bool = typer.Option(False, "--external", "-e", help="Include external deps"),
) -> None:
    """Generate DOT/Graphviz diagram.

    Examples:
        juniper-map dot src/ -o deps.dot
        juniper-map dot . --clustered
        dot -Tpng deps.dot -o deps.png
    """
    path = path.resolve()
    if not path.exists():
        print_error(f"Path does not exist: {path}")
        raise typer.Exit(1)

    analyzer = PythonAnalyzer(path)
    graph = analyzer.analyze(include_external=include_external)

    if graph.node_count == 0:
        print_warning("No Python modules found")
        raise typer.Exit(0)

    renderer = DotRenderer()
    if clustered:
        content = renderer.render_clustered(graph)
    else:
        content = renderer.render(graph)

    if output:
        output.write_text(content, encoding="utf-8")
        print_success(f"Saved to {output}")
        print_info("Convert to image: dot -Tpng output.dot -o output.png")
    else:
        console.print(content, markup=False)


def _render_graph(graph: DependencyGraph, format: str, direction: str) -> str:
    """Render graph in the specified format."""
    format_lower = format.lower()

    if format_lower == "mermaid":
        renderer = MermaidRenderer()
        return renderer.render(graph, direction=direction)
    elif format_lower == "dot":
        renderer = DotRenderer()
        return renderer.render(graph, rankdir=direction)
    elif format_lower == "ascii":
        renderer = ASCIIRenderer()
        return renderer.render(graph)
    elif format_lower == "json":
        return graph.to_json()
    else:
        print_warning(f"Unknown format: {format}, using mermaid")
        renderer = MermaidRenderer()
        return renderer.render(graph, direction=direction)


if __name__ == "__main__":
    app()
