"""
Installed packages checker - finds what's actually installed.
"""

from typing import Optional
import subprocess
import json
import sys

from ..models import Dependency


class InstalledChecker:
    """Gets installed package information from pip."""

    def __init__(self, python_path: Optional[str] = None):
        self.python_path = python_path or sys.executable

    def get_installed_packages(self) -> dict[str, str]:
        """Get dictionary of installed packages and versions."""
        try:
            result = subprocess.run(
                [self.python_path, "-m", "pip", "list", "--format=json"],
                capture_output=True,
                text=True,
                timeout=30,
            )

            if result.returncode == 0:
                packages = json.loads(result.stdout)
                return {
                    pkg["name"].lower().replace("_", "-"): pkg["version"]
                    for pkg in packages
                }
        except (subprocess.TimeoutExpired, json.JSONDecodeError, KeyError):
            pass

        return {}

    def get_outdated_packages(self) -> list[dict]:
        """Get list of outdated packages from pip."""
        try:
            result = subprocess.run(
                [self.python_path, "-m", "pip", "list", "--outdated", "--format=json"],
                capture_output=True,
                text=True,
                timeout=60,
            )

            if result.returncode == 0:
                return json.loads(result.stdout)
        except (subprocess.TimeoutExpired, json.JSONDecodeError):
            pass

        return []

    def enrich_dependency(self, dependency: Dependency, installed: dict[str, str]) -> None:
        """Enrich a dependency with installed version information."""
        normalized = dependency.name.lower().replace("_", "-")
        if normalized in installed:
            dependency.installed_version = installed[normalized]

    def check_conflicts(self) -> list[dict]:
        """Check for dependency conflicts using pip check."""
        try:
            result = subprocess.run(
                [self.python_path, "-m", "pip", "check"],
                capture_output=True,
                text=True,
                timeout=30,
            )

            if result.returncode != 0:
                # Parse conflict messages
                conflicts = []
                for line in result.stdout.splitlines():
                    if "requires" in line.lower():
                        conflicts.append({"message": line.strip()})
                return conflicts
        except subprocess.TimeoutExpired:
            pass

        return []

    def get_package_info(self, package_name: str) -> Optional[dict]:
        """Get detailed info about an installed package."""
        try:
            result = subprocess.run(
                [self.python_path, "-m", "pip", "show", package_name],
                capture_output=True,
                text=True,
                timeout=10,
            )

            if result.returncode == 0:
                info = {}
                for line in result.stdout.splitlines():
                    if ": " in line:
                        key, value = line.split(": ", 1)
                        info[key.lower().replace("-", "_")] = value
                return info
        except subprocess.TimeoutExpired:
            pass

        return None

    def get_dependency_tree(self, package_name: Optional[str] = None) -> dict:
        """Get dependency tree (requires pipdeptree to be installed)."""
        try:
            cmd = [self.python_path, "-m", "pipdeptree", "--json"]
            if package_name:
                cmd.extend(["--packages", package_name])

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30,
            )

            if result.returncode == 0:
                return json.loads(result.stdout)
        except (subprocess.TimeoutExpired, json.JSONDecodeError, FileNotFoundError):
            pass

        return {}
