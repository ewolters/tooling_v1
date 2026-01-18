"""
Dependency collector - extracts package dependencies from project files.
"""

from pathlib import Path
from typing import Optional
import re
import json

from ..models import DependencyInfo
from .base import BaseCollector


class DependencyCollector(BaseCollector):
    """Collects dependency information from project files."""

    def collect(self) -> list[DependencyInfo]:
        """Collect all dependencies from various sources."""
        dependencies: dict[str, DependencyInfo] = {}

        # Check various dependency sources
        self._collect_pyproject(dependencies)
        self._collect_requirements(dependencies)
        self._collect_setup_py(dependencies)
        self._collect_pipfile(dependencies)

        return list(dependencies.values())

    def _collect_pyproject(self, deps: dict[str, DependencyInfo]) -> None:
        """Collect dependencies from pyproject.toml."""
        pyproject = self.root / "pyproject.toml"
        if not pyproject.exists():
            return

        try:
            import toml
            data = toml.loads(pyproject.read_text(encoding="utf-8"))
        except Exception:
            # Fall back to regex parsing
            self._parse_pyproject_regex(pyproject, deps)
            return

        # Main dependencies
        project_deps = data.get("project", {}).get("dependencies", [])
        for dep in project_deps:
            info = self._parse_requirement(dep)
            if info:
                info.source = "pyproject.toml"
                deps[info.name] = info

        # Optional dependencies
        optional = data.get("project", {}).get("optional-dependencies", {})
        for group, group_deps in optional.items():
            for dep in group_deps:
                info = self._parse_requirement(dep)
                if info:
                    info.source = "pyproject.toml"
                    info.is_optional = True
                    info.extras.append(group)
                    if info.name not in deps:
                        deps[info.name] = info

        # Poetry dependencies
        poetry_deps = data.get("tool", {}).get("poetry", {}).get("dependencies", {})
        for name, version in poetry_deps.items():
            if name == "python":
                continue
            info = DependencyInfo(
                name=name,
                version_spec=str(version) if isinstance(version, str) else None,
                source="pyproject.toml (poetry)",
            )
            deps[name] = info

        # Poetry dev dependencies
        poetry_dev = data.get("tool", {}).get("poetry", {}).get("dev-dependencies", {})
        for name, version in poetry_dev.items():
            info = DependencyInfo(
                name=name,
                version_spec=str(version) if isinstance(version, str) else None,
                source="pyproject.toml (poetry)",
                is_dev=True,
            )
            deps[name] = info

    def _parse_pyproject_regex(self, path: Path, deps: dict[str, DependencyInfo]) -> None:
        """Parse pyproject.toml using regex when toml module unavailable."""
        content = path.read_text(encoding="utf-8", errors="ignore")

        # Match quoted strings in dependencies array
        in_deps = False
        for line in content.splitlines():
            if "dependencies" in line and "=" in line:
                in_deps = True
                continue
            if in_deps:
                if line.strip().startswith("]"):
                    in_deps = False
                    continue
                match = re.search(r'["\']([^"\']+)["\']', line)
                if match:
                    info = self._parse_requirement(match.group(1))
                    if info:
                        info.source = "pyproject.toml"
                        deps[info.name] = info

    def _collect_requirements(self, deps: dict[str, DependencyInfo]) -> None:
        """Collect dependencies from requirements*.txt files."""
        for req_file in self.root.glob("requirements*.txt"):
            if not self.should_include(req_file):
                continue

            is_dev = "dev" in req_file.name.lower() or "test" in req_file.name.lower()

            try:
                content = req_file.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue

            for line in content.splitlines():
                line = line.strip()
                if not line or line.startswith("#") or line.startswith("-"):
                    continue

                info = self._parse_requirement(line)
                if info:
                    info.source = req_file.name
                    info.is_dev = is_dev
                    if info.name not in deps or not deps[info.name].version_spec:
                        deps[info.name] = info

    def _collect_setup_py(self, deps: dict[str, DependencyInfo]) -> None:
        """Collect dependencies from setup.py."""
        setup_py = self.root / "setup.py"
        if not setup_py.exists():
            return

        try:
            content = setup_py.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            return

        # Match install_requires=[...]
        match = re.search(r"install_requires\s*=\s*\[(.*?)\]", content, re.DOTALL)
        if match:
            for req in re.findall(r'["\']([^"\']+)["\']', match.group(1)):
                info = self._parse_requirement(req)
                if info:
                    info.source = "setup.py"
                    if info.name not in deps:
                        deps[info.name] = info

        # Match extras_require={...}
        match = re.search(r"extras_require\s*=\s*\{(.*?)\}", content, re.DOTALL)
        if match:
            for extra, extra_deps in re.findall(
                r'["\'](\w+)["\']\s*:\s*\[(.*?)\]', match.group(1), re.DOTALL
            ):
                for req in re.findall(r'["\']([^"\']+)["\']', extra_deps):
                    info = self._parse_requirement(req)
                    if info:
                        info.source = "setup.py"
                        info.is_optional = True
                        info.extras.append(extra)
                        if info.name not in deps:
                            deps[info.name] = info

    def _collect_pipfile(self, deps: dict[str, DependencyInfo]) -> None:
        """Collect dependencies from Pipfile."""
        pipfile = self.root / "Pipfile"
        if not pipfile.exists():
            return

        try:
            import toml
            data = toml.loads(pipfile.read_text(encoding="utf-8"))
        except Exception:
            return

        # Main packages
        for name, version in data.get("packages", {}).items():
            info = DependencyInfo(
                name=name,
                version_spec=version if isinstance(version, str) else None,
                source="Pipfile",
            )
            deps[name] = info

        # Dev packages
        for name, version in data.get("dev-packages", {}).items():
            info = DependencyInfo(
                name=name,
                version_spec=version if isinstance(version, str) else None,
                source="Pipfile",
                is_dev=True,
            )
            deps[name] = info

    def _parse_requirement(self, req: str) -> Optional[DependencyInfo]:
        """Parse a requirement string into DependencyInfo."""
        req = req.strip()
        if not req or req.startswith("#"):
            return None

        # Handle extras: package[extra1,extra2]
        extras = []
        if "[" in req:
            match = re.match(r"([^\[]+)\[([^\]]+)\](.*)", req)
            if match:
                base = match.group(1)
                extras = [e.strip() for e in match.group(2).split(",")]
                version_part = match.group(3)
                req = base + version_part

        # Parse name and version specifier
        # Patterns: name>=1.0, name==1.0, name~=1.0, name<2.0, name>1.0, name
        match = re.match(r"([a-zA-Z0-9_-]+)\s*(.*)$", req)
        if not match:
            return None

        name = match.group(1).lower().replace("_", "-")
        version_spec = match.group(2).strip() if match.group(2) else None

        # Clean up version spec
        if version_spec:
            # Remove environment markers
            if ";" in version_spec:
                version_spec = version_spec.split(";")[0].strip()

        return DependencyInfo(
            name=name,
            version_spec=version_spec or None,
            extras=extras,
        )
