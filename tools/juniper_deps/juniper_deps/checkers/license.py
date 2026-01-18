"""
License compatibility checker.
"""

from typing import Optional

from ..models import Dependency, CheckResult, CheckSeverity, CheckType, LicenseInfo
from .pypi import PyPIChecker


# Licenses generally considered problematic for commercial use
COPYLEFT_LICENSES = {
    "GPL-2.0", "GPL-3.0", "AGPL-3.0", "LGPL-2.1", "LGPL-3.0",
    "GPL", "AGPL", "GPLv2", "GPLv3",
}

# Licenses that require attribution
ATTRIBUTION_REQUIRED = {
    "MIT", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0", "ISC",
    "BSD", "Apache",
}

# Licenses considered permissive and safe
PERMISSIVE_LICENSES = {
    "MIT", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0", "ISC",
    "Unlicense", "CC0-1.0", "WTFPL", "0BSD", "PSF-2.0", "Python-2.0",
}


class LicenseChecker:
    """Checks license compatibility for dependencies."""

    def __init__(
        self,
        pypi: Optional[PyPIChecker] = None,
        allow_copyleft: bool = False,
        project_license: Optional[str] = None,
    ):
        self.pypi = pypi or PyPIChecker()
        self.allow_copyleft = allow_copyleft
        self.project_license = project_license

    def check(self, dependency: Dependency) -> list[CheckResult]:
        """Check license compatibility for a dependency."""
        results = []

        license_info = self.pypi.get_license_info(dependency.name)
        if not license_info:
            results.append(
                CheckResult(
                    check_type=CheckType.LICENSE,
                    severity=CheckSeverity.LOW,
                    package=dependency.name,
                    message="Unable to determine license",
                    details="Could not fetch license information from PyPI",
                )
            )
            return results

        dependency.license_info = license_info

        # Check for copyleft
        if not self.allow_copyleft and self._is_copyleft(license_info):
            results.append(
                CheckResult(
                    check_type=CheckType.LICENSE,
                    severity=CheckSeverity.HIGH,
                    package=dependency.name,
                    message=f"Copyleft license: {license_info.name}",
                    details="This license may require you to open source your code",
                    url=license_info.url,
                )
            )

        # Check for non-OSI approved
        if not license_info.is_osi_approved:
            results.append(
                CheckResult(
                    check_type=CheckType.LICENSE,
                    severity=CheckSeverity.MEDIUM,
                    package=dependency.name,
                    message=f"Non-OSI license: {license_info.name}",
                    details="This license is not OSI approved",
                )
            )

        # Check for unknown license
        if license_info.name.lower() in ("unknown", "proprietary", ""):
            results.append(
                CheckResult(
                    check_type=CheckType.LICENSE,
                    severity=CheckSeverity.MEDIUM,
                    package=dependency.name,
                    message="Unknown or proprietary license",
                    details="Review the package's license before use",
                )
            )

        return results

    def _is_copyleft(self, license_info: LicenseInfo) -> bool:
        """Check if a license is copyleft."""
        if license_info.is_copyleft:
            return True

        # Check name and SPDX ID
        if license_info.spdx_id and license_info.spdx_id in COPYLEFT_LICENSES:
            return True

        name_upper = license_info.name.upper()
        return any(kw in name_upper for kw in ["GPL", "AGPL", "EUPL"])

    def is_permissive(self, license_info: LicenseInfo) -> bool:
        """Check if a license is permissive."""
        if license_info.spdx_id in PERMISSIVE_LICENSES:
            return True

        # Check name
        name_lower = license_info.name.lower()
        return any(
            lic.lower() in name_lower
            for lic in ["mit", "bsd", "apache", "isc", "unlicense", "public domain"]
        )

    def get_license_summary(self, dependencies: list[Dependency]) -> dict:
        """Get a summary of licenses across all dependencies."""
        summary: dict[str, list[str]] = {}

        for dep in dependencies:
            if dep.license_info:
                license_name = dep.license_info.spdx_id or dep.license_info.name
                if license_name not in summary:
                    summary[license_name] = []
                summary[license_name].append(dep.name)

        return summary
