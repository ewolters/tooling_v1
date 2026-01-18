"""Python-specific scanner using AST analysis."""

import ast
from pathlib import Path

from ..models import (
    FunctionInfo,
    ImportInfo,
    Location,
    ModelInfo,
    ScanResult,
)


class PythonScanner:
    """Scans Python files using AST to extract structural information.

    Extracts:
    - Class definitions (models)
    - Function definitions
    - Import statements
    """

    def __init__(
        self,
        exclude_patterns: list[str] | None = None,
    ):
        self.exclude_patterns = exclude_patterns or [
            "__pycache__",
            ".venv",
            "venv",
            ".tox",
            ".pytest_cache",
            ".mypy_cache",
            "*.egg-info",
        ]

    def should_exclude(self, path: Path) -> bool:
        """Check if a path should be excluded."""
        path_str = str(path)
        for pattern in self.exclude_patterns:
            if pattern in path_str:
                return True
        return False

    def scan(self, root: Path) -> ScanResult:
        """Scan Python files in the directory.

        Args:
            root: Root directory or single file to scan

        Returns:
            ScanResult with Python structural information
        """
        result = ScanResult(root_path=root)

        if root.is_file():
            files = [root] if root.suffix == ".py" else []
        else:
            files = [
                p
                for p in root.rglob("*.py")
                if not self.should_exclude(p)
            ]

        for path in sorted(files):
            self._scan_file(path, root, result)

        return result

    def _scan_file(self, path: Path, root: Path, result: ScanResult) -> None:
        """Scan a single Python file."""
        try:
            with open(path, "r", encoding="utf-8") as f:
                source = f.read()

            tree = ast.parse(source, filename=str(path))
            relative_path = path.relative_to(root) if path != root else path

            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    self._extract_class(node, relative_path, result)
                elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                    # Only top-level functions (not methods)
                    if self._is_top_level(node, tree):
                        self._extract_function(node, relative_path, result)
                elif isinstance(node, ast.Import):
                    self._extract_import(node, relative_path, result)
                elif isinstance(node, ast.ImportFrom):
                    self._extract_import_from(node, relative_path, result)

        except SyntaxError as e:
            result.errors.append(f"Syntax error in {path}: {e}")
        except Exception as e:
            result.errors.append(f"Error scanning {path}: {e}")

    def _is_top_level(self, node: ast.AST, tree: ast.Module) -> bool:
        """Check if a node is at the top level of the module."""
        return node in tree.body

    def _extract_class(self, node: ast.ClassDef, path: Path, result: ScanResult) -> None:
        """Extract class/model information."""
        # Get base classes
        bases = []
        for base in node.bases:
            if isinstance(base, ast.Name):
                bases.append(base.id)
            elif isinstance(base, ast.Attribute):
                bases.append(f"{self._get_attribute_name(base)}")

        # Get decorators
        decorators = []
        for decorator in node.decorator_list:
            if isinstance(decorator, ast.Name):
                decorators.append(decorator.id)
            elif isinstance(decorator, ast.Attribute):
                decorators.append(self._get_attribute_name(decorator))
            elif isinstance(decorator, ast.Call):
                if isinstance(decorator.func, ast.Name):
                    decorators.append(f"{decorator.func.id}(...)")
                elif isinstance(decorator.func, ast.Attribute):
                    decorators.append(f"{self._get_attribute_name(decorator.func)}(...)")

        # Get class-level attributes (fields)
        fields = []
        methods = []
        for item in node.body:
            if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                fields.append(item.target.id)
            elif isinstance(item, ast.Assign):
                for target in item.targets:
                    if isinstance(target, ast.Name):
                        fields.append(target.id)
            elif isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef):
                methods.append(item.name)

        # Get docstring
        docstring = ast.get_docstring(node)

        model_info = ModelInfo(
            name=node.name,
            location=Location(path=path, line=node.lineno, column=node.col_offset),
            base_classes=bases,
            fields=fields,
            methods=methods,
            decorators=decorators,
            docstring=docstring,
        )
        result.models.append(model_info)

    def _extract_function(
        self, node: ast.FunctionDef | ast.AsyncFunctionDef, path: Path, result: ScanResult
    ) -> None:
        """Extract function information."""
        # Get parameters
        params = []
        for arg in node.args.args:
            params.append(arg.arg)
        for arg in node.args.kwonlyargs:
            params.append(arg.arg)
        if node.args.vararg:
            params.append(f"*{node.args.vararg.arg}")
        if node.args.kwarg:
            params.append(f"**{node.args.kwarg.arg}")

        # Get decorators
        decorators = []
        for decorator in node.decorator_list:
            if isinstance(decorator, ast.Name):
                decorators.append(decorator.id)
            elif isinstance(decorator, ast.Attribute):
                decorators.append(self._get_attribute_name(decorator))
            elif isinstance(decorator, ast.Call):
                if isinstance(decorator.func, ast.Name):
                    decorators.append(f"{decorator.func.id}(...)")

        func_info = FunctionInfo(
            name=node.name,
            location=Location(path=path, line=node.lineno, column=node.col_offset),
            parameters=params,
            decorators=decorators,
            is_async=isinstance(node, ast.AsyncFunctionDef),
            docstring=ast.get_docstring(node),
        )
        result.functions.append(func_info)

    def _extract_import(self, node: ast.Import, path: Path, result: ScanResult) -> None:
        """Extract import statement."""
        for alias in node.names:
            import_info = ImportInfo(
                module=alias.name,
                names=[],
                location=Location(path=path, line=node.lineno),
                is_relative=False,
                alias=alias.asname,
            )
            result.imports.append(import_info)

    def _extract_import_from(self, node: ast.ImportFrom, path: Path, result: ScanResult) -> None:
        """Extract from...import statement."""
        module = node.module or ""
        names = [alias.name for alias in node.names]

        import_info = ImportInfo(
            module=module,
            names=names,
            location=Location(path=path, line=node.lineno),
            is_relative=node.level > 0,
            alias=None,
        )
        result.imports.append(import_info)

    def _get_attribute_name(self, node: ast.Attribute) -> str:
        """Get the full dotted name from an Attribute node."""
        parts = []
        current = node
        while isinstance(current, ast.Attribute):
            parts.append(current.attr)
            current = current.value
        if isinstance(current, ast.Name):
            parts.append(current.id)
        return ".".join(reversed(parts))
