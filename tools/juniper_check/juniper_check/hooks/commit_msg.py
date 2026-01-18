"""
Commit message hook implementation.
"""

from pathlib import Path
import time
import re

from ..models import HookConfig, HookRunResult, HookType, CheckResult, CheckStatus, CheckSeverity
from .base import BaseHook


class CommitMsgHook(BaseHook):
    """Commit message hook - validates commit messages."""

    hook_type = HookType.COMMIT_MSG

    # Common commit message patterns
    CONVENTIONAL_PATTERN = re.compile(
        r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)(\(.+\))?: .+"
    )

    def run(self, files: list[Path] = None, message: str = None) -> HookRunResult:
        """Validate commit message."""
        start_time = time.time()

        result = HookRunResult(
            hook_type=self.hook_type,
            files_checked=0,
        )

        if message is None:
            # Try to read from COMMIT_EDITMSG
            msg_file = self.repo_path / ".git" / "COMMIT_EDITMSG"
            if msg_file.exists():
                message = msg_file.read_text(encoding="utf-8")

        if not message:
            result.duration_ms = (time.time() - start_time) * 1000
            return result

        all_results = []

        # Get checks to run
        checks_to_run = self.config.checks or ["length", "subject-line"]

        if "length" in checks_to_run or not self.config.checks:
            all_results.extend(self._check_length(message))

        if "subject-line" in checks_to_run or not self.config.checks:
            all_results.extend(self._check_subject_line(message))

        if "conventional" in checks_to_run:
            all_results.extend(self._check_conventional(message))

        if "no-wip" in checks_to_run:
            all_results.extend(self._check_no_wip(message))

        result.results = all_results
        result.duration_ms = (time.time() - start_time) * 1000

        return result

    def _check_length(self, message: str) -> list[CheckResult]:
        """Check commit message length constraints."""
        results = []
        lines = message.strip().split("\n")

        if not lines:
            return [CheckResult(
                name="message-empty",
                status=CheckStatus.FAILED,
                severity=CheckSeverity.ERROR,
                message="Commit message is empty",
            )]

        subject = lines[0]

        # Subject line length
        max_subject = self.config.extra.get("max_subject_length", 72)
        if len(subject) > max_subject:
            results.append(CheckResult(
                name="subject-length",
                status=CheckStatus.FAILED,
                severity=CheckSeverity.WARNING,
                message=f"Subject line too long ({len(subject)} > {max_subject} chars)",
            ))
        else:
            results.append(CheckResult(
                name="subject-length",
                status=CheckStatus.PASSED,
            ))

        # Body line length
        max_body = self.config.extra.get("max_body_line_length", 100)
        long_lines = []
        for i, line in enumerate(lines[2:], 3):  # Skip subject and blank line
            if len(line) > max_body:
                long_lines.append(i)

        if long_lines:
            results.append(CheckResult(
                name="body-line-length",
                status=CheckStatus.FAILED,
                severity=CheckSeverity.WARNING,
                message=f"Body has {len(long_lines)} lines over {max_body} chars",
                details=[f"Line {ln}" for ln in long_lines[:5]],
            ))

        return results

    def _check_subject_line(self, message: str) -> list[CheckResult]:
        """Check subject line formatting."""
        results = []
        lines = message.strip().split("\n")

        if not lines:
            return results

        subject = lines[0]

        # Check for period at end
        if subject.endswith("."):
            results.append(CheckResult(
                name="subject-period",
                status=CheckStatus.FAILED,
                severity=CheckSeverity.WARNING,
                message="Subject line should not end with a period",
            ))

        # Check capitalization
        if subject and subject[0].islower():
            results.append(CheckResult(
                name="subject-capitalize",
                status=CheckStatus.FAILED,
                severity=CheckSeverity.INFO,
                message="Subject line should start with capital letter",
            ))

        # Check for blank line after subject
        if len(lines) > 1 and lines[1].strip():
            results.append(CheckResult(
                name="blank-line",
                status=CheckStatus.FAILED,
                severity=CheckSeverity.WARNING,
                message="Add blank line between subject and body",
            ))

        return results

    def _check_conventional(self, message: str) -> list[CheckResult]:
        """Check for conventional commit format."""
        lines = message.strip().split("\n")

        if not lines:
            return []

        subject = lines[0]

        if self.CONVENTIONAL_PATTERN.match(subject):
            return [CheckResult(
                name="conventional-commit",
                status=CheckStatus.PASSED,
                message="Follows conventional commit format",
            )]
        else:
            return [CheckResult(
                name="conventional-commit",
                status=CheckStatus.FAILED,
                severity=CheckSeverity.WARNING,
                message="Does not follow conventional commit format",
                details=[
                    "Expected: type(scope)?: description",
                    "Types: feat, fix, docs, style, refactor, perf, test, build, ci, chore, revert",
                ],
            )]

    def _check_no_wip(self, message: str) -> list[CheckResult]:
        """Check that message doesn't contain WIP."""
        subject = message.strip().split("\n")[0] if message else ""

        if re.search(r"\bwip\b", subject, re.IGNORECASE):
            return [CheckResult(
                name="no-wip",
                status=CheckStatus.FAILED,
                severity=CheckSeverity.ERROR,
                message="WIP commits should not be pushed",
            )]

        return [CheckResult(
            name="no-wip",
            status=CheckStatus.PASSED,
        )]
