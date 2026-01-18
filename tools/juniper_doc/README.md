# Juniper Doc

Auto-generate documentation from code - documentation that can't drift.

## Overview

Juniper Doc generates documentation directly from source code:

- **Python modules**: Docstrings, signatures, parameters
- **CLI commands**: Typer/Click command documentation
- **API endpoints**: FastAPI route documentation
- **Multiple formats**: Markdown and JSON output

## Installation

```bash
cd tools/juniper_doc
pip install -e .
```

## Quick Start

```bash
# Generate full documentation
juniper-doc generate src/

# Generate for single module
juniper-doc module src/models.py

# Show documentation coverage
juniper-doc stats src/
```

## Commands

### `generate` - Full Documentation

```bash
# Basic usage
juniper-doc generate src/

# Output to file
juniper-doc generate . -o docs/API.md

# JSON format
juniper-doc generate . --format json

# Include private members
juniper-doc generate . --private
```

### `module` - Single Module Docs

```bash
# Document a module
juniper-doc module src/models.py

# Output to file
juniper-doc module mymodule.py -o docs/mymodule.md

# JSON format
juniper-doc module src/utils.py --format json
```

### `cli` - CLI Command Docs

```bash
# Find and document CLI commands
juniper-doc cli src/

# Output to file
juniper-doc cli . -o docs/CLI.md
```

### `api` - API Endpoint Docs

```bash
# Find and document API endpoints
juniper-doc api src/routes/

# Output to file
juniper-doc api . -o docs/API.md
```

### `stats` - Documentation Coverage

```bash
juniper-doc stats src/
```

Output:
```
Documentation Statistics
========================================
Modules:   8/10 (80.0%)
Classes:   15/18 (83.3%)
Functions: 42/50 (84.0%)
----------------------------------------
Overall:   65/78 (83.3%)
```

## Output Format

### Markdown Structure

```markdown
# Project Name

## Table of Contents
- [Modules](#modules)
- [CLI Commands](#cli-commands)
- [API Endpoints](#api-endpoints)

## Modules

### `mymodule.utils`
Module docstring here.

#### class `MyClass`
Class docstring.

**Attributes:**
- `name` (str) - The name

**Methods:**
- `process(data: str) -> bool`
  Process the data.

#### `def my_function(param: str) -> int`
Function docstring.

**Parameters:**
- `param` (str) - Parameter description

**Returns:**
- `int` - Return description

## CLI Commands

### `process`
Process files.

**Arguments:**
- `path` (Path) - Input path

**Options:**
- `--output, -o` (Path) *(optional)* - Output path

## API Endpoints

### `GET` /users
List all users.

**Parameters:**
- `page` (int) *(optional)* Default: `1` - Page number
```

## JSON Output

```json
{
  "name": "myproject",
  "path": "/path/to/project",
  "modules": [...],
  "cli_commands": [...],
  "api_endpoints": [...]
}
```

## Docstring Formats

Juniper Doc parses common docstring formats:

### Google Style
```python
def function(param: str) -> int:
    """Do something.

    Args:
        param: The input parameter.

    Returns:
        The result value.

    Raises:
        ValueError: If param is invalid.

    Examples:
        >>> function("test")
        42
    """
```

### NumPy Style
```python
def function(param: str) -> int:
    """
    Do something.

    Parameters
    ----------
    param : str
        The input parameter.

    Returns
    -------
    int
        The result value.
    """
```

## Integration

### With juniper-map

```bash
# Generate architecture diagram and docs
juniper-map mermaid src/ -o docs/architecture.md
juniper-doc generate src/ -o docs/API.md
```

### With juniper-check

```bash
# Check docs coverage in CI
juniper-doc stats src/
# Returns non-zero if coverage below threshold
```

## Philosophy

> "Documentation that can't drift."

Juniper Doc:
- Generates from source of truth (code)
- No manual sync required
- Catches undocumented code
- Single command to regenerate
