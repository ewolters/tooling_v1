"""Rich console utilities for beautiful CLI output."""

from typing import Any

from rich.console import Console
from rich.table import Table
from rich.theme import Theme

# Custom theme for Juniperware CLI
juniper_theme = Theme(
    {
        "info": "cyan",
        "success": "green",
        "warning": "yellow",
        "error": "red bold",
        "highlight": "magenta",
        "muted": "dim",
    }
)

# Global console instance
console = Console(theme=juniper_theme)


def print_success(message: str) -> None:
    """Print a success message."""
    console.print(f"[success][+][/success] {message}")


def print_error(message: str) -> None:
    """Print an error message."""
    console.print(f"[error][x][/error] {message}")


def print_warning(message: str) -> None:
    """Print a warning message."""
    console.print(f"[warning][!][/warning] {message}")


def print_info(message: str) -> None:
    """Print an info message."""
    console.print(f"[info][i][/info] {message}")


def print_table(
    data: list[dict[str, Any]],
    title: str | None = None,
    columns: list[str] | None = None,
) -> None:
    """Print data as a formatted table.

    Args:
        data: List of dictionaries to display
        title: Optional table title
        columns: Columns to display (default: all keys from first row)
    """
    if not data:
        console.print("[muted]No data to display[/muted]")
        return

    # Determine columns
    if columns is None:
        columns = list(data[0].keys())

    table = Table(title=title, show_header=True, header_style="bold cyan")

    for col in columns:
        table.add_column(col.replace("_", " ").title())

    for row in data:
        table.add_row(*[str(row.get(col, "")) for col in columns])

    console.print(table)


def confirm(message: str, default: bool = False) -> bool:
    """Ask for user confirmation.

    Args:
        message: The question to ask
        default: Default value if user just presses Enter

    Returns:
        True if confirmed, False otherwise
    """
    suffix = " [Y/n]" if default else " [y/N]"
    response = console.input(f"{message}{suffix} ").strip().lower()

    if not response:
        return default
    return response in ("y", "yes")
