"""
Models for code generation.
"""

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Optional
import json


class TemplateType(str, Enum):
    """Types of templates available."""
    MODEL = "model"
    CLI_COMMAND = "cli_command"
    API_ENDPOINT = "api_endpoint"
    TEST = "test"
    MIGRATION = "migration"
    TOOL = "tool"
    CUSTOM = "custom"


@dataclass
class FieldSpec:
    """Specification for a model field."""
    name: str
    type: str
    default: Optional[str] = None
    required: bool = True
    description: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "type": self.type,
            "default": self.default,
            "required": self.required,
            "description": self.description,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "FieldSpec":
        return cls(
            name=data["name"],
            type=data["type"],
            default=data.get("default"),
            required=data.get("required", True),
            description=data.get("description"),
        )


@dataclass
class ParameterSpec:
    """Specification for a function/endpoint parameter."""
    name: str
    type: str
    default: Optional[str] = None
    required: bool = True
    description: Optional[str] = None
    source: str = "query"  # query, path, body, header

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "type": self.type,
            "default": self.default,
            "required": self.required,
            "description": self.description,
            "source": self.source,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ParameterSpec":
        return cls(
            name=data["name"],
            type=data["type"],
            default=data.get("default"),
            required=data.get("required", True),
            description=data.get("description"),
            source=data.get("source", "query"),
        )


@dataclass
class GeneratorSpec:
    """Specification for what to generate."""
    name: str
    template_type: TemplateType
    output_path: Path
    context: dict = field(default_factory=dict)
    fields: list[FieldSpec] = field(default_factory=list)
    parameters: list[ParameterSpec] = field(default_factory=list)
    custom_template: Optional[Path] = None

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "template_type": self.template_type.value,
            "output_path": str(self.output_path),
            "context": self.context,
            "fields": [f.to_dict() for f in self.fields],
            "parameters": [p.to_dict() for p in self.parameters],
            "custom_template": str(self.custom_template) if self.custom_template else None,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "GeneratorSpec":
        return cls(
            name=data["name"],
            template_type=TemplateType(data["template_type"]),
            output_path=Path(data["output_path"]),
            context=data.get("context", {}),
            fields=[FieldSpec.from_dict(f) for f in data.get("fields", [])],
            parameters=[ParameterSpec.from_dict(p) for p in data.get("parameters", [])],
            custom_template=Path(data["custom_template"]) if data.get("custom_template") else None,
        )


@dataclass
class GeneratorResult:
    """Result of code generation."""
    specs: list[GeneratorSpec]
    generated_files: list[Path] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    dry_run: bool = False

    @property
    def success(self) -> bool:
        return len(self.errors) == 0

    @property
    def total_generated(self) -> int:
        return len(self.generated_files)

    def to_dict(self) -> dict:
        return {
            "specs": [s.to_dict() for s in self.specs],
            "generated_files": [str(p) for p in self.generated_files],
            "errors": self.errors,
            "dry_run": self.dry_run,
            "success": self.success,
            "total_generated": self.total_generated,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)


@dataclass
class Template:
    """A code template."""
    name: str
    template_type: TemplateType
    path: Path
    description: Optional[str] = None
    variables: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "template_type": self.template_type.value,
            "path": str(self.path),
            "description": self.description,
            "variables": self.variables,
        }


@dataclass
class ProjectContext:
    """Context about the current project for templates."""
    name: str
    path: Path
    python_version: str = "3.11"
    has_pyproject: bool = False
    has_db: bool = False
    has_api: bool = False
    has_cli: bool = False
    namespace: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "path": str(self.path),
            "python_version": self.python_version,
            "has_pyproject": self.has_pyproject,
            "has_db": self.has_db,
            "has_api": self.has_api,
            "has_cli": self.has_cli,
            "namespace": self.namespace,
        }

    @classmethod
    def from_path(cls, path: Path) -> "ProjectContext":
        """Detect project context from a path."""
        path = path.resolve()
        name = path.name

        has_pyproject = (path / "pyproject.toml").exists()
        has_db = False
        has_api = False
        has_cli = False
        namespace = None
        python_version = "3.11"

        # Check pyproject.toml for dependencies
        if has_pyproject:
            try:
                import toml
                data = toml.loads((path / "pyproject.toml").read_text(encoding="utf-8"))
                deps = data.get("project", {}).get("dependencies", [])
                deps_str = " ".join(deps)

                has_db = "sqlalchemy" in deps_str.lower()
                has_api = "fastapi" in deps_str.lower() or "flask" in deps_str.lower()
                has_cli = "typer" in deps_str.lower() or "click" in deps_str.lower()

                # Get Python version
                py_req = data.get("project", {}).get("requires-python", ">=3.11")
                if ">=" in py_req:
                    python_version = py_req.replace(">=", "").strip()

                # Check for namespace
                packages = data.get("tool", {}).get("setuptools", {}).get("packages", [])
                if packages and "." in packages[0]:
                    namespace = packages[0].split(".")[0]
            except Exception:
                pass

        return cls(
            name=name,
            path=path,
            python_version=python_version,
            has_pyproject=has_pyproject,
            has_db=has_db,
            has_api=has_api,
            has_cli=has_cli,
            namespace=namespace,
        )
