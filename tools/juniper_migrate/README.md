# Juniper Migrate

Safe Python code migration tool with AST editing, backup, and rollback support.

## Overview

Juniper Migrate helps you make safe, repeatable changes to Python code through:

- **YAML-based change specifications** - Define changes declaratively
- **AST-based editing** - Accurate code modification using Python's AST
- **Automatic backups** - Every change creates a timestamped backup
- **Rollback support** - Restore from any backup with one command
- **Syntax validation** - All changes are validated before and after
- **Dry-run mode** - Preview changes without applying them

## Installation

```bash
cd tools/juniper_migrate
pip install -e .
```

## Quick Start

### 1. Create a change specification

```yaml
# migration.yaml
id: add-created-at-field
description: Add created_at timestamp to User model
target_file: models.py

changes:
  - id: add-timestamp
    change_type: add_field
    description: Add created_at field with auto_now_add
    target_class: User
    field:
      name: created_at
      field_type: DateTimeField
      options:
        auto_now_add: true
```

### 2. Preview the changes

```bash
juniper-migrate plan migration.yaml
```

### 3. Apply the migration

```bash
juniper-migrate apply migration.yaml
```

### 4. If something goes wrong, rollback

```bash
juniper-migrate rollback .juniper-migrate/backups/models_20240101_120000.py.bak
```

## Commands

### `juniper-migrate plan <yaml-file>`

Preview changes without applying them. Validates the change specification and shows what would be modified.

Options:
- `--root, -r`: Project root directory

### `juniper-migrate apply <yaml-file>`

Apply the migration. Creates a backup before making changes.

Options:
- `--root, -r`: Project root directory
- `--dry-run, -n`: Preview without making changes
- `--no-backup`: Skip backup (use with caution)
- `--yes, -y`: Skip confirmation prompt

### `juniper-migrate rollback <backup-file>`

Restore a file from backup.

Options:
- `--target, -t`: Target file to restore (auto-detected if not specified)
- `--yes, -y`: Skip confirmation prompt

### `juniper-migrate status`

Show backup status and recent migrations.

Options:
- `--root, -r`: Project root directory
- `--json`: Output as JSON

### `juniper-migrate validate <file>`

Check that a Python file has valid syntax.

### `juniper-migrate cleanup`

Remove old backup files.

Options:
- `--root, -r`: Project root directory
- `--keep, -k`: Number of recent backups to keep (default: 10)
- `--yes, -y`: Skip confirmation prompt

### `juniper-migrate init`

Create example YAML migration files.

Options:
- `--output, -o`: Output directory for example files

## Change Types

### Class Operations

| Type | Description |
|------|-------------|
| `add_class` | Add a new class to the file |
| `remove_class` | Remove a class from the file |
| `rename_class` | Rename a class |

### Field/Attribute Operations

| Type | Description |
|------|-------------|
| `add_field` | Add a field to a class |
| `remove_field` | Remove a field from a class |
| `rename_field` | Rename a field |
| `change_field` | Modify a field definition |

### Method Operations

| Type | Description |
|------|-------------|
| `add_method` | Add a method to a class |
| `remove_method` | Remove a method from a class |
| `rename_method` | Rename a method |

### Decorator Operations

| Type | Description |
|------|-------------|
| `add_decorator` | Add a decorator to a class or method |
| `remove_decorator` | Remove a decorator |

### Import Operations

| Type | Description |
|------|-------------|
| `add_import` | Add an import statement |
| `remove_import` | Remove an import statement |

### Line Operations

| Type | Description |
|------|-------------|
| `replace_line` | Replace a specific line |
| `insert_after` | Insert content after a line |
| `insert_before` | Insert content before a line |

## YAML Schema

### ChangeSet (top-level)

```yaml
id: string              # Unique identifier
description: string     # Human-readable description
target_file: path       # Target Python file
author: string          # Optional author
date: string            # Optional date
tags: [string]          # Optional tags
changes: [ChangeSpec]   # List of changes
```

### ChangeSpec

```yaml
id: string              # Unique identifier
change_type: string     # One of the change types above
description: string     # What this change does

# Target location
target_class: string    # Class to modify
target_method: string   # Method to modify (for method operations)
target_line: int        # Line number (for line operations)

# For field operations
field:
  name: string          # Field name
  field_type: string    # Type (e.g., "str", "int", "CharField")
  default: string       # Default value as Python expression
  nullable: bool        # Whether field can be null
  options: {}           # Additional options (Django field kwargs, etc.)

# For method operations
method:
  name: string          # Method name
  args: [string]        # Arguments (e.g., ["self", "x: int"])
  return_type: string   # Return type annotation
  body: string          # Method body (multi-line allowed)
  decorators: [string]  # Decorators (e.g., ["@property"])
  docstring: string     # Docstring

# For class operations
class_spec:
  name: string          # Class name
  bases: [string]       # Base classes
  decorators: [string]  # Class decorators
  docstring: string     # Class docstring
  style: string         # "dataclass", "django", "pydantic", "attrs", "plain"
  fields: [FieldSpec]   # List of fields
  methods: [MethodSpec] # List of methods
  meta: {}              # Meta class attributes (Django)

# For rename operations
old_name: string        # Original name
new_name: string        # New name

# For decorator operations
decorator: string       # Decorator (e.g., "@property")

# For import operations
import_statement: string  # Full import (e.g., "from typing import Optional")

# For line operations
old_line: string        # Line to match (for replace)
new_line: string        # New line content
```

## Field Styles

Juniper Migrate auto-detects the class style and generates appropriate field code:

### Dataclass
```python
@dataclass
class User:
    name: str
    age: int = 0
    email: Optional[str] = None
```

### Django Model
```python
class User(models.Model):
    name = models.CharField(max_length=100)
    age = models.IntegerField(default=0)
    email = models.EmailField(null=True, blank=True)
```

### Pydantic
```python
class User(BaseModel):
    name: str
    age: int = 0
    email: Optional[str] = None
```

### Plain Class
```python
class User:
    name = None
    age = 0
    email = None
```

## Examples

### Add a Django model field

```yaml
id: add-django-field
description: Add email field to User model
target_file: models.py

changes:
  - id: add-email
    change_type: add_field
    description: Add email field
    target_class: User
    field:
      name: email
      field_type: EmailField
      nullable: true
      options:
        unique: true
```

### Add a dataclass with fields

```yaml
id: add-config
description: Add configuration dataclass
target_file: config.py

changes:
  - id: add-import
    change_type: add_import
    description: Add dataclass import
    import_statement: "from dataclasses import dataclass, field"

  - id: add-class
    change_type: add_class
    description: Add AppConfig class
    class_spec:
      name: AppConfig
      decorators: ["dataclass"]
      style: dataclass
      docstring: Application configuration.
      fields:
        - name: debug
          field_type: bool
          default: "False"
        - name: log_level
          field_type: str
          default: '"INFO"'
        - name: features
          field_type: "list[str]"
          default: "field(default_factory=list)"
          options:
            use_field: true
```

### Add a method with decorator

```yaml
id: add-property
description: Add full_name property to User
target_file: models.py

changes:
  - id: add-full-name
    change_type: add_method
    description: Add full_name property
    target_class: User
    method:
      name: full_name
      args: ["self"]
      return_type: str
      decorators: ["@property"]
      body: 'return f"{self.first_name} {self.last_name}"'
      docstring: Get user's full name.
```

## Backup and Recovery

Backups are stored in `.juniper-migrate/backups/` with timestamps:

```
.juniper-migrate/
  backups/
    models_20240101_120000.py.bak
    models_20240101_130000.py.bak
    config_20240102_090000.py.bak
```

Use `juniper-migrate status` to see recent backups and `juniper-migrate rollback` to restore.

## Programmatic Usage

```python
from juniper_migrate import ChangeSet, MigrateExecutor

# Load from YAML
change_set = ChangeSet.from_file("migration.yaml")

# Or create programmatically
from juniper_migrate import ChangeSpec, ChangeType, FieldSpec

change_set = ChangeSet(
    id="my-migration",
    description="Add field to User",
    target_file=Path("models.py"),
    changes=[
        ChangeSpec(
            id="add-status",
            change_type=ChangeType.ADD_FIELD,
            description="Add status field",
            target_class="User",
            field=FieldSpec(name="status", field_type="str", default='"active"'),
        )
    ],
)

# Execute
executor = MigrateExecutor()
plan = executor.plan(change_set)

if plan.is_valid:
    result = executor.apply(plan)
    print(f"Success: {result.success}")
```
