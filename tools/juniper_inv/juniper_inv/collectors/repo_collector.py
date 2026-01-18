"""
Repo collector - gathers repository metadata.
"""

from pathlib import Path
from typing import Optional
import subprocess
import re

from ..models import RepoInfo, Framework
from .base import BaseCollector


class RepoCollector(BaseCollector):
    """Collects repository metadata."""

    def collect(self) -> RepoInfo:
        """Collect repository information."""
        name = self.root.name
        vcs = self._detect_vcs()
        branch = None
        commit = None
        remote_url = None

        if vcs == "git":
            branch = self._git_branch()
            commit = self._git_commit()
            remote_url = self._git_remote()

        frameworks = self._detect_frameworks()
        python_version = self._detect_python_version()

        return RepoInfo(
            name=name,
            path=str(self.root),
            vcs=vcs,
            branch=branch,
            commit=commit,
            remote_url=remote_url,
            frameworks=frameworks,
            python_version=python_version,
        )

    def _detect_vcs(self) -> Optional[str]:
        """Detect which VCS is used."""
        if (self.root / ".git").exists():
            return "git"
        if (self.root / ".hg").exists():
            return "hg"
        if (self.root / ".svn").exists():
            return "svn"
        return None

    def _git_branch(self) -> Optional[str]:
        """Get current git branch."""
        try:
            result = subprocess.run(
                ["git", "rev-parse", "--abbrev-ref", "HEAD"],
                cwd=self.root,
                capture_output=True,
                text=True,
                timeout=5,
            )
            if result.returncode == 0:
                return result.stdout.strip()
        except Exception:
            pass
        return None

    def _git_commit(self) -> Optional[str]:
        """Get current git commit hash."""
        try:
            result = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=self.root,
                capture_output=True,
                text=True,
                timeout=5,
            )
            if result.returncode == 0:
                return result.stdout.strip()[:12]
        except Exception:
            pass
        return None

    def _git_remote(self) -> Optional[str]:
        """Get git remote URL."""
        try:
            result = subprocess.run(
                ["git", "remote", "get-url", "origin"],
                cwd=self.root,
                capture_output=True,
                text=True,
                timeout=5,
            )
            if result.returncode == 0:
                return result.stdout.strip()
        except Exception:
            pass
        return None

    def _detect_frameworks(self) -> list[Framework]:
        """Detect which frameworks are used in the project."""
        frameworks = []

        # Check pyproject.toml for dependencies
        pyproject = self.root / "pyproject.toml"
        requirements = list(self.root.glob("requirements*.txt"))
        setup_py = self.root / "setup.py"

        deps_content = ""
        if pyproject.exists():
            try:
                deps_content += pyproject.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                pass
        for req in requirements:
            try:
                deps_content += req.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                pass
        if setup_py.exists():
            try:
                deps_content += setup_py.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                pass

        deps_lower = deps_content.lower()

        # Detect frameworks
        if "django" in deps_lower:
            frameworks.append(Framework.DJANGO)
        if "fastapi" in deps_lower:
            frameworks.append(Framework.FASTAPI)
        if "flask" in deps_lower:
            frameworks.append(Framework.FLASK)
        if "sqlalchemy" in deps_lower:
            frameworks.append(Framework.SQLALCHEMY)
        if "pydantic" in deps_lower:
            frameworks.append(Framework.PYDANTIC)
        if "typer" in deps_lower:
            frameworks.append(Framework.TYPER)
        if "click" in deps_lower:
            frameworks.append(Framework.CLICK)
        if "pytest" in deps_lower:
            frameworks.append(Framework.PYTEST)

        # Check for Django by looking for manage.py
        if (self.root / "manage.py").exists():
            if Framework.DJANGO not in frameworks:
                frameworks.append(Framework.DJANGO)

        return frameworks

    def _detect_python_version(self) -> Optional[str]:
        """Detect required Python version."""
        # Check pyproject.toml
        pyproject = self.root / "pyproject.toml"
        if pyproject.exists():
            try:
                content = pyproject.read_text(encoding="utf-8", errors="ignore")
                match = re.search(r'requires-python\s*=\s*["\']([^"\']+)["\']', content)
                if match:
                    return match.group(1)
                # Poetry style
                match = re.search(r'python\s*=\s*["\']([^"\']+)["\']', content)
                if match:
                    return match.group(1)
            except Exception:
                pass

        # Check setup.py
        setup_py = self.root / "setup.py"
        if setup_py.exists():
            try:
                content = setup_py.read_text(encoding="utf-8", errors="ignore")
                match = re.search(r'python_requires\s*=\s*["\']([^"\']+)["\']', content)
                if match:
                    return match.group(1)
            except Exception:
                pass

        # Check .python-version
        python_version_file = self.root / ".python-version"
        if python_version_file.exists():
            try:
                return python_version_file.read_text(encoding="utf-8").strip()
            except Exception:
                pass

        return None
