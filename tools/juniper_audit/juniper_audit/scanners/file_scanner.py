"""Basic file scanner - discovers files and collects metadata."""

from datetime import datetime, timezone
from pathlib import Path

from ..models import FileInfo, ScanResult


# Language detection by extension
LANGUAGE_MAP = {
    ".py": "python",
    ".js": "javascript",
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
    ".sql": "sql",
    ".html": "html",
    ".css": "css",
    ".scss": "scss",
    ".sass": "sass",
    ".less": "less",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".toml": "toml",
    ".xml": "xml",
    ".md": "markdown",
    ".rst": "rst",
    ".sh": "shell",
    ".bash": "shell",
    ".zsh": "shell",
    ".ps1": "powershell",
    ".bat": "batch",
    ".dockerfile": "dockerfile",
    ".tf": "terraform",
    ".vue": "vue",
    ".svelte": "svelte",
}


class FileScanner:
    """Scans a directory for files and collects basic metadata.

    This is the foundation scanner that discovers what files exist.
    Language-specific scanners can then process the relevant files.
    """

    def __init__(
        self,
        exclude_patterns: list[str] | None = None,
        include_patterns: list[str] | None = None,
    ):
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
            ".idea",
            ".vscode",
        ]

    def should_exclude(self, path: Path) -> bool:
        """Check if a path should be excluded from scanning."""
        path_str = str(path)
        for pattern in self.exclude_patterns:
            if pattern in path_str:
                return True
            if path.match(pattern):
                return True
        return False

    def should_include(self, path: Path) -> bool:
        """Check if a path should be included in scanning."""
        if not self.include_patterns:
            return True
        return any(path.match(pattern) for pattern in self.include_patterns)

    def detect_language(self, path: Path) -> str | None:
        """Detect the programming language of a file."""
        suffix = path.suffix.lower()
        if suffix in LANGUAGE_MAP:
            return LANGUAGE_MAP[suffix]

        # Check for special filenames
        name = path.name.lower()
        if name == "dockerfile":
            return "dockerfile"
        if name == "makefile":
            return "makefile"
        if name == "jenkinsfile":
            return "groovy"

        return None

    def count_lines(self, path: Path) -> int:
        """Count the number of lines in a file."""
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                return sum(1 for _ in f)
        except Exception:
            return 0

    def scan(self, root: Path) -> ScanResult:
        """Scan the directory and collect file information.

        Args:
            root: Root directory to scan

        Returns:
            ScanResult with file census
        """
        result = ScanResult(root_path=root)

        if not root.exists():
            result.errors.append(f"Path does not exist: {root}")
            return result

        if root.is_file():
            # Single file mode
            files = [root]
        else:
            # Directory mode
            files = []
            for path in root.rglob("*"):
                if path.is_file() and not self.should_exclude(path) and self.should_include(path):
                    files.append(path)

        for path in sorted(files):
            try:
                stat = path.stat()
                file_info = FileInfo(
                    path=path.relative_to(root) if root.is_dir() else path,
                    size_bytes=stat.st_size,
                    lines=self.count_lines(path),
                    language=self.detect_language(path),
                    last_modified=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
                )
                result.files.append(file_info)
            except Exception as e:
                result.errors.append(f"Error scanning {path}: {e}")

        return result
