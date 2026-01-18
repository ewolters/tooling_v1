"""Rule checker - applies rules to files and collects findings."""

from pathlib import Path

from ..models import Finding, ScanResult
from .base import Rule, RuleSet


class RuleChecker:
    """Applies rules to files and collects findings.

    The checker is the engine that runs rules against content.
    It handles file discovery, content reading, and aggregating results.
    """

    def __init__(
        self,
        rules: list[Rule] | None = None,
        rulesets: list[RuleSet] | None = None,
        exclude_patterns: list[str] | None = None,
    ):
        """Initialize the checker.

        Args:
            rules: Individual rules to apply
            rulesets: RuleSets to apply (all enabled rules from each)
            exclude_patterns: Path patterns to exclude from checking
        """
        self.rules: list[Rule] = rules or []

        # Add rules from rulesets
        if rulesets:
            for ruleset in rulesets:
                self.rules.extend(ruleset.get_enabled_rules())

        self.exclude_patterns = exclude_patterns or [
            "__pycache__",
            ".venv",
            "venv",
            ".git",
            "node_modules",
            ".tox",
            ".pytest_cache",
            ".mypy_cache",
        ]

    def should_check(self, path: Path) -> bool:
        """Check if a file should be scanned."""
        path_str = str(path)
        for pattern in self.exclude_patterns:
            if pattern in path_str:
                return False
        return True

    def check_content(self, content: str, path: Path) -> list[Finding]:
        """Check content against all rules.

        Args:
            content: File content to check
            path: Path to the file (for context and location)

        Returns:
            List of findings from all rules
        """
        findings = []
        for rule in self.rules:
            findings.extend(rule.check_content(content, path))
        return findings

    def check_file(self, path: Path) -> list[Finding]:
        """Check a single file against all rules.

        Args:
            path: Path to the file to check

        Returns:
            List of findings
        """
        if not self.should_check(path):
            return []

        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
            return self.check_content(content, path)
        except Exception:
            return []

    def check_path(self, root: Path) -> ScanResult:
        """Check a file or directory against all rules.

        Args:
            root: Path to file or directory to check

        Returns:
            ScanResult with all findings
        """
        result = ScanResult(root_path=root)

        if root.is_file():
            if self.should_check(root):
                result.findings.extend(self.check_file(root))
        elif root.is_dir():
            # Get all file patterns from rules
            file_patterns = set()
            for rule in self.rules:
                file_patterns.update(rule.file_patterns)

            # If no patterns specified, check all Python files
            if not file_patterns:
                file_patterns = {"*.py"}

            # Scan files matching any rule's patterns
            checked_files: set[Path] = set()
            for pattern in file_patterns:
                for path in root.rglob(pattern):
                    if path.is_file() and path not in checked_files and self.should_check(path):
                        checked_files.add(path)
                        try:
                            result.findings.extend(self.check_file(path))
                        except Exception as e:
                            result.errors.append(f"Error checking {path}: {e}")
        else:
            result.errors.append(f"Path does not exist: {root}")

        return result

    def get_rules_for_file(self, path: Path) -> list[Rule]:
        """Get all rules that apply to a specific file."""
        return [r for r in self.rules if r.matches_file(path)]
