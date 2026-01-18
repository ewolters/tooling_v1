"""
Outdated package checker.
"""

from typing import Optional
from packaging.version import parse, Version, InvalidVersion

from ..models import Dependency, CheckResult, CheckSeverity, CheckType
from .pypi import PyPIChecker


class OutdatedChecker:
    """Checks for outdated packages."""

    def __init__(self, pypi: Optional[PyPIChecker] = None):
        self.pypi = pypi or PyPIChecker()

    def check(self, dependency: Dependency) -> list[CheckResult]:
        """Check if a dependency is outdated."""
        results = []

        if not dependency.installed_version:
            return results

        version_info = self.pypi.get_version_info(
            dependency.name, dependency.installed_version
        )

        if not version_info or not version_info.latest:
            return results

        # Update dependency with version info
        dependency.version_info = version_info

        if not version_info.is_outdated:
            return results

        # Determine severity based on version difference
        severity = self._calculate_severity(
            dependency.installed_version, version_info.latest
        )

        results.append(
            CheckResult(
                check_type=CheckType.OUTDATED,
                severity=severity,
                package=dependency.name,
                message=f"Outdated: {dependency.installed_version} -> {version_info.latest}",
                details=f"Latest stable: {version_info.latest_stable}",
                fix_suggestion=f"pip install --upgrade {dependency.name}",
                url=f"https://pypi.org/project/{dependency.name}/",
            )
        )

        return results

    def _calculate_severity(self, current: str, latest: str) -> CheckSeverity:
        """Calculate severity based on version difference."""
        try:
            current_v = parse(current)
            latest_v = parse(latest)

            if not isinstance(current_v, Version) or not isinstance(latest_v, Version):
                return CheckSeverity.LOW

            # Major version difference
            if latest_v.major > current_v.major:
                return CheckSeverity.HIGH

            # Minor version difference
            if latest_v.minor > current_v.minor:
                return CheckSeverity.MEDIUM

            # Patch difference
            return CheckSeverity.LOW

        except (InvalidVersion, AttributeError):
            return CheckSeverity.LOW
