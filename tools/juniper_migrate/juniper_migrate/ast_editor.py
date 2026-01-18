"""
AST Editor for Juniper Migrate.

Provides safe AST-based code modification with validation.
Generalized to work with any Python code, not just Django models.
"""

from __future__ import annotations
import ast
import re
from pathlib import Path
from typing import Optional

from .models import (
    ChangeSpec, ChangeType, EditResult, FieldSpec, MethodSpec, ClassSpec
)


class ASTEditor:
    """
    Edits Python files using AST parsing and text manipulation.

    Combines AST analysis for accuracy with text manipulation
    to preserve formatting where possible.
    """

    def __init__(self, source: str, file_path: Optional[Path] = None):
        """
        Initialize editor with source code.

        Args:
            source: Python source code to edit
            file_path: Optional path for error messages
        """
        self.source = source
        self.file_path = file_path
        self.lines = source.splitlines(keepends=True)
        self.tree = ast.parse(source)

    @classmethod
    def from_file(cls, path: Path) -> "ASTEditor":
        """Create editor from a file."""
        source = path.read_text(encoding="utf-8")
        return cls(source, path)

    def find_class(self, name: str) -> Optional[ast.ClassDef]:
        """Find a class definition by name."""
        for node in ast.walk(self.tree):
            if isinstance(node, ast.ClassDef) and node.name == name:
                return node
        return None

    def find_function(self, name: str, parent_class: Optional[str] = None) -> Optional[ast.FunctionDef]:
        """Find a function/method by name, optionally within a class."""
        if parent_class:
            class_node = self.find_class(parent_class)
            if not class_node:
                return None
            for node in class_node.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
                    return node
        else:
            for node in ast.walk(self.tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
                    return node
        return None

    def find_assignment(self, name: str, parent_class: Optional[str] = None) -> Optional[ast.Assign]:
        """Find an assignment by target name, optionally within a class."""
        search_nodes = []
        if parent_class:
            class_node = self.find_class(parent_class)
            if not class_node:
                return None
            search_nodes = class_node.body
        else:
            search_nodes = self.tree.body

        for node in search_nodes:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id == name:
                        return node
            elif isinstance(node, ast.AnnAssign):
                if isinstance(node.target, ast.Name) and node.target.id == name:
                    return node
        return None

    def find_import(self, module: str) -> Optional[ast.Import | ast.ImportFrom]:
        """Find an import statement by module name."""
        for node in self.tree.body:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name == module:
                        return node
            elif isinstance(node, ast.ImportFrom):
                if node.module == module:
                    return node
        return None

    def get_class_end_line(self, class_node: ast.ClassDef) -> int:
        """Get the last line number of a class definition."""
        last_line = class_node.lineno
        for node in ast.walk(class_node):
            if hasattr(node, "lineno"):
                last_line = max(last_line, node.lineno)
            if hasattr(node, "end_lineno") and node.end_lineno:
                last_line = max(last_line, node.end_lineno)
        return last_line

    def get_indent(self, node: ast.AST) -> str:
        """Get the indentation used at a node's position."""
        if hasattr(node, "col_offset"):
            return " " * node.col_offset
        return "    "

    def get_class_body_indent(self, class_node: ast.ClassDef) -> str:
        """Get the indentation used for class body."""
        for node in class_node.body:
            if hasattr(node, "col_offset"):
                return " " * node.col_offset
        return "    "

    def apply_change(self, change: ChangeSpec) -> EditResult:
        """Apply a single change to the source."""
        handlers = {
            ChangeType.ADD_CLASS: self._add_class,
            ChangeType.REMOVE_CLASS: self._remove_class,
            ChangeType.RENAME_CLASS: self._rename_class,
            ChangeType.ADD_FIELD: self._add_field,
            ChangeType.REMOVE_FIELD: self._remove_field,
            ChangeType.RENAME_FIELD: self._rename_field,
            ChangeType.CHANGE_FIELD: self._change_field,
            ChangeType.ADD_METHOD: self._add_method,
            ChangeType.REMOVE_METHOD: self._remove_method,
            ChangeType.RENAME_METHOD: self._rename_method,
            ChangeType.ADD_DECORATOR: self._add_decorator,
            ChangeType.REMOVE_DECORATOR: self._remove_decorator,
            ChangeType.ADD_IMPORT: self._add_import,
            ChangeType.REMOVE_IMPORT: self._remove_import,
            ChangeType.REPLACE_LINE: self._replace_line,
            ChangeType.INSERT_AFTER: self._insert_after,
            ChangeType.INSERT_BEFORE: self._insert_before,
        }

        handler = handlers.get(change.change_type)
        if not handler:
            return EditResult(
                success=False,
                error=f"Unsupported change type: {change.change_type}",
                change_id=change.id,
            )

        try:
            result = handler(change)
            result.change_id = change.id
            return result
        except Exception as e:
            return EditResult(
                success=False,
                error=str(e),
                change_id=change.id,
            )

    def _add_class(self, change: ChangeSpec) -> EditResult:
        """Add a new class to the file."""
        if not change.class_spec:
            return EditResult(success=False, error="No class_spec provided")

        # Check if class already exists
        existing = self.find_class(change.class_spec.name)
        if existing:
            return EditResult(
                success=False,
                error=f"Class '{change.class_spec.name}' already exists",
            )

        # Generate class code
        class_code = "\n\n" + change.class_spec.to_code() + "\n"

        # Append to end of file
        new_source = self.source.rstrip() + class_code

        if not self._validate_syntax(new_source):
            return EditResult(
                success=False,
                error="Generated invalid Python syntax",
            )

        return EditResult(
            success=True,
            modified_source=new_source,
            line_number=len(self.lines) + 1,
        )

    def _remove_class(self, change: ChangeSpec) -> EditResult:
        """Remove a class from the file."""
        class_name = change.target_class or (change.class_spec.name if change.class_spec else None)
        if not class_name:
            return EditResult(success=False, error="No target class specified")

        class_node = self.find_class(class_name)
        if not class_node:
            return EditResult(success=False, error=f"Class '{class_name}' not found")

        # Get line range
        start_line = class_node.lineno - 1
        end_line = self.get_class_end_line(class_node)

        # Include any decorators
        if class_node.decorator_list:
            start_line = min(d.lineno - 1 for d in class_node.decorator_list)

        new_lines = self.lines[:start_line] + self.lines[end_line:]
        new_source = "".join(new_lines)

        return EditResult(
            success=True,
            modified_source=new_source,
            line_number=start_line + 1,
        )

    def _rename_class(self, change: ChangeSpec) -> EditResult:
        """Rename a class."""
        if not change.old_name or not change.new_name:
            return EditResult(success=False, error="Both old_name and new_name required")

        class_node = self.find_class(change.old_name)
        if not class_node:
            return EditResult(success=False, error=f"Class '{change.old_name}' not found")

        # Replace in class definition line
        line_idx = class_node.lineno - 1
        old_line = self.lines[line_idx]
        pattern = rf"\bclass\s+{re.escape(change.old_name)}\b"
        new_line = re.sub(pattern, f"class {change.new_name}", old_line)

        if new_line == old_line:
            return EditResult(
                success=False,
                error=f"Could not find class definition for '{change.old_name}'",
            )

        new_lines = self.lines.copy()
        new_lines[line_idx] = new_line
        new_source = "".join(new_lines)

        return EditResult(
            success=True,
            modified_source=new_source,
            line_number=class_node.lineno,
        )

    def _add_field(self, change: ChangeSpec) -> EditResult:
        """Add a field/attribute to a class."""
        if not change.target_class:
            return EditResult(success=False, error="No target_class specified")
        if not change.field:
            return EditResult(success=False, error="No field specification provided")

        class_node = self.find_class(change.target_class)
        if not class_node:
            return EditResult(success=False, error=f"Class '{change.target_class}' not found")

        # Check if field already exists
        existing = self.find_assignment(change.field.name, change.target_class)
        if existing:
            return EditResult(
                success=False,
                error=f"Field '{change.field.name}' already exists in {change.target_class}",
            )

        # Determine style from class (check bases)
        style = self._detect_class_style(class_node)
        indent = self.get_class_body_indent(class_node)

        # Find insertion point (after last field assignment)
        insert_line = class_node.lineno  # After class definition
        for node in class_node.body:
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                end_line = getattr(node, "end_lineno", node.lineno) or node.lineno
                insert_line = max(insert_line, end_line)

        # Generate field code
        field_code = f"{indent}{change.field.to_code(style)}\n"

        new_lines = self.lines[:insert_line] + [field_code] + self.lines[insert_line:]
        new_source = "".join(new_lines)

        if not self._validate_syntax(new_source):
            return EditResult(
                success=False,
                error="Generated invalid Python syntax",
            )

        return EditResult(
            success=True,
            modified_source=new_source,
            line_number=insert_line + 1,
        )

    def _remove_field(self, change: ChangeSpec) -> EditResult:
        """Remove a field from a class."""
        if not change.target_class:
            return EditResult(success=False, error="No target_class specified")
        if not change.field:
            return EditResult(success=False, error="No field specification provided")

        field_node = self.find_assignment(change.field.name, change.target_class)
        if not field_node:
            return EditResult(
                success=False,
                error=f"Field '{change.field.name}' not found in {change.target_class}",
            )

        start_line = field_node.lineno - 1
        end_line = getattr(field_node, "end_lineno", field_node.lineno) or field_node.lineno

        new_lines = self.lines[:start_line] + self.lines[end_line:]
        new_source = "".join(new_lines)

        return EditResult(
            success=True,
            modified_source=new_source,
            line_number=start_line + 1,
        )

    def _rename_field(self, change: ChangeSpec) -> EditResult:
        """Rename a field in a class."""
        if not change.target_class:
            return EditResult(success=False, error="No target_class specified")
        if not change.old_name or not change.new_name:
            return EditResult(success=False, error="Both old_name and new_name required")

        field_node = self.find_assignment(change.old_name, change.target_class)
        if not field_node:
            return EditResult(
                success=False,
                error=f"Field '{change.old_name}' not found in {change.target_class}",
            )

        line_idx = field_node.lineno - 1
        old_line = self.lines[line_idx]

        # Replace the field name at start of assignment
        pattern = rf"^(\s*){re.escape(change.old_name)}(\s*[=:])"
        new_line = re.sub(pattern, rf"\g<1>{change.new_name}\g<2>", old_line)

        if new_line == old_line:
            return EditResult(
                success=False,
                error=f"Could not find '{change.old_name}' to rename",
            )

        new_lines = self.lines.copy()
        new_lines[line_idx] = new_line
        new_source = "".join(new_lines)

        return EditResult(
            success=True,
            modified_source=new_source,
            line_number=field_node.lineno,
        )

    def _change_field(self, change: ChangeSpec) -> EditResult:
        """Modify an existing field definition."""
        if not change.target_class:
            return EditResult(success=False, error="No target_class specified")
        if not change.field:
            return EditResult(success=False, error="No field specification provided")

        field_node = self.find_assignment(change.field.name, change.target_class)
        if not field_node:
            return EditResult(
                success=False,
                error=f"Field '{change.field.name}' not found in {change.target_class}",
            )

        class_node = self.find_class(change.target_class)
        style = self._detect_class_style(class_node) if class_node else "plain"

        line_idx = field_node.lineno - 1
        old_line = self.lines[line_idx]
        indent_match = re.match(r"^(\s*)", old_line)
        indent = indent_match.group(1) if indent_match else "    "

        end_line = getattr(field_node, "end_lineno", field_node.lineno) or field_node.lineno
        new_field_line = f"{indent}{change.field.to_code(style)}\n"

        new_lines = self.lines[:line_idx] + [new_field_line] + self.lines[end_line:]
        new_source = "".join(new_lines)

        if not self._validate_syntax(new_source):
            return EditResult(
                success=False,
                error="Generated invalid Python syntax",
            )

        return EditResult(
            success=True,
            modified_source=new_source,
            line_number=field_node.lineno,
        )

    def _add_method(self, change: ChangeSpec) -> EditResult:
        """Add a method to a class."""
        if not change.target_class:
            return EditResult(success=False, error="No target_class specified")
        if not change.method:
            return EditResult(success=False, error="No method specification provided")

        class_node = self.find_class(change.target_class)
        if not class_node:
            return EditResult(success=False, error=f"Class '{change.target_class}' not found")

        # Check if method already exists
        existing = self.find_function(change.method.name, change.target_class)
        if existing:
            return EditResult(
                success=False,
                error=f"Method '{change.method.name}' already exists in {change.target_class}",
            )

        # Find insertion point (end of class)
        insert_line = self.get_class_end_line(class_node)
        indent = self.get_class_body_indent(class_node)

        # Generate method code
        method_code = "\n" + change.method.to_code(indent) + "\n"

        new_lines = self.lines[:insert_line] + [method_code] + self.lines[insert_line:]
        new_source = "".join(new_lines)

        if not self._validate_syntax(new_source):
            return EditResult(
                success=False,
                error="Generated invalid Python syntax",
            )

        return EditResult(
            success=True,
            modified_source=new_source,
            line_number=insert_line + 1,
        )

    def _remove_method(self, change: ChangeSpec) -> EditResult:
        """Remove a method from a class."""
        if not change.target_class:
            return EditResult(success=False, error="No target_class specified")

        method_name = change.target_method or (change.method.name if change.method else None)
        if not method_name:
            return EditResult(success=False, error="No method name specified")

        method_node = self.find_function(method_name, change.target_class)
        if not method_node:
            return EditResult(
                success=False,
                error=f"Method '{method_name}' not found in {change.target_class}",
            )

        # Get line range including decorators
        start_line = method_node.lineno - 1
        if method_node.decorator_list:
            start_line = min(d.lineno - 1 for d in method_node.decorator_list)

        end_line = getattr(method_node, "end_lineno", method_node.lineno) or method_node.lineno

        new_lines = self.lines[:start_line] + self.lines[end_line:]
        new_source = "".join(new_lines)

        return EditResult(
            success=True,
            modified_source=new_source,
            line_number=start_line + 1,
        )

    def _rename_method(self, change: ChangeSpec) -> EditResult:
        """Rename a method in a class."""
        if not change.target_class:
            return EditResult(success=False, error="No target_class specified")
        if not change.old_name or not change.new_name:
            return EditResult(success=False, error="Both old_name and new_name required")

        method_node = self.find_function(change.old_name, change.target_class)
        if not method_node:
            return EditResult(
                success=False,
                error=f"Method '{change.old_name}' not found in {change.target_class}",
            )

        line_idx = method_node.lineno - 1
        old_line = self.lines[line_idx]
        pattern = rf"(\bdef\s+){re.escape(change.old_name)}(\s*\()"
        new_line = re.sub(pattern, rf"\g<1>{change.new_name}\g<2>", old_line)

        if new_line == old_line:
            return EditResult(
                success=False,
                error=f"Could not find method '{change.old_name}' to rename",
            )

        new_lines = self.lines.copy()
        new_lines[line_idx] = new_line
        new_source = "".join(new_lines)

        return EditResult(
            success=True,
            modified_source=new_source,
            line_number=method_node.lineno,
        )

    def _add_decorator(self, change: ChangeSpec) -> EditResult:
        """Add a decorator to a class or method."""
        if not change.decorator:
            return EditResult(success=False, error="No decorator specified")

        decorator = change.decorator if change.decorator.startswith("@") else f"@{change.decorator}"

        if change.target_method and change.target_class:
            # Add to method
            method_node = self.find_function(change.target_method, change.target_class)
            if not method_node:
                return EditResult(
                    success=False,
                    error=f"Method '{change.target_method}' not found",
                )
            target_node = method_node
        elif change.target_class:
            # Add to class
            class_node = self.find_class(change.target_class)
            if not class_node:
                return EditResult(success=False, error=f"Class '{change.target_class}' not found")
            target_node = class_node
        else:
            return EditResult(success=False, error="No target specified for decorator")

        # Find insertion point (before first decorator or before def/class)
        insert_line = target_node.lineno - 1
        if hasattr(target_node, "decorator_list") and target_node.decorator_list:
            insert_line = min(d.lineno - 1 for d in target_node.decorator_list)

        # Get indentation
        indent = " " * target_node.col_offset if hasattr(target_node, "col_offset") else ""
        decorator_line = f"{indent}{decorator}\n"

        new_lines = self.lines[:insert_line] + [decorator_line] + self.lines[insert_line:]
        new_source = "".join(new_lines)

        if not self._validate_syntax(new_source):
            return EditResult(
                success=False,
                error="Generated invalid Python syntax",
            )

        return EditResult(
            success=True,
            modified_source=new_source,
            line_number=insert_line + 1,
        )

    def _remove_decorator(self, change: ChangeSpec) -> EditResult:
        """Remove a decorator from a class or method."""
        if not change.decorator:
            return EditResult(success=False, error="No decorator specified")

        decorator_name = change.decorator.lstrip("@").split("(")[0]

        if change.target_method and change.target_class:
            target_node = self.find_function(change.target_method, change.target_class)
            if not target_node:
                return EditResult(
                    success=False,
                    error=f"Method '{change.target_method}' not found",
                )
        elif change.target_class:
            target_node = self.find_class(change.target_class)
            if not target_node:
                return EditResult(success=False, error=f"Class '{change.target_class}' not found")
        else:
            return EditResult(success=False, error="No target specified for decorator removal")

        if not hasattr(target_node, "decorator_list") or not target_node.decorator_list:
            return EditResult(
                success=False,
                error=f"No decorators found on target",
            )

        # Find the decorator to remove
        for dec in target_node.decorator_list:
            dec_name = None
            if isinstance(dec, ast.Name):
                dec_name = dec.id
            elif isinstance(dec, ast.Call) and isinstance(dec.func, ast.Name):
                dec_name = dec.func.id
            elif isinstance(dec, ast.Attribute):
                dec_name = dec.attr

            if dec_name == decorator_name:
                line_idx = dec.lineno - 1
                end_line = getattr(dec, "end_lineno", dec.lineno) or dec.lineno
                new_lines = self.lines[:line_idx] + self.lines[end_line:]
                new_source = "".join(new_lines)
                return EditResult(
                    success=True,
                    modified_source=new_source,
                    line_number=line_idx + 1,
                )

        return EditResult(
            success=False,
            error=f"Decorator '@{decorator_name}' not found",
        )

    def _add_import(self, change: ChangeSpec) -> EditResult:
        """Add an import statement."""
        if not change.import_statement:
            return EditResult(success=False, error="No import_statement specified")

        # Find last import line
        insert_line = 0
        for i, node in enumerate(self.tree.body):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                insert_line = node.lineno

        import_line = f"{change.import_statement}\n"
        new_lines = self.lines[:insert_line] + [import_line] + self.lines[insert_line:]
        new_source = "".join(new_lines)

        if not self._validate_syntax(new_source):
            return EditResult(
                success=False,
                error="Generated invalid Python syntax",
            )

        return EditResult(
            success=True,
            modified_source=new_source,
            line_number=insert_line + 1,
        )

    def _remove_import(self, change: ChangeSpec) -> EditResult:
        """Remove an import statement."""
        if not change.import_statement:
            return EditResult(success=False, error="No import_statement specified")

        # Find matching import
        for node in self.tree.body:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                line_idx = node.lineno - 1
                if change.import_statement.strip() in self.lines[line_idx]:
                    new_lines = self.lines[:line_idx] + self.lines[line_idx + 1:]
                    new_source = "".join(new_lines)
                    return EditResult(
                        success=True,
                        modified_source=new_source,
                        line_number=line_idx + 1,
                    )

        return EditResult(
            success=False,
            error=f"Import not found: {change.import_statement}",
        )

    def _replace_line(self, change: ChangeSpec) -> EditResult:
        """Replace a specific line."""
        if change.target_line is None:
            return EditResult(success=False, error="No target_line specified")
        if change.new_line is None:
            return EditResult(success=False, error="No new_line specified")

        line_idx = change.target_line - 1
        if line_idx < 0 or line_idx >= len(self.lines):
            return EditResult(success=False, error=f"Line {change.target_line} out of range")

        new_lines = self.lines.copy()
        # Preserve original line ending
        new_lines[line_idx] = change.new_line.rstrip("\n") + "\n"
        new_source = "".join(new_lines)

        return EditResult(
            success=True,
            modified_source=new_source,
            line_number=change.target_line,
        )

    def _insert_after(self, change: ChangeSpec) -> EditResult:
        """Insert content after a line."""
        if change.target_line is None:
            return EditResult(success=False, error="No target_line specified")
        if change.new_line is None:
            return EditResult(success=False, error="No new_line specified")

        line_idx = change.target_line
        if line_idx < 0 or line_idx > len(self.lines):
            return EditResult(success=False, error=f"Line {change.target_line} out of range")

        new_content = change.new_line.rstrip("\n") + "\n"
        new_lines = self.lines[:line_idx] + [new_content] + self.lines[line_idx:]
        new_source = "".join(new_lines)

        return EditResult(
            success=True,
            modified_source=new_source,
            line_number=line_idx + 1,
        )

    def _insert_before(self, change: ChangeSpec) -> EditResult:
        """Insert content before a line."""
        if change.target_line is None:
            return EditResult(success=False, error="No target_line specified")
        if change.new_line is None:
            return EditResult(success=False, error="No new_line specified")

        line_idx = change.target_line - 1
        if line_idx < 0 or line_idx > len(self.lines):
            return EditResult(success=False, error=f"Line {change.target_line} out of range")

        new_content = change.new_line.rstrip("\n") + "\n"
        new_lines = self.lines[:line_idx] + [new_content] + self.lines[line_idx:]
        new_source = "".join(new_lines)

        return EditResult(
            success=True,
            modified_source=new_source,
            line_number=line_idx + 1,
        )

    def _detect_class_style(self, class_node: ast.ClassDef) -> str:
        """Detect the style of a class (dataclass, django, pydantic, etc.)."""
        # Check decorators
        for dec in class_node.decorator_list:
            if isinstance(dec, ast.Name):
                if dec.id == "dataclass":
                    return "dataclass"
            elif isinstance(dec, ast.Call) and isinstance(dec.func, ast.Name):
                if dec.func.id == "dataclass":
                    return "dataclass"

        # Check bases
        for base in class_node.bases:
            base_name = None
            if isinstance(base, ast.Name):
                base_name = base.id
            elif isinstance(base, ast.Attribute):
                base_name = base.attr

            if base_name:
                if "Model" in base_name:
                    return "django"
                if "BaseModel" in base_name:
                    return "pydantic"

        return "plain"

    def _validate_syntax(self, source: str) -> bool:
        """Check if source is valid Python."""
        try:
            ast.parse(source)
            return True
        except SyntaxError:
            return False
