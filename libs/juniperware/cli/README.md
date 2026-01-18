# Juniperware CLI Library

Helpers for building beautiful command-line tools using Typer and Rich.

## Quick Concepts

### What is Typer?

Typer turns Python functions into command-line commands. You write a function, add a decorator, and it becomes a CLI command with automatic help text and argument parsing.

### What is Rich?

Rich makes terminal output pretty - colors, tables, progress bars, etc.

## Creating a CLI App

### Basic Structure

```python
from juniperware.cli import create_app

# Create your app
app = create_app("juniper-mytool", help="Description of what your tool does")

# Add commands using decorators
@app.command()
def hello(name: str):
    """Say hello to someone."""
    print(f"Hello, {name}!")

@app.command()
def goodbye(name: str):
    """Say goodbye to someone."""
    print(f"Goodbye, {name}!")

# Run the app
if __name__ == "__main__":
    app()
```

This creates:
```
juniper-mytool --help         # Show all commands
juniper-mytool hello World    # Run hello command
juniper-mytool goodbye World  # Run goodbye command
```

### Adding Arguments and Options

```python
import typer
from juniperware.cli import create_app

app = create_app("mytool", help="My tool")

@app.command()
def process(
    # Required argument (positional)
    filename: str = typer.Argument(..., help="File to process"),

    # Optional argument with default
    output: str = typer.Argument("output.txt", help="Output filename"),

    # Flag (--verbose or -v)
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show details"),

    # Option with value (--count 5)
    count: int = typer.Option(1, "--count", "-c", help="Number of times"),
):
    """Process a file."""
    if verbose:
        print(f"Processing {filename}...")
    # ... do work
```

**Argument vs Option:**
- **Argument**: Required, positional. `mytool process input.txt`
- **Option**: Optional, uses flags. `mytool process input.txt --verbose`

## Pretty Output Functions

### Success, Error, Warning, Info

```python
from juniperware.cli import print_success, print_error, print_warning, print_info

print_success("Task completed!")     # [+] Task completed! (green)
print_error("Something failed!")     # [x] Something failed! (red)
print_warning("Check this out...")   # [!] Check this out... (yellow)
print_info("FYI...")                 # [i] FYI... (cyan)
```

### Tables

```python
from juniperware.cli import print_table

data = [
    {"name": "Task 1", "status": "done", "score": 95},
    {"name": "Task 2", "status": "pending", "score": 0},
    {"name": "Task 3", "status": "done", "score": 87},
]

# Print all columns
print_table(data, title="Audit Results")

# Print specific columns
print_table(data, title="Summary", columns=["name", "status"])
```

Output:
```
            Audit Results
+--------+---------+-------+
| Name   | Status  | Score |
|--------+---------+-------|
| Task 1 | done    | 95    |
| Task 2 | pending | 0     |
| Task 3 | done    | 87    |
+--------+---------+-------+
```

### User Confirmation

```python
from juniperware.cli import confirm

if confirm("Delete all files?"):
    print("Deleting...")
else:
    print("Cancelled")

# With default=True (pressing Enter means Yes)
if confirm("Continue?", default=True):
    print("Continuing...")
```

### Direct Console Access

For more control, use the console directly:

```python
from juniperware.cli import console

# Colored text
console.print("[red]Error![/red] Something went wrong")
console.print("[bold green]Success![/bold green]")

# Print with styles from our theme
console.print("[success]Great job![/success]")
console.print("[error]Oops![/error]")
console.print("[warning]Careful...[/warning]")
console.print("[info]Note:[/info] something")
console.print("[muted]Less important[/muted]")
```

## Complete Example

```python
"""juniper-audit: A 5S audit tool."""

import typer
from juniperware.cli import (
    create_app,
    print_success,
    print_error,
    print_table,
    confirm,
)
from juniperware.core import setup_logging, get_logger

app = create_app("juniper-audit", help="5S audit management tool")
logger = get_logger("audit")


@app.callback()
def main(verbose: bool = typer.Option(False, "--verbose", "-v")):
    """5S audit management tool."""
    setup_logging(level="DEBUG" if verbose else "INFO")


@app.command()
def start(
    area: str = typer.Argument(..., help="Area to audit"),
    auditor: str = typer.Option(None, "--auditor", "-a", help="Auditor name"),
):
    """Start a new audit for an area."""
    auditor = auditor or "Anonymous"
    logger.info(f"Starting audit for {area}")
    print_success(f"Started audit for '{area}' by {auditor}")


@app.command()
def list():
    """List all audits."""
    # Example data - would come from database
    audits = [
        {"area": "Production", "date": "2024-01-15", "score": 85},
        {"area": "Warehouse", "date": "2024-01-14", "score": 72},
    ]
    print_table(audits, title="Recent Audits")


@app.command()
def delete(
    audit_id: int = typer.Argument(..., help="Audit ID to delete"),
):
    """Delete an audit."""
    if confirm(f"Delete audit #{audit_id}?"):
        print_success(f"Deleted audit #{audit_id}")
    else:
        print_error("Cancelled")


if __name__ == "__main__":
    app()
```

## Available Theme Colors

Use these in `console.print()` with `[name]text[/name]`:

| Name | Color | Use For |
|------|-------|---------|
| success | green | Completed tasks, good status |
| error | red bold | Failures, problems |
| warning | yellow | Cautions, attention needed |
| info | cyan | Information, tips |
| highlight | magenta | Emphasis |
| muted | dim | Less important text |
