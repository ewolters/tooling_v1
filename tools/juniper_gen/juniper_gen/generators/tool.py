"""
Tool generator - generates complete Juniper tools.
"""

from ..models import TemplateType
from .base import BaseGenerator


class ToolGenerator(BaseGenerator):
    """Generate complete Juniper tool scaffold."""

    template_type = TemplateType.TOOL
    template_name = "tool"

    def get_default_template(self) -> str:
        return '''"""
{{ name_pascal }} - {{ description | default("A Juniperware tool.") }}
"""

__version__ = "0.1.0"
'''

    def get_pyproject_template(self) -> str:
        return '''[build-system]
requires = ["setuptools>=68", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "{{ name_kebab }}"
version = "0.1.0"
description = "{{ description | default(name_pascal + ' - A Juniperware tool') }}"
readme = "README.md"
requires-python = ">=3.11"
license = {text = "MIT"}
authors = [
    {name = "Juniperware"}
]
classifiers = [
    "Development Status :: 3 - Alpha",
    "Environment :: Console",
    "Intended Audience :: Developers",
    "License :: OSI Approved :: MIT License",
    "Programming Language :: Python :: 3",
    "Programming Language :: Python :: 3.11",
    "Programming Language :: Python :: 3.12",
    "Programming Language :: Python :: 3.13",
]
dependencies = [
    "juniperware[cli]",
{% for dep in dependencies %}
    "{{ dep }}",
{% endfor %}
]

[project.scripts]
{{ name_kebab }} = "{{ name_snake }}.cli:app"

[tool.setuptools]
packages = ["{{ name_snake }}"]
'''

    def get_cli_template(self) -> str:
        return '''"""
CLI for {{ name_pascal }}.
"""

from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

from juniperware.cli import create_app, print_success, print_error, print_warning, print_info

app = create_app("{{ name_kebab }}", help="{{ description | default(name_pascal + ' - A Juniperware tool') }}")
console = Console()


@app.callback()
def main(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show verbose output"),
) -> None:
    """{{ description | default(name_pascal + ".") }}"""
    pass


@app.command()
def run(
    path: Path = typer.Argument(".", help="Path to process"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output file"),
    dry_run: bool = typer.Option(False, "--dry-run", "-n", help="Show what would be done"),
) -> None:
    """Run {{ name_snake }} on a path."""
    path = path.resolve()

    if not path.exists():
        print_error(f"Path does not exist: {path}")
        raise typer.Exit(1)

    print_info(f"Processing {path}...")

    if dry_run:
        print_warning("Dry run - no changes made")
        return

    # TODO: Implement {{ name_snake }} logic

    print_success("Done!")


@app.command()
def version() -> None:
    """Show version information."""
    from . import __version__
    print_info(f"{{ name_kebab }} v{__version__}")


if __name__ == "__main__":
    app()
'''

    def get_readme_template(self) -> str:
        return '''# {{ name_pascal }}

{{ description | default(name_pascal + " - A Juniperware tool.") }}

## Installation

```bash
cd tools/{{ name_snake }}
pip install -e .
```

## Usage

```bash
# Basic usage
{{ name_kebab }} run .

# With options
{{ name_kebab }} run . --output results.json

# Dry run
{{ name_kebab }} run . --dry-run

# Show version
{{ name_kebab }} version
```

## Commands

### `run`

Run {{ name_snake }} on a path.

```bash
{{ name_kebab }} run PATH [OPTIONS]
```

Options:
- `--output, -o PATH`: Save output to file
- `--dry-run, -n`: Show what would be done without making changes
- `--verbose, -v`: Show verbose output

## Development

```bash
# Install in development mode
pip install -e ".[dev]"

# Run tests
pytest
```
'''
