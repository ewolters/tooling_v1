"""Base scanner interface."""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from ..models import ScanResult


class BaseScanner(ABC):
    """Abstract base class for all scanners.

    Scanners are responsible for extracting specific types of information
    from a codebase. They are composable - multiple scanners can be run
    on the same codebase to build a complete picture.
    """

    def __init__(
        self,
        exclude_patterns: list[str] | None = None,
        include_patterns: list[str] | None = None,
    ):
        """Initialize the scanner.

        Args:
            exclude_patterns: Glob patterns to exclude (e.g., ["*.pyc", "__pycache__"])
            include_patterns: Glob patterns to include (e.g., ["*.py"]). If set,
                             only matching files are scanned.
        """
        self.exclude_patterns = exclude_patterns or self.default_excludes()
        self.include_patterns = include_patterns

    @staticmethod
    def default_excludes() -> list[str]:
        """Default patterns to exclude from scanning."""
        return [
            "__pycache__",
            "*.pyc",
            ".git",
            ".venv",
            "venv",
            "node_modules",
            ".tox",
            ".pytest_cache",
            ".mypy_cache",
            "*.egg-info",
            "dist",
            "build",
            ".eggs",
        ]

    def should_exclude(self, path: Path) -> bool:
        """Check if a path should be excluded from scanning."""
        path_str = str(path)
        for pattern in self.exclude_patterns:
            # Check if any part of the path matches
            if pattern in path_str:
                return True
            # Check glob pattern
            if path.match(pattern):
                return True
        return False

    def should_include(self, path: Path) -> bool:
        """Check if a path should be included in scanning."""
        if not self.include_patterns:
            return True
        return any(path.match(pattern) for pattern in self.include_patterns)

    def discover_files(self, root: Path) -> list[Path]:
        """Discover all files to scan under the root path.

        Args:
            root: Root directory to scan

        Returns:
            List of file paths to scan
        """
        files = []
        for path in root.rglob("*"):
            if path.is_file() and not self.should_exclude(path) and self.should_include(path):
                files.append(path)
        return sorted(files)

    @abstractmethod
    def scan(self, root: Path) -> ScanResult:
        """Scan the codebase and return results.

        Args:
            root: Root directory to scan

        Returns:
            ScanResult containing all discovered information
        """
        pass

    def merge_results(self, results: list[ScanResult]) -> ScanResult:
        """Merge multiple scan results into one.

        Useful when running multiple scanners on the same codebase.
        """
        if not results:
            raise ValueError("No results to merge")

        merged = ScanResult(root_path=results[0].root_path)

        for result in results:
            merged.files.extend(result.files)
            merged.models.extend(result.models)
            merged.functions.extend(result.functions)
            merged.imports.extend(result.imports)
            merged.findings.extend(result.findings)
            merged.pattern_matches.extend(result.pattern_matches)
            merged.errors.extend(result.errors)

        # Deduplicate files by path
        seen_paths: set[str] = set()
        unique_files = []
        for f in merged.files:
            path_str = str(f.path)
            if path_str not in seen_paths:
                seen_paths.add(path_str)
                unique_files.append(f)
        merged.files = unique_files

        return merged
