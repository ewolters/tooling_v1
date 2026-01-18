"""
PyPI API client for fetching package information.
"""

from typing import Optional, Any
import httpx
from datetime import datetime

from ..models import VersionInfo, LicenseInfo


class PyPIChecker:
    """Fetches package information from PyPI."""

    BASE_URL = "https://pypi.org/pypi"

    def __init__(self, timeout: float = 10.0):
        self.timeout = timeout
        self._cache: dict[str, dict] = {}

    def get_package_info(self, package_name: str) -> Optional[dict]:
        """Fetch package information from PyPI."""
        if package_name in self._cache:
            return self._cache[package_name]

        # Normalize package name
        normalized = package_name.lower().replace("_", "-")

        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.get(f"{self.BASE_URL}/{normalized}/json")
                if response.status_code == 200:
                    data = response.json()
                    self._cache[package_name] = data
                    return data
                elif response.status_code == 404:
                    return None
        except httpx.RequestError:
            return None

        return None

    def get_version_info(self, package_name: str, current_version: Optional[str] = None) -> Optional[VersionInfo]:
        """Get version information for a package."""
        data = self.get_package_info(package_name)
        if not data:
            return None

        info = data.get("info", {})
        releases = data.get("releases", {})

        # Get latest version
        latest = info.get("version")

        # Find latest stable (non-prerelease) version
        stable_versions = []
        for version in releases.keys():
            # Skip prereleases
            if any(marker in version.lower() for marker in ["a", "b", "rc", "dev", "alpha", "beta"]):
                continue
            stable_versions.append(version)

        # Sort versions (simplified - real impl would use packaging.version)
        latest_stable = latest
        if stable_versions:
            try:
                from packaging.version import parse
                stable_versions.sort(key=parse, reverse=True)
                latest_stable = stable_versions[0]
            except ImportError:
                latest_stable = latest

        return VersionInfo(
            current=current_version,
            latest=latest,
            latest_stable=latest_stable,
        )

    def get_license_info(self, package_name: str) -> Optional[LicenseInfo]:
        """Get license information for a package."""
        data = self.get_package_info(package_name)
        if not data:
            return None

        info = data.get("info", {})
        license_name = info.get("license", "Unknown")

        # Check classifiers for more specific license info
        classifiers = info.get("classifiers", [])
        spdx_id = None
        is_osi = False
        is_copyleft = False

        for classifier in classifiers:
            if classifier.startswith("License :: OSI Approved"):
                is_osi = True
                # Extract license name from classifier
                parts = classifier.split(" :: ")
                if len(parts) >= 4:
                    license_name = parts[3]
                    spdx_id = self._classifier_to_spdx(parts[3])

        # Known copyleft licenses
        copyleft_keywords = ["GPL", "AGPL", "LGPL", "MPL", "EUPL"]
        if any(kw in license_name.upper() for kw in copyleft_keywords):
            is_copyleft = True

        return LicenseInfo(
            name=license_name,
            spdx_id=spdx_id,
            is_osi_approved=is_osi,
            is_copyleft=is_copyleft,
            url=info.get("project_urls", {}).get("License"),
        )

    def get_package_summary(self, package_name: str) -> Optional[str]:
        """Get package summary/description."""
        data = self.get_package_info(package_name)
        if not data:
            return None
        return data.get("info", {}).get("summary")

    def get_homepage(self, package_name: str) -> Optional[str]:
        """Get package homepage URL."""
        data = self.get_package_info(package_name)
        if not data:
            return None

        info = data.get("info", {})
        return (
            info.get("home_page") or
            info.get("project_urls", {}).get("Homepage") or
            info.get("project_urls", {}).get("Home")
        )

    def _classifier_to_spdx(self, classifier_license: str) -> Optional[str]:
        """Convert PyPI classifier license name to SPDX identifier."""
        mapping = {
            "MIT License": "MIT",
            "BSD License": "BSD-3-Clause",
            "Apache Software License": "Apache-2.0",
            "GNU General Public License v3 (GPLv3)": "GPL-3.0",
            "GNU Lesser General Public License v3 (LGPLv3)": "LGPL-3.0",
            "Mozilla Public License 2.0 (MPL 2.0)": "MPL-2.0",
            "ISC License (ISCL)": "ISC",
            "Python Software Foundation License": "PSF-2.0",
            "GNU General Public License v2 (GPLv2)": "GPL-2.0",
        }
        return mapping.get(classifier_license)
