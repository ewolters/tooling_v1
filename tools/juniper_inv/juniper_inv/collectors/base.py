"""
Base collector interface.
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Optional
import fnmatch


class BaseCollector(ABC):
    """Abstract base class for all collectors."""

    # Default patterns to exclude
    DEFAULT_EXCLUDE = [
        "__pycache__",
        "*.pyc",
        ".git",
        ".svn",
        ".hg",
        "node_modules",
        ".venv",
        "venv",
        "env",
        ".env",
        "*.egg-info",
        "dist",
        "build",
        ".tox",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        "*.so",
        "*.dll",
        "*.dylib",
    ]

    def __init__(
        self,
        root: Path,
        exclude_patterns: Optional[list[str]] = None,
        include_patterns: Optional[list[str]] = None,
    ):
        """
        Initialize collector.

        Args:
            root: Root directory to collect from
            exclude_patterns: Additional patterns to exclude
            include_patterns: If set, only include files matching these patterns
        """
        self.root = Path(root).resolve()
        self.exclude_patterns = self.DEFAULT_EXCLUDE + (exclude_patterns or [])
        self.include_patterns = include_patterns

    def should_include(self, path: Path) -> bool:
        """Check if a path should be included based on patterns."""
        rel_path = str(path.relative_to(self.root)) if path.is_absolute() else str(path)

        # Check excludes
        for pattern in self.exclude_patterns:
            if fnmatch.fnmatch(rel_path, pattern) or fnmatch.fnmatch(path.name, pattern):
                return False
            # Check if any parent matches
            for part in path.parts:
                if fnmatch.fnmatch(part, pattern):
                    return False

        # Check includes if specified
        if self.include_patterns:
            for pattern in self.include_patterns:
                if fnmatch.fnmatch(rel_path, pattern) or fnmatch.fnmatch(path.name, pattern):
                    return True
            return False

        return True

    def iter_files(self, extensions: Optional[list[str]] = None) -> list[Path]:
        """
        Iterate over files in the root directory.

        Args:
            extensions: Optional list of extensions to filter by (e.g., [".py"])

        Returns:
            List of matching file paths
        """
        files = []
        for path in self.root.rglob("*"):
            if not path.is_file():
                continue
            if not self.should_include(path):
                continue
            if extensions and path.suffix not in extensions:
                continue
            files.append(path)
        return sorted(files)

    @abstractmethod
    def collect(self) -> Any:
        """
        Perform the collection.

        Returns:
            Collected data (type depends on collector)
        """
        pass

    def relative_path(self, path: Path) -> str:
        """Get path relative to root."""
        try:
            return str(path.relative_to(self.root))
        except ValueError:
            return str(path)
