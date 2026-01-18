"""CLI interface for juniper-hello."""

import typer

from juniperware.cli import create_app, print_success, print_table
from juniperware.core import get_settings, setup_logging

app = create_app("juniper-hello", help="Example Juniperware CLI tool")


@app.command()
def greet(
    name: str = typer.Argument("World", help="Name to greet"),
    loud: bool = typer.Option(False, "--loud", "-l", help="Shout the greeting"),
) -> None:
    """Say hello to someone."""
    greeting = f"Hello, {name}!"
    if loud:
        greeting = greeting.upper()
    print_success(greeting)


@app.command()
def config() -> None:
    """Show current configuration."""
    settings = get_settings()
    data = [
        {"key": "env", "value": settings.env},
        {"key": "debug", "value": str(settings.debug)},
        {"key": "database_url", "value": settings.database_url},
        {"key": "log_level", "value": settings.log_level},
    ]
    print_table(data, title="Current Settings")


@app.command()
def info() -> None:
    """Show system information."""
    import platform
    import sys

    from juniperware import __version__

    data = [
        {"item": "Juniperware Version", "value": __version__},
        {"item": "Python Version", "value": sys.version.split()[0]},
        {"item": "Platform", "value": platform.platform()},
    ]
    print_table(data, title="System Info")


@app.callback()
def main(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Enable verbose logging"),
) -> None:
    """Juniperware example CLI tool."""
    if verbose:
        setup_logging(level="DEBUG")
    else:
        setup_logging()


if __name__ == "__main__":
    app()
