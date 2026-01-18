"""
Pre-push hook implementation.
"""

from pathlib import Path
import time
import subprocess

from ..models import HookConfig, HookRunResult, HookType, CheckResult, CheckStatus, CheckSeverity
from .base import BaseHook, CheckRunner


class PrePushHook(BaseHook):
    """Pre-push hook - runs before pushing commits."""

    hook_type = HookType.PRE_PUSH

    def run(self, files: list[Path] = None) -> HookRunResult:
        """Run pre-push checks."""
        start_time = time.time()

        result = HookRunResult(
            hook_type=self.hook_type,
        )

        all_results = []

        # Get commits being pushed
        commits = self._get_commits_to_push()
        if not commits:
            result.duration_ms = (time.time() - start_time) * 1000
            return result

        # Get all changed files in commits being pushed
        if files is None:
            files = self._get_files_in_commits(commits)

        files = self.filter_files(files)
        result.files_checked = len(files)

        runner = CheckRunner(self.repo_path)

        # Run checks
        checks_to_run = self.config.checks or ["python-syntax", "security"]

        if "python-syntax" in checks_to_run or not self.config.checks:
            all_results.extend(runner.run_python_check(files))

        if "security" in checks_to_run or not self.config.checks:
            all_results.extend(runner.run_security_check(files))

        if "audit" in checks_to_run:
            all_results.extend(runner.run_audit_check(files, []))

        # Run tests if configured
        if "tests" in self.config.checks:
            test_result = self._run_tests()
            if test_result:
                all_results.append(test_result)

        result.results = all_results
        result.duration_ms = (time.time() - start_time) * 1000

        return result

    def _get_commits_to_push(self) -> list[str]:
        """Get list of commits that will be pushed."""
        try:
            result = subprocess.run(
                ["git", "rev-list", "@{push}..HEAD"],
                capture_output=True,
                text=True,
                cwd=self.repo_path,
                timeout=30,
            )
            if result.returncode == 0:
                return [c.strip() for c in result.stdout.strip().split("\n") if c.strip()]
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        return []

    def _get_files_in_commits(self, commits: list[str]) -> list[Path]:
        """Get all files changed in the specified commits."""
        files = set()
        for commit in commits:
            try:
                result = subprocess.run(
                    ["git", "diff-tree", "--no-commit-id", "--name-only", "-r", commit],
                    capture_output=True,
                    text=True,
                    cwd=self.repo_path,
                    timeout=30,
                )
                if result.returncode == 0:
                    for f in result.stdout.strip().split("\n"):
                        if f.strip():
                            files.add(self.repo_path / f.strip())
            except (subprocess.TimeoutExpired, FileNotFoundError):
                pass
        return [f for f in files if f.exists()]

    def _run_tests(self) -> CheckResult:
        """Run pytest if available."""
        try:
            result = subprocess.run(
                ["pytest", "--tb=no", "-q"],
                capture_output=True,
                text=True,
                cwd=self.repo_path,
                timeout=300,
            )

            if result.returncode == 0:
                return CheckResult(
                    name="pytest",
                    status=CheckStatus.PASSED,
                    message="All tests passed",
                )
            else:
                return CheckResult(
                    name="pytest",
                    status=CheckStatus.FAILED,
                    severity=CheckSeverity.ERROR,
                    message="Tests failed",
                    details=result.stdout.split("\n")[-10:] if result.stdout else [],
                )
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return CheckResult(
                name="pytest",
                status=CheckStatus.SKIPPED,
                message="pytest not available or timed out",
            )
