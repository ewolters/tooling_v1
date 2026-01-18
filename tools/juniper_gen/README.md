# Juniper Gen

Code generation from templates - scaffold, don't architect.

## Overview

Juniper Gen generates boilerplate code from templates and specifications:

- **Models**: Dataclasses, Pydantic, SQLAlchemy
- **CLI Commands**: Typer-based commands
- **API Endpoints**: FastAPI CRUD routes
- **Tests**: pytest test files
- **Tools**: Complete Juniper tool scaffolds

## Installation

```bash
cd tools/juniper_gen
pip install -e .
```

## Quick Start

```bash
# Generate a model
juniper-gen model User --fields "id:int,name:str,email:str"

# Generate with Pydantic
juniper-gen model User --pydantic --fields "id:int,name:str"

# Preview without writing
juniper-gen model User --fields "id:int,name:str" --dry-run
```

## Commands

### `model` - Generate Data Models

```bash
# Dataclass (default)
juniper-gen model User --fields "id:int,name:str,email:str,active:bool?"

# Pydantic model
juniper-gen model User --pydantic --fields "id:int,name:str,email:str"

# SQLAlchemy model
juniper-gen model User --sqlalchemy --fields "id:int,name:str,created_at:datetime"

# With output path
juniper-gen model User --fields "id:int,name:str" -o src/models/user.py
```

Field syntax:
- `name:type` - Required field
- `name:type?` - Optional field
- Types: `str`, `int`, `float`, `bool`, `datetime`, `list`, `dict`, etc.

### `cli` - Generate CLI Commands

```bash
# Basic command
juniper-gen cli process --params "@path:Path,verbose:bool?"

# Standalone app
juniper-gen cli scan --standalone --params "@target:str,output:Path?"
```

Parameter syntax:
- `@name:type` - Positional argument
- `name:type` - Option
- `name:type?` - Optional (with default None)

### `api` - Generate FastAPI Endpoints

```bash
# Basic CRUD
juniper-gen api User --fields "name:str,email:str"

# With database dependency
juniper-gen api Product --db --fields "name:str,price:float,stock:int"

# Custom ID type
juniper-gen api Item --id-type str --fields "name:str"
```

Generates:
- List endpoint (GET /users)
- Get by ID (GET /users/{id})
- Create (POST /users)
- Update (PATCH /users/{id})
- Delete (DELETE /users/{id})

### `test` - Generate Test Files

```bash
# Unit tests
juniper-gen test User --module myapp.models --fields "id:int,name:str"

# API tests
juniper-gen test UserAPI --type api --fields "name:str,email:str"

# CLI tests
juniper-gen test process --type cli
```

### `tool` - Generate Complete Tool

```bash
# Create a new Juniper tool
juniper-gen tool juniper-foo --description "Does foo things"

# Specify output directory
juniper-gen tool juniper-bar -o ./tools
```

Creates:
- `pyproject.toml`
- `README.md`
- `package/__init__.py`
- `package/cli.py`
- `package/models.py`

### `templates` - List Available Templates

```bash
juniper-gen templates
```

### `from-spec` - Generate from JSON Spec

```bash
juniper-gen from-spec spec.json
juniper-gen from-spec spec.json --dry-run
```

Example spec.json:
```json
{
    "name": "User",
    "template_type": "model",
    "fields": [
        {"name": "id", "type": "int", "required": true},
        {"name": "name", "type": "str", "required": true},
        {"name": "email", "type": "str", "required": true}
    ],
    "context": {
        "use_pydantic": true
    }
}
```

## Template Types

| Type | Command | Description |
|------|---------|-------------|
| `model` | `juniper-gen model` | Data models |
| `cli_command` | `juniper-gen cli` | CLI commands |
| `api_endpoint` | `juniper-gen api` | API routes |
| `test` | `juniper-gen test` | Test files |
| `tool` | `juniper-gen tool` | Complete tools |

## Custom Templates

Use custom Jinja2 templates:

```bash
juniper-gen model User --template my-template.j2 --fields "id:int,name:str"
```

### Template Variables

Common variables available in all templates:

| Variable | Description |
|----------|-------------|
| `name` | Original name |
| `name_snake` | snake_case |
| `name_pascal` | PascalCase |
| `name_camel` | camelCase |
| `name_kebab` | kebab-case |
| `fields` | List of field specs |
| `parameters` | List of parameter specs |

### Template Filters

| Filter | Example | Result |
|--------|---------|--------|
| `snake_case` | `{{ "MyName" \| snake_case }}` | `my_name` |
| `pascal_case` | `{{ "my_name" \| pascal_case }}` | `MyName` |
| `camel_case` | `{{ "my_name" \| camel_case }}` | `myName` |
| `kebab_case` | `{{ "my_name" \| kebab_case }}` | `my-name` |

## Philosophy

> "Scaffold, don't architect."

Juniper Gen:
- Generates starting points, not finished code
- Uses simple templates, not complex logic
- Reduces boilerplate, doesn't eliminate thinking
- Pairs with canon specs for spec → code workflows
