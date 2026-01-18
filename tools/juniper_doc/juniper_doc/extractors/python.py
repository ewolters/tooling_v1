"""
Python documentation extractor.
"""

import ast
import re
from pathlib import Path
from typing import Optional

from ..models import (
    ModuleDoc,
    ClassDoc,
    FunctionDoc,
    Parameter,
)


class PythonExtractor:
    """Extracts documentation from Python source files."""

    def __init__(self, root_path: Path):
        self.root_path = root_path.resolve()

    def extract_module(self, file_path: Path) -> Optional[ModuleDoc]:
        """Extract documentation from a Python file."""
        try:
            content = file_path.read_text(encoding="utf-8")
            tree = ast.parse(content, filename=str(file_path))
        except (SyntaxError, UnicodeDecodeError):
            return None

        # Determine module name
        try:
            relative = file_path.relative_to(self.root_path)
            if file_path.name == "__init__.py":
                parts = list(relative.parent.parts)
            else:
                parts = list(relative.with_suffix("").parts)
            module_name = ".".join(parts) if parts else file_path.stem
        except ValueError:
            module_name = file_path.stem

        # Extract module docstring
        module_docstring = ast.get_docstring(tree)

        # Extract __all__
        all_exports = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id == "__all__":
                        if isinstance(node.value, ast.List):
                            all_exports = [
                                elt.value for elt in node.value.elts
                                if isinstance(elt, ast.Constant)
                            ]

        # Extract imports
        imports = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(alias.name)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.append(node.module)

        # Extract classes
        classes = []
        for node in ast.iter_child_nodes(tree):
            if isinstance(node, ast.ClassDef):
                class_doc = self._extract_class(node)
                classes.append(class_doc)

        # Extract top-level functions
        functions = []
        for node in ast.iter_child_nodes(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                func_doc = self._extract_function(node)
                functions.append(func_doc)

        return ModuleDoc(
            name=module_name,
            path=file_path,
            docstring=module_docstring,
            classes=classes,
            functions=functions,
            imports=imports,
            all_exports=all_exports,
        )

    def _extract_class(self, node: ast.ClassDef) -> ClassDoc:
        """Extract documentation from a class definition."""
        docstring = ast.get_docstring(node)

        # Get base classes
        bases = []
        for base in node.bases:
            if isinstance(base, ast.Name):
                bases.append(base.id)
            elif isinstance(base, ast.Attribute):
                bases.append(base.attr)

        # Get decorators
        decorators = self._get_decorators(node)

        # Extract methods
        methods = []
        for item in node.body:
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                method_doc = self._extract_function(item)
                methods.append(method_doc)

        # Extract class attributes (from __init__ and class body)
        attributes = self._extract_class_attributes(node)

        return ClassDoc(
            name=node.name,
            docstring=docstring,
            bases=bases,
            methods=methods,
            attributes=attributes,
            decorators=decorators,
            line=node.lineno,
        )

    def _extract_function(self, node) -> FunctionDoc:
        """Extract documentation from a function definition."""
        docstring = ast.get_docstring(node)

        # Build signature
        signature = self._build_signature(node)

        # Get decorators
        decorators = self._get_decorators(node)

        # Parse parameters
        parameters = self._extract_parameters(node)

        # Parse docstring for additional info
        returns = None
        return_type = None
        raises = []
        examples = []

        if docstring:
            returns, raises, examples = self._parse_docstring(docstring)

        # Get return type from annotation
        if node.returns:
            return_type = self._get_annotation(node.returns)

        is_async = isinstance(node, ast.AsyncFunctionDef)

        return FunctionDoc(
            name=node.name,
            signature=signature,
            docstring=docstring,
            parameters=parameters,
            returns=returns,
            return_type=return_type,
            raises=raises,
            examples=examples,
            decorators=decorators,
            is_async=is_async,
            line=node.lineno,
        )

    def _extract_parameters(self, node) -> list[Parameter]:
        """Extract parameters from a function."""
        params = []

        args = node.args
        defaults = args.defaults
        num_defaults = len(defaults)
        num_args = len(args.args)

        for i, arg in enumerate(args.args):
            # Skip 'self' and 'cls'
            if arg.arg in ("self", "cls"):
                continue

            param_type = self._get_annotation(arg.annotation) if arg.annotation else None

            # Check for default value
            default_idx = i - (num_args - num_defaults)
            default = None
            required = True
            if default_idx >= 0:
                default = self._get_default_value(defaults[default_idx])
                required = False

            params.append(Parameter(
                name=arg.arg,
                type=param_type,
                default=default,
                required=required,
            ))

        # Handle *args
        if args.vararg:
            params.append(Parameter(
                name=f"*{args.vararg.arg}",
                type=self._get_annotation(args.vararg.annotation) if args.vararg.annotation else None,
                required=False,
            ))

        # Handle keyword-only args
        kw_defaults = args.kw_defaults
        for i, arg in enumerate(args.kwonlyargs):
            param_type = self._get_annotation(arg.annotation) if arg.annotation else None
            default = self._get_default_value(kw_defaults[i]) if kw_defaults[i] else None

            params.append(Parameter(
                name=arg.arg,
                type=param_type,
                default=default,
                required=kw_defaults[i] is None,
            ))

        # Handle **kwargs
        if args.kwarg:
            params.append(Parameter(
                name=f"**{args.kwarg.arg}",
                type=self._get_annotation(args.kwarg.annotation) if args.kwarg.annotation else None,
                required=False,
            ))

        return params

    def _extract_class_attributes(self, node: ast.ClassDef) -> list[Parameter]:
        """Extract class attributes from class definition."""
        attributes = []

        # Check class body for annotated assignments
        for item in node.body:
            if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                attr_type = self._get_annotation(item.annotation)
                default = self._get_default_value(item.value) if item.value else None

                attributes.append(Parameter(
                    name=item.target.id,
                    type=attr_type,
                    default=default,
                    required=item.value is None,
                ))

        # Check __init__ for self.x assignments
        for item in node.body:
            if isinstance(item, ast.FunctionDef) and item.name == "__init__":
                for stmt in ast.walk(item):
                    if isinstance(stmt, ast.Assign):
                        for target in stmt.targets:
                            if (isinstance(target, ast.Attribute) and
                                isinstance(target.value, ast.Name) and
                                target.value.id == "self"):
                                attr_name = target.attr
                                if not any(a.name == attr_name for a in attributes):
                                    attributes.append(Parameter(
                                        name=attr_name,
                                        required=True,
                                    ))

        return attributes

    def _build_signature(self, node) -> str:
        """Build function signature string."""
        params = []
        args = node.args

        # Regular args
        defaults = args.defaults
        num_defaults = len(defaults)
        num_args = len(args.args)

        for i, arg in enumerate(args.args):
            param_str = arg.arg
            if arg.annotation:
                param_str += f": {self._get_annotation(arg.annotation)}"

            default_idx = i - (num_args - num_defaults)
            if default_idx >= 0:
                default = self._get_default_value(defaults[default_idx])
                param_str += f" = {default}"

            params.append(param_str)

        # *args
        if args.vararg:
            param_str = f"*{args.vararg.arg}"
            if args.vararg.annotation:
                param_str += f": {self._get_annotation(args.vararg.annotation)}"
            params.append(param_str)
        elif args.kwonlyargs:
            params.append("*")

        # Keyword-only args
        for i, arg in enumerate(args.kwonlyargs):
            param_str = arg.arg
            if arg.annotation:
                param_str += f": {self._get_annotation(arg.annotation)}"
            if args.kw_defaults[i]:
                default = self._get_default_value(args.kw_defaults[i])
                param_str += f" = {default}"
            params.append(param_str)

        # **kwargs
        if args.kwarg:
            param_str = f"**{args.kwarg.arg}"
            if args.kwarg.annotation:
                param_str += f": {self._get_annotation(args.kwarg.annotation)}"
            params.append(param_str)

        # Return type
        return_str = ""
        if node.returns:
            return_str = f" -> {self._get_annotation(node.returns)}"

        prefix = "async " if isinstance(node, ast.AsyncFunctionDef) else ""
        return f"{prefix}def {node.name}({', '.join(params)}){return_str}"

    def _get_annotation(self, node) -> str:
        """Get string representation of a type annotation."""
        if node is None:
            return ""
        return ast.unparse(node)

    def _get_default_value(self, node) -> str:
        """Get string representation of a default value."""
        if node is None:
            return "None"
        return ast.unparse(node)

    def _get_decorators(self, node) -> list[str]:
        """Get list of decorator names."""
        decorators = []
        for dec in node.decorator_list:
            if isinstance(dec, ast.Name):
                decorators.append(dec.id)
            elif isinstance(dec, ast.Attribute):
                decorators.append(ast.unparse(dec))
            elif isinstance(dec, ast.Call):
                if isinstance(dec.func, ast.Name):
                    decorators.append(dec.func.id)
                elif isinstance(dec.func, ast.Attribute):
                    decorators.append(ast.unparse(dec.func))
        return decorators

    def _parse_docstring(self, docstring: str) -> tuple[Optional[str], list[str], list[str]]:
        """Parse docstring for returns, raises, and examples."""
        returns = None
        raises = []
        examples = []

        lines = docstring.split("\n")

        # Simple parsing for common docstring formats
        in_returns = False
        in_raises = False
        in_examples = False

        for line in lines:
            stripped = line.strip()
            lower = stripped.lower()

            if lower.startswith("returns:") or lower.startswith("return:"):
                in_returns = True
                in_raises = False
                in_examples = False
                rest = stripped.split(":", 1)[1].strip()
                if rest:
                    returns = rest
            elif lower.startswith("raises:"):
                in_returns = False
                in_raises = True
                in_examples = False
            elif lower.startswith("example") or lower.startswith(">>>"):
                in_returns = False
                in_raises = False
                in_examples = True
                if stripped.startswith(">>>"):
                    examples.append(stripped)
            elif in_returns and stripped and not stripped.endswith(":"):
                if returns:
                    returns += " " + stripped
                else:
                    returns = stripped
            elif in_raises and stripped:
                if stripped and not stripped.endswith(":"):
                    raises.append(stripped)
            elif in_examples:
                if stripped.startswith(">>>") or (stripped and examples):
                    examples.append(stripped)

        return returns, raises, examples
