"""
Data models for Juniper Deps.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, Any
import json


class CheckSeverity(Enum):
    """Severity levels for dependency checks."""
    CRITICAL = "critical"  # Known vulnerability, must fix
    HIGH = "high"  # Major version behind, deprecated
    MEDIUM = "medium"  # Minor version behind, license concern
    LOW = "low"  # Patch available, informational
    INFO = "info"  # Informational only


class CheckType(Enum):
    """Types of dependency checks."""
    OUTDATED = "outdated"
    VULNERABILITY = "vulnerability"
    LICENSE = "license"
    UNUSED = "unused"
    CONFLICT = "conflict"
    DEPRECATED = "deprecated"
    MISSING = "missing"


@dataclass
class VulnerabilityInfo:
    """Information about a known vulnerability."""
    id: str  # CVE or advisory ID
    summary: str
    severity: str
    fixed_in: Optional[str] = None
    url: Optional[str] = None
    published: Optional[datetime] = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "summary": self.summary,
            "severity": self.severity,
            "fixed_in": self.fixed_in,
            "url": self.url,
            "published": self.published.isoformat() if self.published else None,
        }


@dataclass
class LicenseInfo:
    """Information about a package license."""
    name: str
    spdx_id: Optional[str] = None
    is_osi_approved: bool = True
    is_copyleft: bool = False
    requires_attribution: bool = False
    url: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "spdx_id": self.spdx_id,
            "osi_approved": self.is_osi_approved,
            "copyleft": self.is_copyleft,
            "requires_attribution": self.requires_attribution,
            "url": self.url,
        }


@dataclass
class VersionInfo:
    """Version information for a package."""
    current: Optional[str] = None
    latest: Optional[str] = None
    latest_stable: Optional[str] = None
    wanted: Optional[str] = None  # What version spec requires

    @property
    def is_outdated(self) -> bool:
        if not self.current or not self.latest:
            return False
        return self.current != self.latest

    @property
    def versions_behind(self) -> Optional[int]:
        """Rough estimate of how many versions behind."""
        # This is simplified - real implementation would compare semver
        if not self.is_outdated:
            return 0
        return None  # Would need version list to calculate

    def to_dict(self) -> dict:
        return {
            "current": self.current,
            "latest": self.latest,
            "latest_stable": self.latest_stable,
            "wanted": self.wanted,
            "is_outdated": self.is_outdated,
        }


@dataclass
class Dependency:
    """Complete information about a dependency."""
    name: str
    version_spec: Optional[str] = None
    installed_version: Optional[str] = None
    source: str = "unknown"  # pyproject.toml, requirements.txt, etc.
    is_dev: bool = False
    is_direct: bool = True  # vs transitive
    version_info: Optional[VersionInfo] = None
    license_info: Optional[LicenseInfo] = None
    vulnerabilities: list[VulnerabilityInfo] = field(default_factory=list)
    python_requires: Optional[str] = None
    homepage: Optional[str] = None
    summary: Optional[str] = None

    @property
    def has_vulnerabilities(self) -> bool:
        return len(self.vulnerabilities) > 0

    @property
    def is_outdated(self) -> bool:
        return self.version_info.is_outdated if self.version_info else False

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "version_spec": self.version_spec,
            "installed_version": self.installed_version,
            "source": self.source,
            "is_dev": self.is_dev,
            "is_direct": self.is_direct,
            "version_info": self.version_info.to_dict() if self.version_info else None,
            "license_info": self.license_info.to_dict() if self.license_info else None,
            "vulnerabilities": [v.to_dict() for v in self.vulnerabilities],
            "python_requires": self.python_requires,
            "homepage": self.homepage,
            "summary": self.summary,
        }


@dataclass
class CheckResult:
    """Result of a dependency check."""
    check_type: CheckType
    severity: CheckSeverity
    package: str
    message: str
    details: Optional[str] = None
    fix_suggestion: Optional[str] = None
    url: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "type": self.check_type.value,
            "severity": self.severity.value,
            "package": self.package,
            "message": self.message,
            "details": self.details,
            "fix": self.fix_suggestion,
            "url": self.url,
        }


@dataclass
class DependencyCheck:
    """Complete dependency check results."""
    dependencies: list[Dependency] = field(default_factory=list)
    results: list[CheckResult] = field(default_factory=list)
    checked_at: datetime = field(default_factory=datetime.now)

    @property
    def total_dependencies(self) -> int:
        return len(self.dependencies)

    @property
    def outdated_count(self) -> int:
        return sum(1 for d in self.dependencies if d.is_outdated)

    @property
    def vulnerable_count(self) -> int:
        return sum(1 for d in self.dependencies if d.has_vulnerabilities)

    @property
    def critical_count(self) -> int:
        return sum(1 for r in self.results if r.severity == CheckSeverity.CRITICAL)

    @property
    def high_count(self) -> int:
        return sum(1 for r in self.results if r.severity == CheckSeverity.HIGH)

    def to_dict(self) -> dict:
        return {
            "dependencies": [d.to_dict() for d in self.dependencies],
            "results": [r.to_dict() for r in self.results],
            "checked_at": self.checked_at.isoformat(),
            "summary": {
                "total": self.total_dependencies,
                "outdated": self.outdated_count,
                "vulnerable": self.vulnerable_count,
                "critical": self.critical_count,
                "high": self.high_count,
            },
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, default=str)
