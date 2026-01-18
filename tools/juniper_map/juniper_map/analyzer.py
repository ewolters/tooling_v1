"""
Code analyzer for building dependency graphs.
"""

import ast
from pathlib import Path
from typing import Optional

from .models import (
    DependencyGraph,
    Node,
    Edge,
    NodeType,
    EdgeType,
    ModuleInfo,
    ImportInfo,
)


class PythonAnalyzer:
    """Analyzes Python code to extract dependencies."""

    def __init__(self, root_path: Path):
        self.root_path = root_path.resolve()

    def analyze(self, include_external: bool = False) -> DependencyGraph:
        """Analyze the codebase and build a dependency graph."""
        graph = DependencyGraph(root_path=self.root_path)

        # Find all Python files
        python_files = list(self.root_path.rglob("*.py"))

        # Skip common non-source directories
        skip_dirs = {"__pycache__", ".venv", "venv", "node_modules", ".git", ".tox", "build", "dist"}
        python_files = [
            f for f in python_files
            if not any(skip in f.parts for skip in skip_dirs)
        ]

        # Analyze each file
        modules = {}
        for file_path in python_files:
            module_info = self._analyze_file(file_path)
            if module_info:
                modules[module_info.name] = module_info

                # Add node for module
                node = Node(
                    id=module_info.name,
                    name=module_info.name.split(".")[-1],
                    node_type=NodeType.PACKAGE if module_info.is_package else NodeType.MODULE,
                    path=module_info.path,
                    metadata={
                        "classes": module_info.classes,
                        "functions": module_info.functions,
                    },
                )
                graph.add_node(node)

        # Build edges from imports
        internal_modules = set(modules.keys())

        for module_name, module_info in modules.items():
            for imp in module_info.imports:
                target = self._resolve_import(imp, internal_modules)

                if target:
                    if target in internal_modules:
                        graph.add_edge(Edge(
                            source=module_name,
                            target=target,
                            edge_type=EdgeType.IMPORTS,
                        ))
                    elif include_external:
                        # Add external dependency
                        if target not in graph.nodes:
                            graph.add_node(Node(
                                id=target,
                                name=target.split(".")[0],
                                node_type=NodeType.EXTERNAL,
                            ))
                        graph.add_edge(Edge(
                            source=module_name,
                            target=target,
                            edge_type=EdgeType.IMPORTS,
                        ))

        return graph

    def _analyze_file(self, file_path: Path) -> Optional[ModuleInfo]:
        """Analyze a single Python file."""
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
                is_package = True
            else:
                parts = list(relative.with_suffix("").parts)
                is_package = False

            module_name = ".".join(parts) if parts else self.root_path.name
        except ValueError:
            module_name = file_path.stem
            is_package = False

        # Skip if module name is empty
        if not module_name:
            return None

        # Extract imports
        imports = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(ImportInfo(
                        module=alias.name,
                        alias=alias.asname,
                        line=node.lineno,
                    ))
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    for alias in node.names:
                        imports.append(ImportInfo(
                            module=node.module,
                            name=alias.name,
                            alias=alias.asname,
                            is_from_import=True,
                            line=node.lineno,
                        ))

        # Extract classes
        classes = [
            node.name for node in ast.walk(tree)
            if isinstance(node, ast.ClassDef)
        ]

        # Extract functions
        functions = [
            node.name for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) or isinstance(node, ast.AsyncFunctionDef)
        ]

        return ModuleInfo(
            name=module_name,
            path=file_path,
            imports=imports,
            classes=classes,
            functions=functions,
            is_package=is_package,
        )

    def _resolve_import(self, imp: ImportInfo, internal_modules: set[str]) -> Optional[str]:
        """Resolve an import to a module name."""
        # Try exact match
        if imp.module in internal_modules:
            return imp.module

        # Try with imported name
        if imp.name:
            full_name = f"{imp.module}.{imp.name}"
            if full_name in internal_modules:
                return full_name

        # Try parent packages
        parts = imp.module.split(".")
        for i in range(len(parts), 0, -1):
            candidate = ".".join(parts[:i])
            if candidate in internal_modules:
                return candidate

        # Return top-level for external imports
        return parts[0] if parts else None


class ClassAnalyzer:
    """Analyzes class relationships (inheritance, composition)."""

    def __init__(self, root_path: Path):
        self.root_path = root_path.resolve()

    def analyze(self) -> DependencyGraph:
        """Analyze class relationships."""
        graph = DependencyGraph(root_path=self.root_path)

        # Find all Python files
        python_files = list(self.root_path.rglob("*.py"))
        skip_dirs = {"__pycache__", ".venv", "venv", "node_modules", ".git"}
        python_files = [
            f for f in python_files
            if not any(skip in f.parts for skip in skip_dirs)
        ]

        # First pass: collect all classes
        all_classes = {}  # class_name -> (module, path)

        for file_path in python_files:
            try:
                content = file_path.read_text(encoding="utf-8")
                tree = ast.parse(content)
            except (SyntaxError, UnicodeDecodeError):
                continue

            try:
                relative = file_path.relative_to(self.root_path)
                module = ".".join(relative.with_suffix("").parts)
            except ValueError:
                module = file_path.stem

            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    class_id = f"{module}.{node.name}"
                    all_classes[node.name] = (module, file_path, node)

                    graph.add_node(Node(
                        id=class_id,
                        name=node.name,
                        node_type=NodeType.CLASS,
                        path=file_path,
                        metadata={
                            "module": module,
                            "methods": [
                                n.name for n in node.body
                                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                            ],
                        },
                    ))

        # Second pass: extract inheritance
        for class_name, (module, file_path, class_node) in all_classes.items():
            class_id = f"{module}.{class_name}"

            for base in class_node.bases:
                base_name = self._get_base_name(base)
                if base_name:
                    # Try to find the base class
                    if base_name in all_classes:
                        base_module = all_classes[base_name][0]
                        base_id = f"{base_module}.{base_name}"
                        graph.add_edge(Edge(
                            source=class_id,
                            target=base_id,
                            edge_type=EdgeType.INHERITS,
                        ))

        return graph

    def _get_base_name(self, node) -> Optional[str]:
        """Extract base class name from AST node."""
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Attribute):
            return node.attr
        return None
