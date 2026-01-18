"""
Juniper Migrate - Safe Python code migration tool.

Provides AST-based code modification with:
- Change specification via YAML
- Plan/preview before applying
- Automatic backup creation
- Rollback support
- Validation of generated code
"""

__version__ = "0.1.0"

from .models import (
    ChangeType,
    ChangeSpec,
    ChangeSet,
    FieldSpec,
    ClassSpec,
    MethodSpec,
    MigrationPlan,
    MigrationResult,
)
from .ast_editor import ASTEditor, EditResult
from .executor import MigrateExecutor

__all__ = [
    "ChangeType",
    "ChangeSpec",
    "ChangeSet",
    "FieldSpec",
    "ClassSpec",
    "MethodSpec",
    "MigrationPlan",
    "MigrationResult",
    "ASTEditor",
    "EditResult",
    "MigrateExecutor",
]
