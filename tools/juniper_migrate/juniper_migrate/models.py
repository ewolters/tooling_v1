"""
Data models for Juniper Migrate.

Generalized from Django-specific migrations to support any Python code changes.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Optional


class ChangeType(Enum):
    """Types of code changes supported."""
    # Class-level changes
    ADD_CLASS = "add_class"
    REMOVE_CLASS = "remove_class"
    RENAME_CLASS = "rename_class"

    # Attribute/field changes
    ADD_FIELD = "add_field"
    REMOVE_FIELD = "remove_field"
    RENAME_FIELD = "rename_field"
    CHANGE_FIELD = "change_field"

    # Method changes
    ADD_METHOD = "add_method"
    REMOVE_METHOD = "remove_method"
    RENAME_METHOD = "rename_method"

    # Decorator changes
    ADD_DECORATOR = "add_decorator"
    REMOVE_DECORATOR = "remove_decorator"

    # Import changes
    ADD_IMPORT = "add_import"
    REMOVE_IMPORT = "remove_import"

    # Generic changes
    REPLACE_LINE = "replace_line"
    INSERT_AFTER = "insert_after"
    INSERT_BEFORE = "insert_before"


@dataclass
class FieldSpec:
    """
    Specification for a class attribute/field.

    Generic enough to work with dataclasses, Django models, Pydantic, etc.
    """
    name: str
    field_type: str  # e.g., "str", "int", "models.CharField", "Field(default=...)"
    default: Optional[str] = None  # String representation of default value
    nullable: bool = False
    options: dict[str, Any] = field(default_factory=dict)  # Additional field options

    def to_code(self, style: str = "dataclass") -> str:
        """
        Generate Python code for this field.

        Args:
            style: One of "dataclass", "django", "pydantic", "attrs", "plain"
        """
        if style == "django":
            return self._to_django()
        elif style == "pydantic":
            return self._to_pydantic()
        elif style == "attrs":
            return self._to_attrs()
        elif style == "plain":
            return self._to_plain()
        else:  # dataclass
            return self._to_dataclass()

    def _to_dataclass(self) -> str:
        """Generate dataclass field code."""
        type_hint = self.field_type
        if self.nullable and not self.field_type.startswith("Optional"):
            type_hint = f"Optional[{self.field_type}]"

        if self.default is not None:
            if self.options.get("use_field", False):
                return f"{self.name}: {type_hint} = field(default={self.default})"
            return f"{self.name}: {type_hint} = {self.default}"
        elif self.nullable:
            return f"{self.name}: {type_hint} = None"
        else:
            return f"{self.name}: {type_hint}"

    def _to_django(self) -> str:
        """Generate Django model field code."""
        field_type = self.field_type
        opts = []

        if self.nullable:
            opts.append("null=True")
            opts.append("blank=True")

        if self.default is not None:
            opts.append(f"default={self.default}")

        for key, value in self.options.items():
            if isinstance(value, str):
                opts.append(f"{key}='{value}'")
            elif isinstance(value, bool):
                opts.append(f"{key}={value}")
            else:
                opts.append(f"{key}={value}")

        opts_str = ", ".join(opts)
        if opts_str:
            return f"models.{field_type}({opts_str})"
        return f"models.{field_type}()"

    def _to_pydantic(self) -> str:
        """Generate Pydantic field code."""
        type_hint = self.field_type
        if self.nullable and not self.field_type.startswith("Optional"):
            type_hint = f"Optional[{self.field_type}]"

        if self.default is not None:
            return f"{self.name}: {type_hint} = {self.default}"
        elif self.nullable:
            return f"{self.name}: {type_hint} = None"
        else:
            return f"{self.name}: {type_hint}"

    def _to_attrs(self) -> str:
        """Generate attrs field code."""
        if self.default is not None:
            return f"{self.name} = attr.ib(default={self.default})"
        return f"{self.name} = attr.ib()"

    def _to_plain(self) -> str:
        """Generate plain class attribute code."""
        if self.default is not None:
            return f"{self.name} = {self.default}"
        return f"{self.name} = None"


@dataclass
class MethodSpec:
    """Specification for a class method."""
    name: str
    args: list[str] = field(default_factory=list)  # ["self", "x: int", "y: str = ''"]
    return_type: Optional[str] = None
    body: str = "pass"
    decorators: list[str] = field(default_factory=list)  # ["@property", "@staticmethod"]
    docstring: Optional[str] = None

    def to_code(self, indent: str = "    ") -> str:
        """Generate Python code for this method."""
        lines = []

        # Decorators
        for dec in self.decorators:
            dec_str = dec if dec.startswith("@") else f"@{dec}"
            lines.append(f"{indent}{dec_str}")

        # Method signature
        args_str = ", ".join(self.args) if self.args else "self"
        if "self" not in args_str and "cls" not in args_str:
            args_str = f"self, {args_str}" if args_str else "self"

        ret_str = f" -> {self.return_type}" if self.return_type else ""
        lines.append(f"{indent}def {self.name}({args_str}){ret_str}:")

        # Docstring
        if self.docstring:
            lines.append(f'{indent}    """{self.docstring}"""')

        # Body
        for body_line in self.body.split("\n"):
            lines.append(f"{indent}    {body_line}")

        return "\n".join(lines)


@dataclass
class ClassSpec:
    """Specification for a class definition."""
    name: str
    bases: list[str] = field(default_factory=list)  # ["BaseModel", "SomeMixin"]
    fields: list[FieldSpec] = field(default_factory=list)
    methods: list[MethodSpec] = field(default_factory=list)
    decorators: list[str] = field(default_factory=list)
    docstring: Optional[str] = None
    meta: dict[str, Any] = field(default_factory=dict)  # For Django Meta class, etc.
    style: str = "dataclass"  # "dataclass", "django", "pydantic", "attrs", "plain"

    def to_code(self, indent: str = "") -> str:
        """Generate Python code for this class."""
        lines = []

        # Decorators
        for dec in self.decorators:
            dec_str = dec if dec.startswith("@") else f"@{dec}"
            lines.append(f"{indent}{dec_str}")

        # Class definition
        bases_str = f"({', '.join(self.bases)})" if self.bases else ""
        lines.append(f"{indent}class {self.name}{bases_str}:")

        # Docstring
        if self.docstring:
            lines.append(f'{indent}    """{self.docstring}"""')

        # Fields
        for fld in self.fields:
            lines.append(f"{indent}    {fld.to_code(self.style)}")

        # Methods
        for method in self.methods:
            lines.append("")  # Blank line before method
            lines.append(method.to_code(f"{indent}    "))

        # Meta class (for Django, etc.)
        if self.meta:
            lines.append("")
            lines.append(f"{indent}    class Meta:")
            for key, value in self.meta.items():
                if isinstance(value, str):
                    lines.append(f"{indent}        {key} = '{value}'")
                else:
                    lines.append(f"{indent}        {key} = {value}")

        # Empty class needs pass
        if not self.fields and not self.methods and not self.meta and not self.docstring:
            lines.append(f"{indent}    pass")

        return "\n".join(lines)


@dataclass
class ChangeSpec:
    """
    Specification for a single code change.
    """
    id: str  # Unique identifier for this change
    change_type: ChangeType
    description: str

    # Target location
    file_path: Optional[Path] = None  # Can be set later by executor
    target_class: Optional[str] = None  # Class to modify
    target_method: Optional[str] = None  # Method to modify
    target_line: Optional[int] = None  # For line-based operations

    # Change content (use whichever applies)
    field: Optional[FieldSpec] = None
    method: Optional[MethodSpec] = None
    class_spec: Optional[ClassSpec] = None

    # For rename operations
    old_name: Optional[str] = None
    new_name: Optional[str] = None

    # For decorator operations
    decorator: Optional[str] = None

    # For import operations
    import_statement: Optional[str] = None

    # For line operations
    old_line: Optional[str] = None
    new_line: Optional[str] = None

    # Validation
    pre_condition: Optional[str] = None  # Code that must exist
    post_condition: Optional[str] = None  # Code that must result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ChangeSpec":
        """Create ChangeSpec from dictionary (e.g., YAML)."""
        change_type = ChangeType(data["change_type"])

        spec = cls(
            id=data.get("id", "unnamed"),
            change_type=change_type,
            description=data.get("description", ""),
            target_class=data.get("target_class"),
            target_method=data.get("target_method"),
            target_line=data.get("target_line"),
            old_name=data.get("old_name"),
            new_name=data.get("new_name"),
            decorator=data.get("decorator"),
            import_statement=data.get("import_statement"),
            old_line=data.get("old_line"),
            new_line=data.get("new_line"),
            pre_condition=data.get("pre_condition"),
            post_condition=data.get("post_condition"),
        )

        # Parse field spec
        if "field" in data:
            field_data = data["field"]
            spec.field = FieldSpec(
                name=field_data["name"],
                field_type=field_data.get("field_type", "str"),
                default=field_data.get("default"),
                nullable=field_data.get("nullable", False),
                options=field_data.get("options", {}),
            )

        # Parse method spec
        if "method" in data:
            method_data = data["method"]
            spec.method = MethodSpec(
                name=method_data["name"],
                args=method_data.get("args", []),
                return_type=method_data.get("return_type"),
                body=method_data.get("body", "pass"),
                decorators=method_data.get("decorators", []),
                docstring=method_data.get("docstring"),
            )

        # Parse class spec
        if "class_spec" in data:
            class_data = data["class_spec"]
            fields = [
                FieldSpec(
                    name=f["name"],
                    field_type=f.get("field_type", "str"),
                    default=f.get("default"),
                    nullable=f.get("nullable", False),
                    options=f.get("options", {}),
                )
                for f in class_data.get("fields", [])
            ]
            methods = [
                MethodSpec(
                    name=m["name"],
                    args=m.get("args", []),
                    return_type=m.get("return_type"),
                    body=m.get("body", "pass"),
                    decorators=m.get("decorators", []),
                    docstring=m.get("docstring"),
                )
                for m in class_data.get("methods", [])
            ]
            spec.class_spec = ClassSpec(
                name=class_data["name"],
                bases=class_data.get("bases", []),
                fields=fields,
                methods=methods,
                decorators=class_data.get("decorators", []),
                docstring=class_data.get("docstring"),
                meta=class_data.get("meta", {}),
                style=class_data.get("style", "dataclass"),
            )

        return spec


@dataclass
class ChangeSet:
    """
    A collection of related changes to apply together.
    """
    id: str
    description: str
    changes: list[ChangeSpec] = field(default_factory=list)

    # Target file(s)
    target_file: Optional[Path] = None  # Single file
    target_pattern: Optional[str] = None  # Glob pattern for multiple files

    # Metadata
    author: Optional[str] = None
    date: Optional[str] = None
    tags: list[str] = field(default_factory=list)

    @classmethod
    def from_yaml(cls, yaml_str: str) -> "ChangeSet":
        """Parse a ChangeSet from YAML string."""
        import yaml
        data = yaml.safe_load(yaml_str)
        return cls.from_dict(data)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ChangeSet":
        """Create ChangeSet from dictionary."""
        changes = [
            ChangeSpec.from_dict(c) for c in data.get("changes", [])
        ]

        target_file = None
        if "target_file" in data:
            target_file = Path(data["target_file"])

        return cls(
            id=data.get("id", "unnamed"),
            description=data.get("description", ""),
            changes=changes,
            target_file=target_file,
            target_pattern=data.get("target_pattern"),
            author=data.get("author"),
            date=data.get("date"),
            tags=data.get("tags", []),
        )

    @classmethod
    def from_file(cls, path: Path) -> "ChangeSet":
        """Load ChangeSet from YAML file."""
        content = path.read_text(encoding="utf-8")
        return cls.from_yaml(content)


@dataclass
class EditResult:
    """Result of an AST edit operation."""
    success: bool
    modified_source: Optional[str] = None
    error: Optional[str] = None
    line_number: Optional[int] = None
    change_id: Optional[str] = None


@dataclass
class MigrationPlan:
    """Plan for a migration operation."""
    change_set: ChangeSet
    target_file: Path
    backup_path: Optional[Path] = None
    edits: list[EditResult] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        """Check if plan can be applied."""
        return len(self.errors) == 0 and all(e.success for e in self.edits)

    @property
    def preview(self) -> Optional[str]:
        """Get preview of final modified source."""
        if self.edits and self.edits[-1].modified_source:
            return self.edits[-1].modified_source
        return None


@dataclass
class MigrationResult:
    """Result of a migration operation."""
    success: bool
    plan: MigrationPlan
    applied: bool = False
    rolled_back: bool = False
    error: Optional[str] = None
