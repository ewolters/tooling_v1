"""
Base hook class.
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional
import fnmatch
import subprocess
import time

from ..models import HookConfig, CheckResult, CheckStatus, CheckSeverity, HookRunResult, HookType


class BaseHook(ABC):
    """Base class for git hooks."""

    hook_type: HookType

    def __init__(self, config: HookConfig, repo_path: Path):
        self.config = config
        self.repo_path = repo_path.resolve()

    @abstractmethod
    def run(self, files: list[Path]) -> HookRunResult:
        """Run the hook on the specified files."""
        pass

    def should_check_file(self, file_path: Path) -> bool:
        """Check if a file should be checked based on patterns."""
        relative = str(file_path.relative_to(self.repo_path) if file_path.is_absolute() else file_path)

        # Check excludes
        for pattern in self.config.exclude_patterns:
            if fnmatch.fnmatch(relative, pattern):
                return False

        # Check includes (if specified, must match)
        if self.config.include_patterns:
            for pattern in self.config.include_patterns:
                if fnmatch.fnmatch(relative, pattern):
                    return True
            return False

        return True

    def get_staged_files(self) -> list[Path]:
        """Get list of staged files from git."""
        try:
            result = subprocess.run(
                ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
                capture_output=True,
                text=True,
                cwd=self.repo_path,
                timeout=30,
            )
            if result.returncode == 0:
                return [
                    self.repo_path / f.strip()
                    for f in result.stdout.strip().split("\n")
                    if f.strip()
                ]
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        return []

    def get_changed_files(self, base: str = "HEAD") -> list[Path]:
        """Get list of changed files compared to base."""
        try:
            result = subprocess.run(
                ["git", "diff", "--name-only", base],
                capture_output=True,
                text=True,
                cwd=self.repo_path,
                timeout=30,
            )
            if result.returncode == 0:
                return [
                    self.repo_path / f.strip()
                    for f in result.stdout.strip().split("\n")
                    if f.strip()
                ]
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        return []

    def filter_files(self, files: list[Path]) -> list[Path]:
        """Filter files based on include/exclude patterns."""
        return [f for f in files if f.exists() and self.should_check_file(f)]


class CheckRunner:
    """Runs checks on files."""

    def __init__(self, repo_path: Path):
        self.repo_path = repo_path

    def run_python_check(self, files: list[Path]) -> list[CheckResult]:
        """Run Python-specific checks."""
        results = []
        python_files = [f for f in files if f.suffix == ".py"]

        if not python_files:
            return results

        # Syntax check
        for file in python_files:
            result = self._check_python_syntax(file)
            if result:
                results.append(result)

        return results

    def _check_python_syntax(self, file: Path) -> Optional[CheckResult]:
        """Check Python file for syntax errors."""
        try:
            compile(file.read_text(encoding="utf-8"), str(file), "exec")
            return CheckResult(
                name="python-syntax",
                status=CheckStatus.PASSED,
                file_path=file,
            )
        except SyntaxError as e:
            return CheckResult(
                name="python-syntax",
                status=CheckStatus.FAILED,
                severity=CheckSeverity.ERROR,
                message=f"Syntax error: {e.msg}",
                file_path=file,
                line=e.lineno,
            )

    def run_format_check(self, files: list[Path]) -> list[CheckResult]:
        """Check files for formatting issues."""
        results = []

        for file in files:
            # Check for trailing whitespace
            try:
                content = file.read_text(encoding="utf-8")
                lines_with_trailing = []

                for i, line in enumerate(content.split("\n"), 1):
                    if line.rstrip() != line and line.strip():  # Has trailing whitespace
                        lines_with_trailing.append(i)

                if lines_with_trailing:
                    results.append(CheckResult(
                        name="trailing-whitespace",
                        status=CheckStatus.FAILED,
                        severity=CheckSeverity.WARNING,
                        message=f"Trailing whitespace on {len(lines_with_trailing)} lines",
                        details=[f"Line {ln}" for ln in lines_with_trailing[:5]],
                        file_path=file,
                    ))

                # Check for missing newline at end
                if content and not content.endswith("\n"):
                    results.append(CheckResult(
                        name="final-newline",
                        status=CheckStatus.FAILED,
                        severity=CheckSeverity.WARNING,
                        message="Missing newline at end of file",
                        file_path=file,
                    ))

            except UnicodeDecodeError:
                pass  # Skip binary files

        return results

    def run_security_check(self, files: list[Path]) -> list[CheckResult]:
        """Check for common security issues."""
        results = []

        # Patterns that might indicate secrets
        secret_patterns = [
            ("password", r"password\s*=\s*['\"][^'\"]+['\"]"),
            ("api-key", r"api[_-]?key\s*=\s*['\"][^'\"]+['\"]"),
            ("secret", r"secret\s*=\s*['\"][^'\"]+['\"]"),
            ("token", r"token\s*=\s*['\"][^'\"]+['\"]"),
        ]

        import re

        for file in files:
            if file.suffix in [".py", ".js", ".ts", ".json", ".yaml", ".yml", ".env"]:
                try:
                    content = file.read_text(encoding="utf-8")

                    for name, pattern in secret_patterns:
                        matches = list(re.finditer(pattern, content, re.IGNORECASE))
                        if matches:
                            results.append(CheckResult(
                                name=f"potential-{name}",
                                status=CheckStatus.FAILED,
                                severity=CheckSeverity.ERROR,
                                message=f"Potential {name} found in file",
                                details=[f"Line {content[:m.start()].count(chr(10)) + 1}" for m in matches[:3]],
                                file_path=file,
                            ))

                except UnicodeDecodeError:
                    pass

        return results

    def run_audit_check(self, files: list[Path], rules: list[str]) -> list[CheckResult]:
        """Run juniper-audit checks if available."""
        results = []

        try:
            # Try to import juniper-audit
            from juniper_audit.rules import RuleChecker, get_all_rules
            from juniper_audit.models import Severity

            all_rules = get_all_rules()

            # Filter rules if specified
            if rules:
                all_rules = [r for r in all_rules if r.id in rules]

            checker = RuleChecker(rules=all_rules)

            for file in files:
                if file.suffix == ".py":
                    audit_result = checker.check_file(file)
                    for finding in audit_result.findings:
                        severity = CheckSeverity.WARNING
                        if finding.severity == Severity.CRITICAL or finding.severity == Severity.ERROR:
                            severity = CheckSeverity.ERROR

                        results.append(CheckResult(
                            name=f"audit-{finding.rule_id}",
                            status=CheckStatus.FAILED,
                            severity=severity,
                            message=finding.message,
                            file_path=file,
                            line=finding.location.line if finding.location else None,
                        ))

        except ImportError:
            # juniper-audit not installed
            pass

        return results
