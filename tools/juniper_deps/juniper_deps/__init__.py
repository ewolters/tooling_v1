"""
Juniper Deps - Dependency auditing tool.

Checks for:
- Outdated packages
- Known vulnerabilities (via PyPI/OSV)
- License compatibility
- Unused dependencies
- Version conflicts
"""

__version__ = "0.1.0"

from .models import (
    Dependency,
    DependencyCheck,
    VulnerabilityInfo,
    LicenseInfo,
    CheckResult,
    CheckSeverity,
)

__all__ = [
    "Dependency",
    "DependencyCheck",
    "VulnerabilityInfo",
    "LicenseInfo",
    "CheckResult",
    "CheckSeverity",
]
