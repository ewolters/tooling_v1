"""
Pre-commit hook implementation.
"""

from pathlib import Path
import time

from ..models import HookConfig, HookRunResult, HookType, CheckStatus
from .base import BaseHook, CheckRunner


class PreCommitHook(BaseHook):
    """Pre-commit hook - runs before each commit."""

    hook_type = HookType.PRE_COMMIT

    def run(self, files: list[Path] = None) -> HookRunResult:
        """Run pre-commit checks on staged files."""
        start_time = time.time()

        # Get staged files if not provided
        if files is None:
            files = self.get_staged_files()

        # Filter files
        files = self.filter_files(files)

        result = HookRunResult(
            hook_type=self.hook_type,
            files_checked=len(files),
        )

        if not files:
            return result

        runner = CheckRunner(self.repo_path)
        all_results = []

        # Run enabled checks
        checks_to_run = self.config.checks or ["python-syntax", "format", "security"]

        if "python-syntax" in checks_to_run or not self.config.checks:
            all_results.extend(runner.run_python_check(files))

        if "format" in checks_to_run or not self.config.checks:
            all_results.extend(runner.run_format_check(files))

        if "security" in checks_to_run or not self.config.checks:
            all_results.extend(runner.run_security_check(files))

        if "audit" in checks_to_run:
            all_results.extend(runner.run_audit_check(files, []))

        # Filter by severity threshold
        severity_order = ["info", "warning", "error"]
        threshold_idx = severity_order.index(self.config.severity_threshold.value)

        filtered_results = []
        for r in all_results:
            if r.status == CheckStatus.FAILED:
                result_idx = severity_order.index(r.severity.value)
                if result_idx >= threshold_idx:
                    filtered_results.append(r)
            else:
                filtered_results.append(r)

        result.results = filtered_results
        result.duration_ms = (time.time() - start_time) * 1000

        return result
