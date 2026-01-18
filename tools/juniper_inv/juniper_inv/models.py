"""
Data models for Juniper Inv.

These models represent the structural census of codebases - comprehensive
information about what exists, where it exists, and how things relate.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Optional
import json


class Framework(Enum):
    """Detected frameworks."""
    DJANGO = "django"
    FASTAPI = "fastapi"
    FLASK = "flask"
    SQLALCHEMY = "sqlalchemy"
    PYDANTIC = "pydantic"
    DATACLASSES = "dataclasses"
    TYPER = "typer"
    CLICK = "click"
    PYTEST = "pytest"
    UNKNOWN = "unknown"


class EndpointMethod(Enum):
    """HTTP methods for endpoints."""
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    PATCH = "PATCH"
    DELETE = "DELETE"
    HEAD = "HEAD"
    OPTIONS = "OPTIONS"
    ANY = "ANY"


class ConfigFormat(Enum):
    """Configuration file formats."""
    PYTHON = "python"
    YAML = "yaml"
    TOML = "toml"
    JSON = "json"
    INI = "ini"
    ENV = "env"
    UNKNOWN = "unknown"


@dataclass
class Location:
    """Source location information."""
    file: str
    line: int
    column: int = 0
    end_line: Optional[int] = None

    def __str__(self) -> str:
        return f"{self.file}:{self.line}"

    def to_dict(self) -> dict:
        return {
            "file": self.file,
            "line": self.line,
            "column": self.column,
            "end_line": self.end_line,
        }


@dataclass
class FieldInfo:
    """Information about a class field/attribute."""
    name: str
    type_annotation: Optional[str] = None
    default_value: Optional[str] = None
    is_required: bool = True
    is_primary_key: bool = False
    is_foreign_key: bool = False
    foreign_key_target: Optional[str] = None
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "type": self.type_annotation,
            "default": self.default_value,
            "required": self.is_required,
            "primary_key": self.is_primary_key,
            "foreign_key": self.is_foreign_key,
            "fk_target": self.foreign_key_target,
            "metadata": self.metadata,
        }


@dataclass
class MethodInfo:
    """Information about a method/function."""
    name: str
    location: Location
    parameters: list[str] = field(default_factory=list)
    return_type: Optional[str] = None
    decorators: list[str] = field(default_factory=list)
    is_async: bool = False
    is_classmethod: bool = False
    is_staticmethod: bool = False
    is_property: bool = False
    docstring: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "location": self.location.to_dict(),
            "parameters": self.parameters,
            "return_type": self.return_type,
            "decorators": self.decorators,
            "is_async": self.is_async,
            "is_classmethod": self.is_classmethod,
            "is_staticmethod": self.is_staticmethod,
            "is_property": self.is_property,
            "docstring": self.docstring,
        }


@dataclass
class ModelInfo:
    """Information about a data model/class."""
    name: str
    location: Location
    bases: list[str] = field(default_factory=list)
    fields: list[FieldInfo] = field(default_factory=list)
    methods: list[MethodInfo] = field(default_factory=list)
    decorators: list[str] = field(default_factory=list)
    framework: Framework = Framework.UNKNOWN
    table_name: Optional[str] = None  # For ORM models
    docstring: Optional[str] = None
    metadata: dict = field(default_factory=dict)

    @property
    def field_count(self) -> int:
        return len(self.fields)

    @property
    def method_count(self) -> int:
        return len(self.methods)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "location": self.location.to_dict(),
            "bases": self.bases,
            "fields": [f.to_dict() for f in self.fields],
            "methods": [m.to_dict() for m in self.methods],
            "decorators": self.decorators,
            "framework": self.framework.value,
            "table_name": self.table_name,
            "docstring": self.docstring,
            "metadata": self.metadata,
        }


@dataclass
class EndpointInfo:
    """Information about an API endpoint."""
    path: str
    method: EndpointMethod
    location: Location
    function_name: str
    parameters: list[str] = field(default_factory=list)
    query_params: list[str] = field(default_factory=list)
    body_schema: Optional[str] = None
    response_schema: Optional[str] = None
    decorators: list[str] = field(default_factory=list)
    is_async: bool = False
    docstring: Optional[str] = None
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "method": self.method.value,
            "location": self.location.to_dict(),
            "function": self.function_name,
            "parameters": self.parameters,
            "query_params": self.query_params,
            "body_schema": self.body_schema,
            "response_schema": self.response_schema,
            "decorators": self.decorators,
            "is_async": self.is_async,
            "docstring": self.docstring,
            "tags": self.tags,
        }


@dataclass
class ConfigInfo:
    """Information about a configuration file."""
    path: str
    format: ConfigFormat
    keys: list[str] = field(default_factory=list)
    has_secrets: bool = False
    secret_keys: list[str] = field(default_factory=list)
    env_vars: list[str] = field(default_factory=list)
    size_bytes: int = 0

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "format": self.format.value,
            "keys": self.keys,
            "has_secrets": self.has_secrets,
            "secret_keys": self.secret_keys,
            "env_vars": self.env_vars,
            "size_bytes": self.size_bytes,
        }


@dataclass
class DependencyInfo:
    """Information about a dependency."""
    name: str
    version_spec: Optional[str] = None
    installed_version: Optional[str] = None
    is_dev: bool = False
    is_optional: bool = False
    source: str = "unknown"  # pyproject.toml, requirements.txt, etc.
    extras: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "version_spec": self.version_spec,
            "installed_version": self.installed_version,
            "is_dev": self.is_dev,
            "is_optional": self.is_optional,
            "source": self.source,
            "extras": self.extras,
        }


@dataclass
class ImportInfo:
    """Information about an import statement."""
    module: str
    names: list[str] = field(default_factory=list)  # Empty = import module
    alias: Optional[str] = None
    is_from_import: bool = False
    location: Optional[Location] = None

    def to_dict(self) -> dict:
        return {
            "module": self.module,
            "names": self.names,
            "alias": self.alias,
            "is_from": self.is_from_import,
            "location": self.location.to_dict() if self.location else None,
        }


@dataclass
class FileInfo:
    """Information about a source file."""
    path: str
    language: str
    lines: int
    size_bytes: int
    imports: list[ImportInfo] = field(default_factory=list)
    models: list[str] = field(default_factory=list)  # Model names in this file
    functions: list[str] = field(default_factory=list)  # Top-level function names
    has_tests: bool = False
    has_docstring: bool = False

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "language": self.language,
            "lines": self.lines,
            "size_bytes": self.size_bytes,
            "imports": [i.to_dict() for i in self.imports],
            "models": self.models,
            "functions": self.functions,
            "has_tests": self.has_tests,
            "has_docstring": self.has_docstring,
        }


@dataclass
class RepoInfo:
    """Information about a repository."""
    name: str
    path: str
    vcs: Optional[str] = None  # git, hg, svn, etc.
    branch: Optional[str] = None
    commit: Optional[str] = None
    remote_url: Optional[str] = None
    frameworks: list[Framework] = field(default_factory=list)
    python_version: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "path": self.path,
            "vcs": self.vcs,
            "branch": self.branch,
            "commit": self.commit,
            "remote_url": self.remote_url,
            "frameworks": [f.value for f in self.frameworks],
            "python_version": self.python_version,
        }


@dataclass
class Inventory:
    """Complete inventory of a codebase."""
    repo: RepoInfo
    files: list[FileInfo] = field(default_factory=list)
    models: list[ModelInfo] = field(default_factory=list)
    endpoints: list[EndpointInfo] = field(default_factory=list)
    configs: list[ConfigInfo] = field(default_factory=list)
    dependencies: list[DependencyInfo] = field(default_factory=list)
    collected_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def total_files(self) -> int:
        return len(self.files)

    @property
    def total_lines(self) -> int:
        return sum(f.lines for f in self.files)

    @property
    def total_models(self) -> int:
        return len(self.models)

    @property
    def total_endpoints(self) -> int:
        return len(self.endpoints)

    @property
    def total_dependencies(self) -> int:
        return len(self.dependencies)

    def to_dict(self) -> dict:
        return {
            "repo": self.repo.to_dict(),
            "files": [f.to_dict() for f in self.files],
            "models": [m.to_dict() for m in self.models],
            "endpoints": [e.to_dict() for e in self.endpoints],
            "configs": [c.to_dict() for c in self.configs],
            "dependencies": [d.to_dict() for d in self.dependencies],
            "collected_at": self.collected_at.isoformat(),
            "summary": {
                "total_files": self.total_files,
                "total_lines": self.total_lines,
                "total_models": self.total_models,
                "total_endpoints": self.total_endpoints,
                "total_dependencies": self.total_dependencies,
            },
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, default=str)


@dataclass
class Snapshot:
    """A saved inventory snapshot for comparison."""
    id: str
    name: str
    inventory: Inventory
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    tags: list[str] = field(default_factory=list)
    notes: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "inventory": self.inventory.to_dict(),
            "created_at": self.created_at.isoformat(),
            "tags": self.tags,
            "notes": self.notes,
        }


@dataclass
class InventoryDiff:
    """Differences between two inventories."""
    added_models: list[str] = field(default_factory=list)
    removed_models: list[str] = field(default_factory=list)
    modified_models: list[str] = field(default_factory=list)
    added_endpoints: list[str] = field(default_factory=list)
    removed_endpoints: list[str] = field(default_factory=list)
    added_dependencies: list[str] = field(default_factory=list)
    removed_dependencies: list[str] = field(default_factory=list)
    version_changes: dict[str, tuple[str, str]] = field(default_factory=dict)
    file_count_delta: int = 0
    line_count_delta: int = 0

    @property
    def has_changes(self) -> bool:
        return bool(
            self.added_models or self.removed_models or self.modified_models or
            self.added_endpoints or self.removed_endpoints or
            self.added_dependencies or self.removed_dependencies or
            self.version_changes
        )

    def to_dict(self) -> dict:
        return {
            "added_models": self.added_models,
            "removed_models": self.removed_models,
            "modified_models": self.modified_models,
            "added_endpoints": self.added_endpoints,
            "removed_endpoints": self.removed_endpoints,
            "added_dependencies": self.added_dependencies,
            "removed_dependencies": self.removed_dependencies,
            "version_changes": self.version_changes,
            "file_count_delta": self.file_count_delta,
            "line_count_delta": self.line_count_delta,
        }
