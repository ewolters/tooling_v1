"""
Model collector - extracts class and model definitions from Python code.
"""

from pathlib import Path
from typing import Optional
import ast
import re

from ..models import ModelInfo, FieldInfo, MethodInfo, Location, Framework
from .base import BaseCollector


# Patterns for detecting frameworks from base classes
FRAMEWORK_BASES = {
    # Django
    "Model": Framework.DJANGO,
    "models.Model": Framework.DJANGO,
    "django.db.models.Model": Framework.DJANGO,
    # SQLAlchemy
    "Base": Framework.SQLALCHEMY,
    "DeclarativeBase": Framework.SQLALCHEMY,
    "sqlalchemy.orm.DeclarativeBase": Framework.SQLALCHEMY,
    # Pydantic
    "BaseModel": Framework.PYDANTIC,
    "pydantic.BaseModel": Framework.PYDANTIC,
    # Dataclasses (detected via decorator)
}


# Django field type patterns
DJANGO_FIELD_TYPES = {
    "CharField", "TextField", "IntegerField", "FloatField", "DecimalField",
    "BooleanField", "NullBooleanField", "DateField", "DateTimeField", "TimeField",
    "EmailField", "URLField", "UUIDField", "SlugField", "FileField", "ImageField",
    "ForeignKey", "OneToOneField", "ManyToManyField", "AutoField", "BigAutoField",
    "SmallAutoField", "BigIntegerField", "SmallIntegerField", "PositiveIntegerField",
    "PositiveSmallIntegerField", "PositiveBigIntegerField", "BinaryField", "DurationField",
    "GenericIPAddressField", "JSONField",
}


class ModelCollector(BaseCollector):
    """Collects model/class definitions from Python code."""

    def __init__(
        self,
        root: Path,
        exclude_patterns: Optional[list[str]] = None,
        include_patterns: Optional[list[str]] = None,
        frameworks: Optional[list[Framework]] = None,
    ):
        """
        Initialize model collector.

        Args:
            root: Root directory
            exclude_patterns: Patterns to exclude
            include_patterns: Patterns to include
            frameworks: Only collect models for these frameworks
        """
        super().__init__(root, exclude_patterns, include_patterns)
        self.frameworks = frameworks

    def collect(self) -> list[ModelInfo]:
        """Collect all model definitions."""
        models = []
        for path in self.iter_files(extensions=[".py"]):
            try:
                content = path.read_text(encoding="utf-8", errors="ignore")
                file_models = self._extract_models(content, path)
                for model in file_models:
                    if self.frameworks and model.framework not in self.frameworks:
                        continue
                    models.append(model)
            except Exception:
                continue
        return models

    def _extract_models(self, content: str, path: Path) -> list[ModelInfo]:
        """Extract model definitions from Python source."""
        try:
            tree = ast.parse(content)
        except SyntaxError:
            return []

        models = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                model = self._process_class(node, path, content)
                if model:
                    models.append(model)
        return models

    def _process_class(self, node: ast.ClassDef, path: Path, content: str) -> Optional[ModelInfo]:
        """Process a class definition into ModelInfo."""
        # Get base class names
        bases = []
        for base in node.bases:
            if isinstance(base, ast.Name):
                bases.append(base.id)
            elif isinstance(base, ast.Attribute):
                bases.append(self._get_attribute_name(base))

        # Detect framework
        framework = self._detect_framework(node, bases)

        # Get decorators
        decorators = []
        for dec in node.decorator_list:
            if isinstance(dec, ast.Name):
                decorators.append(dec.id)
            elif isinstance(dec, ast.Attribute):
                decorators.append(self._get_attribute_name(dec))
            elif isinstance(dec, ast.Call):
                if isinstance(dec.func, ast.Name):
                    decorators.append(dec.func.id)
                elif isinstance(dec.func, ast.Attribute):
                    decorators.append(self._get_attribute_name(dec.func))

        # Check for dataclass decorator
        if "dataclass" in decorators:
            framework = Framework.DATACLASSES

        # Get docstring
        docstring = ast.get_docstring(node)

        # Get table name (for ORM models)
        table_name = self._extract_table_name(node, framework)

        # Extract fields
        fields = self._extract_fields(node, framework, content)

        # Extract methods
        methods = self._extract_methods(node, path)

        return ModelInfo(
            name=node.name,
            location=Location(self.relative_path(path), node.lineno, node.col_offset),
            bases=bases,
            fields=fields,
            methods=methods,
            decorators=decorators,
            framework=framework,
            table_name=table_name,
            docstring=docstring,
        )

    def _detect_framework(self, node: ast.ClassDef, bases: list[str]) -> Framework:
        """Detect which framework a class uses."""
        for base in bases:
            if base in FRAMEWORK_BASES:
                return FRAMEWORK_BASES[base]
        return Framework.UNKNOWN

    def _extract_table_name(self, node: ast.ClassDef, framework: Framework) -> Optional[str]:
        """Extract table name from ORM model."""
        if framework == Framework.DJANGO:
            # Look for Meta class with db_table
            for item in node.body:
                if isinstance(item, ast.ClassDef) and item.name == "Meta":
                    for meta_item in item.body:
                        if isinstance(meta_item, ast.Assign):
                            for target in meta_item.targets:
                                if isinstance(target, ast.Name) and target.id == "db_table":
                                    if isinstance(meta_item.value, ast.Constant):
                                        return meta_item.value.value
        elif framework == Framework.SQLALCHEMY:
            # Look for __tablename__
            for item in node.body:
                if isinstance(item, ast.Assign):
                    for target in item.targets:
                        if isinstance(target, ast.Name) and target.id == "__tablename__":
                            if isinstance(item.value, ast.Constant):
                                return item.value.value
        return None

    def _extract_fields(
        self, node: ast.ClassDef, framework: Framework, content: str
    ) -> list[FieldInfo]:
        """Extract fields from a class definition."""
        fields = []

        for item in node.body:
            if isinstance(item, ast.AnnAssign):
                # Annotated assignment: field: Type = value
                field = self._process_annotated_assign(item, framework)
                if field:
                    fields.append(field)
            elif isinstance(item, ast.Assign):
                # Regular assignment: field = value (Django style)
                for target in item.targets:
                    if isinstance(target, ast.Name):
                        field = self._process_assign(target, item.value, framework)
                        if field:
                            fields.append(field)

        return fields

    def _process_annotated_assign(
        self, node: ast.AnnAssign, framework: Framework
    ) -> Optional[FieldInfo]:
        """Process an annotated assignment into a FieldInfo."""
        if not isinstance(node.target, ast.Name):
            return None

        name = node.target.id
        if name.startswith("_"):
            return None

        type_annotation = self._get_type_annotation(node.annotation)
        default_value = None
        is_required = True

        if node.value:
            default_value = ast.unparse(node.value) if hasattr(ast, "unparse") else "..."
            is_required = False

        return FieldInfo(
            name=name,
            type_annotation=type_annotation,
            default_value=default_value,
            is_required=is_required,
        )

    def _process_assign(
        self, target: ast.Name, value: ast.AST, framework: Framework
    ) -> Optional[FieldInfo]:
        """Process a regular assignment into a FieldInfo."""
        name = target.id
        if name.startswith("_") and name != "__tablename__":
            return None

        # Django field detection
        if framework == Framework.DJANGO and isinstance(value, ast.Call):
            return self._process_django_field(name, value)

        # SQLAlchemy mapped_column detection
        if framework == Framework.SQLALCHEMY and isinstance(value, ast.Call):
            func_name = ""
            if isinstance(value.func, ast.Name):
                func_name = value.func.id
            elif isinstance(value.func, ast.Attribute):
                func_name = value.func.attr

            if func_name == "mapped_column":
                return self._process_sqlalchemy_field(name, value)

        return None

    def _process_django_field(self, name: str, call: ast.Call) -> Optional[FieldInfo]:
        """Process a Django model field."""
        func_name = ""
        if isinstance(call.func, ast.Name):
            func_name = call.func.id
        elif isinstance(call.func, ast.Attribute):
            func_name = call.func.attr

        if func_name not in DJANGO_FIELD_TYPES:
            return None

        is_pk = func_name in ("AutoField", "BigAutoField", "SmallAutoField")
        is_fk = func_name in ("ForeignKey", "OneToOneField")
        fk_target = None

        if is_fk and call.args:
            if isinstance(call.args[0], ast.Constant):
                fk_target = call.args[0].value
            elif isinstance(call.args[0], ast.Name):
                fk_target = call.args[0].id

        # Check for primary_key=True
        for keyword in call.keywords:
            if keyword.arg == "primary_key" and isinstance(keyword.value, ast.Constant):
                is_pk = keyword.value.value

        return FieldInfo(
            name=name,
            type_annotation=func_name,
            is_primary_key=is_pk,
            is_foreign_key=is_fk,
            foreign_key_target=fk_target,
        )

    def _process_sqlalchemy_field(self, name: str, call: ast.Call) -> Optional[FieldInfo]:
        """Process a SQLAlchemy mapped_column field."""
        type_annotation = None
        is_pk = False

        for keyword in call.keywords:
            if keyword.arg == "primary_key" and isinstance(keyword.value, ast.Constant):
                is_pk = keyword.value.value

        # Try to get type from first arg
        if call.args and isinstance(call.args[0], ast.Call):
            if isinstance(call.args[0].func, ast.Name):
                type_annotation = call.args[0].func.id

        return FieldInfo(
            name=name,
            type_annotation=type_annotation,
            is_primary_key=is_pk,
        )

    def _extract_methods(self, node: ast.ClassDef, path: Path) -> list[MethodInfo]:
        """Extract methods from a class definition."""
        methods = []
        for item in node.body:
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                method = self._process_method(item, path)
                methods.append(method)
        return methods

    def _process_method(self, node: ast.FunctionDef | ast.AsyncFunctionDef, path: Path) -> MethodInfo:
        """Process a method definition."""
        decorators = []
        is_classmethod = False
        is_staticmethod = False
        is_property = False

        for dec in node.decorator_list:
            if isinstance(dec, ast.Name):
                decorators.append(dec.id)
                if dec.id == "classmethod":
                    is_classmethod = True
                elif dec.id == "staticmethod":
                    is_staticmethod = True
                elif dec.id == "property":
                    is_property = True
            elif isinstance(dec, ast.Attribute):
                decorators.append(self._get_attribute_name(dec))

        # Get parameters
        params = []
        for arg in node.args.args:
            params.append(arg.arg)

        # Get return type
        return_type = None
        if node.returns:
            return_type = self._get_type_annotation(node.returns)

        return MethodInfo(
            name=node.name,
            location=Location(self.relative_path(path), node.lineno, node.col_offset),
            parameters=params,
            return_type=return_type,
            decorators=decorators,
            is_async=isinstance(node, ast.AsyncFunctionDef),
            is_classmethod=is_classmethod,
            is_staticmethod=is_staticmethod,
            is_property=is_property,
            docstring=ast.get_docstring(node),
        )

    def _get_attribute_name(self, node: ast.Attribute) -> str:
        """Get full dotted name from an Attribute node."""
        parts = []
        current = node
        while isinstance(current, ast.Attribute):
            parts.append(current.attr)
            current = current.value
        if isinstance(current, ast.Name):
            parts.append(current.id)
        return ".".join(reversed(parts))

    def _get_type_annotation(self, node: ast.AST) -> str:
        """Get string representation of a type annotation."""
        if hasattr(ast, "unparse"):
            return ast.unparse(node)
        elif isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Constant):
            return str(node.value)
        elif isinstance(node, ast.Subscript):
            return f"{self._get_type_annotation(node.value)}[...]"
        return "Unknown"
