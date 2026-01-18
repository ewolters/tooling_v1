"""
Models for juniper-doc.
"""

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Optional
import json


class DocType(str, Enum):
    """Types of documentation."""
    MODULE = "module"
    CLASS = "class"
    FUNCTION = "function"
    CLI = "cli"
    API = "api"
    MODEL = "model"


@dataclass
class Parameter:
    """A function/method parameter."""
    name: str
    type: Optional[str] = None
    default: Optional[str] = None
    description: Optional[str] = None
    required: bool = True

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "type": self.type,
            "default": self.default,
            "description": self.description,
            "required": self.required,
        }


@dataclass
class FunctionDoc:
    """Documentation for a function."""
    name: str
    signature: str
    docstring: Optional[str] = None
    parameters: list[Parameter] = field(default_factory=list)
    returns: Optional[str] = None
    return_type: Optional[str] = None
    raises: list[str] = field(default_factory=list)
    examples: list[str] = field(default_factory=list)
    decorators: list[str] = field(default_factory=list)
    is_async: bool = False
    line: int = 0

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "signature": self.signature,
            "docstring": self.docstring,
            "parameters": [p.to_dict() for p in self.parameters],
            "returns": self.returns,
            "return_type": self.return_type,
            "raises": self.raises,
            "examples": self.examples,
            "decorators": self.decorators,
            "is_async": self.is_async,
            "line": self.line,
        }


@dataclass
class ClassDoc:
    """Documentation for a class."""
    name: str
    docstring: Optional[str] = None
    bases: list[str] = field(default_factory=list)
    methods: list[FunctionDoc] = field(default_factory=list)
    attributes: list[Parameter] = field(default_factory=list)
    decorators: list[str] = field(default_factory=list)
    line: int = 0

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "docstring": self.docstring,
            "bases": self.bases,
            "methods": [m.to_dict() for m in self.methods],
            "attributes": [a.to_dict() for a in self.attributes],
            "decorators": self.decorators,
            "line": self.line,
        }


@dataclass
class ModuleDoc:
    """Documentation for a module."""
    name: str
    path: Path
    docstring: Optional[str] = None
    classes: list[ClassDoc] = field(default_factory=list)
    functions: list[FunctionDoc] = field(default_factory=list)
    imports: list[str] = field(default_factory=list)
    all_exports: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "path": str(self.path),
            "docstring": self.docstring,
            "classes": [c.to_dict() for c in self.classes],
            "functions": [f.to_dict() for f in self.functions],
            "imports": self.imports,
            "all_exports": self.all_exports,
        }


@dataclass
class CLICommand:
    """Documentation for a CLI command."""
    name: str
    help: Optional[str] = None
    usage: Optional[str] = None
    arguments: list[Parameter] = field(default_factory=list)
    options: list[Parameter] = field(default_factory=list)
    subcommands: list["CLICommand"] = field(default_factory=list)
    examples: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "help": self.help,
            "usage": self.usage,
            "arguments": [a.to_dict() for a in self.arguments],
            "options": [o.to_dict() for o in self.options],
            "subcommands": [s.to_dict() for s in self.subcommands],
            "examples": self.examples,
        }


@dataclass
class APIEndpoint:
    """Documentation for an API endpoint."""
    path: str
    method: str
    summary: Optional[str] = None
    description: Optional[str] = None
    parameters: list[Parameter] = field(default_factory=list)
    request_body: Optional[dict] = None
    responses: dict = field(default_factory=dict)
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "method": self.method,
            "summary": self.summary,
            "description": self.description,
            "parameters": [p.to_dict() for p in self.parameters],
            "request_body": self.request_body,
            "responses": self.responses,
            "tags": self.tags,
        }


@dataclass
class Documentation:
    """Full documentation for a project."""
    name: str
    path: Path
    modules: list[ModuleDoc] = field(default_factory=list)
    cli_commands: list[CLICommand] = field(default_factory=list)
    api_endpoints: list[APIEndpoint] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "path": str(self.path),
            "modules": [m.to_dict() for m in self.modules],
            "cli_commands": [c.to_dict() for c in self.cli_commands],
            "api_endpoints": [e.to_dict() for e in self.api_endpoints],
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)
