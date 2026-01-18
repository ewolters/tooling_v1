# Creating CLI Tools

This guide walks you through creating a new command-line tool from scratch.

## Step 1: Create the Folder Structure

Each tool lives in its own folder under `tools/`. Create this structure:

```
tools/
└── juniper_yourtool/           # Tool project folder
    ├── juniper_yourtool/       # Python package (same name)
    │   ├── __init__.py
    │   ├── __main__.py
    │   └── cli.py
    └── pyproject.toml          # Package configuration
```

**PowerShell commands:**
```powershell
# From the tooling folder
mkdir tools/juniper_audit/juniper_audit
```

## Step 2: Create the Files

### pyproject.toml

This tells Python how to install your tool:

```toml
[build-system]
requires = ["setuptools>=68", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "juniper-audit"
version = "0.1.0"
description = "5S audit management tool"
requires-python = ">=3.11"
dependencies = [
    "juniperware[cli]",    # Include CLI libraries
    # "juniperware[db]",   # Add if you need database
]

[project.scripts]
juniper-audit = "juniper_audit.cli:app"

[tool.setuptools]
packages = ["juniper_audit"]
```

**Key parts:**
- `name`: How it appears in pip (`pip install juniper-audit`)
- `project.scripts`: Creates the command you type in terminal
- `dependencies`: What libraries your tool needs

### __init__.py

```python
"""juniper-audit: 5S audit management tool."""

__version__ = "0.1.0"
```

### __main__.py

Allows running with `python -m juniper_audit`:

```python
"""Allow running as: python -m juniper_audit"""

from .cli import app

if __name__ == "__main__":
    app()
```

### cli.py

Your main code - this is where commands are defined:

```python
"""CLI commands for juniper-audit."""

import typer
from juniperware.cli import create_app, print_success, print_error, print_table
from juniperware.core import setup_logging, get_logger

# Create the app
app = create_app("juniper-audit", help="5S audit management tool")

# Get a logger for this tool
logger = get_logger("audit")


@app.callback()
def main(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show debug info"),
):
    """5S audit management tool."""
    setup_logging(level="DEBUG" if verbose else "INFO")


@app.command()
def hello():
    """A simple test command."""
    print_success("juniper-audit is working!")


if __name__ == "__main__":
    app()
```

## Step 3: Install Your Tool

```powershell
# Make sure venv is activated
.\.venv\Scripts\Activate.ps1

# Install in editable mode
pip install -e ./tools/juniper_audit
```

**Editable mode (`-e`)** means changes to your code take effect immediately without reinstalling.

## Step 4: Test It

```powershell
juniper-audit --help
juniper-audit hello
```

## Adding More Commands

### Simple Command

```python
@app.command()
def list():
    """List all audits."""
    print_table([
        {"id": 1, "area": "Production", "score": 85},
        {"id": 2, "area": "Warehouse", "score": 72},
    ])
```

### Command with Arguments

```python
@app.command()
def show(
    audit_id: int = typer.Argument(..., help="Audit ID to display"),
):
    """Show details for a specific audit."""
    print_success(f"Showing audit #{audit_id}")
```

### Command with Options

```python
@app.command()
def create(
    area: str = typer.Argument(..., help="Area to audit"),
    auditor: str = typer.Option(None, "--auditor", "-a", help="Auditor name"),
    score: int = typer.Option(0, "--score", "-s", help="Initial score"),
):
    """Create a new audit."""
    auditor = auditor or "Anonymous"
    print_success(f"Created audit for {area} by {auditor} (score: {score})")
```

Usage:
```powershell
juniper-audit create "Production Floor" --auditor "John" --score 75
juniper-audit create "Warehouse" -a "Jane" -s 80
```

## Adding Database Support

### 1. Update dependencies in pyproject.toml

```toml
dependencies = [
    "juniperware[cli,db]",   # Add db
]
```

### 2. Reinstall

```powershell
pip install -e ./tools/juniper_audit
```

### 3. Create models (models.py)

```python
"""Database models for juniper-audit."""

from sqlalchemy import String, Integer
from sqlalchemy.orm import Mapped, mapped_column
from juniperware.db import Base, NameDescriptionMixin

class Audit(Base, NameDescriptionMixin):
    __tablename__ = "audits"

    area: Mapped[str] = mapped_column(String(100))
    auditor: Mapped[str] = mapped_column(String(100))
    score: Mapped[int] = mapped_column(Integer, default=0)
```

### 4. Use in cli.py

```python
from juniperware.db import init_db, get_session
from .models import Audit

@app.callback()
def main(verbose: bool = typer.Option(False, "--verbose", "-v")):
    """5S audit management tool."""
    setup_logging(level="DEBUG" if verbose else "INFO")
    init_db()  # Create tables if they don't exist


@app.command()
def create(
    area: str = typer.Argument(..., help="Area name"),
    auditor: str = typer.Option("Anonymous", "--auditor", "-a"),
):
    """Create a new audit."""
    with get_session() as session:
        audit = Audit(name=f"Audit - {area}", area=area, auditor=auditor)
        session.add(audit)
        session.commit()
        print_success(f"Created audit #{audit.id} for {area}")


@app.command()
def list():
    """List all audits."""
    with get_session() as session:
        audits = session.query(Audit).all()
        data = [{"id": a.id, "area": a.area, "auditor": a.auditor, "score": a.score} for a in audits]
        print_table(data, title="All Audits")
```

## File Organization for Larger Tools

As your tool grows:

```
juniper_audit/
├── juniper_audit/
│   ├── __init__.py
│   ├── __main__.py
│   ├── cli.py              # Main CLI commands
│   ├── models.py           # Database models
│   ├── services.py         # Business logic
│   └── commands/           # Group related commands
│       ├── __init__.py
│       ├── audit.py        # Audit-related commands
│       └── report.py       # Report-related commands
└── pyproject.toml
```

## Checklist for New Tools

- [ ] Create folder structure
- [ ] Write pyproject.toml with correct name and dependencies
- [ ] Create __init__.py with version
- [ ] Create __main__.py
- [ ] Create cli.py with at least one command
- [ ] Install with `pip install -e ./tools/juniper_yourtool`
- [ ] Test with `juniper-yourtool --help`
