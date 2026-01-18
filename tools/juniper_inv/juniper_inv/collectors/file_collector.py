"""
File collector - discovers files and collects basic metadata.
"""

from pathlib import Path
from typing import Optional
import ast

from ..models import FileInfo, ImportInfo, Location
from .base import BaseCollector


# Language detection by extension
LANGUAGE_MAP = {
    ".py": "python",
    ".pyi": "python",
    ".js": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".jsx": "javascript",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".kt": "kotlin",
    ".rb": "ruby",
    ".php": "php",
    ".cs": "csharp",
    ".cpp": "cpp",
    ".c": "c",
    ".h": "c",
    ".hpp": "cpp",
    ".swift": "swift",
    ".scala": "scala",
    ".r": "r",
    ".R": "r",
    ".sql": "sql",
    ".sh": "shell",
    ".bash": "shell",
    ".zsh": "shell",
    ".ps1": "powershell",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".json": "json",
    ".toml": "toml",
    ".ini": "ini",
    ".xml": "xml",
    ".html": "html",
    ".htm": "html",
    ".css": "css",
    ".scss": "scss",
    ".sass": "sass",
    ".less": "less",
    ".md": "markdown",
    ".rst": "restructuredtext",
    ".txt": "text",
}


class FileCollector(BaseCollector):
    """Collects file information from a codebase."""

    def __init__(
        self,
        root: Path,
        exclude_patterns: Optional[list[str]] = None,
        include_patterns: Optional[list[str]] = None,
        languages: Optional[list[str]] = None,
    ):
        """
        Initialize the file collector.

        Args:
            root: Root directory
            exclude_patterns: Patterns to exclude
            include_patterns: Patterns to include
            languages: Only collect files for these languages
        """
        super().__init__(root, exclude_patterns, include_patterns)
        self.languages = languages

    def collect(self) -> list[FileInfo]:
        """Collect information about all files."""
        files = []
        for path in self.iter_files():
            info = self._collect_file(path)
            if info:
                if self.languages and info.language not in self.languages:
                    continue
                files.append(info)
        return files

    def _collect_file(self, path: Path) -> Optional[FileInfo]:
        """Collect information about a single file."""
        try:
            stat = path.stat()
            language = LANGUAGE_MAP.get(path.suffix, "unknown")

            # Count lines
            try:
                content = path.read_text(encoding="utf-8", errors="ignore")
                lines = len(content.splitlines())
            except Exception:
                lines = 0
                content = ""

            info = FileInfo(
                path=self.relative_path(path),
                language=language,
                lines=lines,
                size_bytes=stat.st_size,
            )

            # Extract Python-specific info
            if language == "python" and content:
                self._extract_python_info(content, info)

            return info
        except Exception:
            return None

    def _extract_python_info(self, content: str, info: FileInfo) -> None:
        """Extract Python-specific information from a file."""
        try:
            tree = ast.parse(content)
        except SyntaxError:
            return

        # Check for module docstring
        if (
            tree.body
            and isinstance(tree.body[0], ast.Expr)
            and isinstance(tree.body[0].value, ast.Constant)
            and isinstance(tree.body[0].value.value, str)
        ):
            info.has_docstring = True

        # Extract imports and other info
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    info.imports.append(
                        ImportInfo(
                            module=alias.name,
                            alias=alias.asname,
                            is_from_import=False,
                            location=Location(info.path, node.lineno),
                        )
                    )
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    info.imports.append(
                        ImportInfo(
                            module=node.module,
                            names=[a.name for a in node.names],
                            is_from_import=True,
                            location=Location(info.path, node.lineno),
                        )
                    )
            elif isinstance(node, ast.ClassDef):
                info.models.append(node.name)
            elif isinstance(node, ast.FunctionDef) or isinstance(node, ast.AsyncFunctionDef):
                # Only top-level functions
                if any(
                    isinstance(parent, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                    for parent in ast.walk(tree)
                    if hasattr(parent, "body") and node in getattr(parent, "body", [])
                ):
                    continue
                # Check if it's actually top-level
                for item in tree.body:
                    if item is node:
                        info.functions.append(node.name)
                        break

        # Check if file contains tests
        info.has_tests = (
            "test_" in info.path
            or "_test.py" in info.path
            or "/tests/" in info.path
            or "\\tests\\" in info.path
            or any("pytest" in imp.module or "unittest" in imp.module for imp in info.imports)
        )
