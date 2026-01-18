"""
JSON output formatter for programmatic use and snapshots.
"""

import json
from pathlib import Path
from typing import Optional

from ..models import Inventory, InventoryDiff, Snapshot
from ..analyzers.stats import analyze_inventory


class JsonOutput:
    """Generates JSON output for inventories."""

    def __init__(self, indent: int = 2, include_files: bool = False):
        """
        Initialize JSON output formatter.

        Args:
            indent: JSON indentation level
            include_files: Whether to include full file list (can be large)
        """
        self.indent = indent
        self.include_files = include_files

    def format_inventory(self, inventory: Inventory) -> str:
        """Format inventory as JSON string."""
        data = inventory.to_dict()

        # Optionally exclude file list to reduce size
        if not self.include_files:
            data["files"] = f"[{len(inventory.files)} files - use --include-files to show]"

        return json.dumps(data, indent=self.indent, default=str)

    def format_stats(self, inventory: Inventory) -> str:
        """Format inventory statistics as JSON."""
        stats = analyze_inventory(inventory)
        return json.dumps(stats.to_dict(), indent=self.indent)

    def format_diff(self, diff: InventoryDiff) -> str:
        """Format inventory diff as JSON."""
        return json.dumps(diff.to_dict(), indent=self.indent)

    def format_snapshot(self, snapshot: Snapshot) -> str:
        """Format snapshot as JSON."""
        return json.dumps(snapshot.to_dict(), indent=self.indent, default=str)

    def save_inventory(self, inventory: Inventory, path: Path) -> None:
        """Save inventory to a JSON file."""
        path.write_text(self.format_inventory(inventory), encoding="utf-8")

    def load_inventory(self, path: Path) -> Inventory:
        """Load inventory from a JSON file."""
        data = json.loads(path.read_text(encoding="utf-8"))
        return self._dict_to_inventory(data)

    def _dict_to_inventory(self, data: dict) -> Inventory:
        """Convert a dictionary back to an Inventory object."""
        from datetime import datetime
        from ..models import (
            Inventory, RepoInfo, FileInfo, ModelInfo, EndpointInfo,
            ConfigInfo, DependencyInfo, Framework, EndpointMethod,
            ConfigFormat, Location, FieldInfo, MethodInfo, ImportInfo
        )

        # Reconstruct RepoInfo
        repo_data = data.get("repo", {})
        repo = RepoInfo(
            name=repo_data.get("name", "unknown"),
            path=repo_data.get("path", "."),
            vcs=repo_data.get("vcs"),
            branch=repo_data.get("branch"),
            commit=repo_data.get("commit"),
            remote_url=repo_data.get("remote_url"),
            frameworks=[Framework(f) for f in repo_data.get("frameworks", [])],
            python_version=repo_data.get("python_version"),
        )

        # Reconstruct files
        files = []
        files_data = data.get("files", [])
        if isinstance(files_data, list):
            for f_data in files_data:
                files.append(FileInfo(
                    path=f_data.get("path", ""),
                    language=f_data.get("language", "unknown"),
                    lines=f_data.get("lines", 0),
                    size_bytes=f_data.get("size_bytes", 0),
                    has_tests=f_data.get("has_tests", False),
                    has_docstring=f_data.get("has_docstring", False),
                ))

        # Reconstruct models
        models = []
        for m_data in data.get("models", []):
            loc = m_data.get("location", {})
            models.append(ModelInfo(
                name=m_data.get("name", ""),
                location=Location(
                    file=loc.get("file", ""),
                    line=loc.get("line", 0),
                ),
                bases=m_data.get("bases", []),
                framework=Framework(m_data.get("framework", "unknown")),
                decorators=m_data.get("decorators", []),
                docstring=m_data.get("docstring"),
                table_name=m_data.get("table_name"),
            ))

        # Reconstruct endpoints
        endpoints = []
        for e_data in data.get("endpoints", []):
            loc = e_data.get("location", {})
            endpoints.append(EndpointInfo(
                path=e_data.get("path", ""),
                method=EndpointMethod(e_data.get("method", "GET")),
                location=Location(
                    file=loc.get("file", ""),
                    line=loc.get("line", 0),
                ),
                function_name=e_data.get("function", ""),
                is_async=e_data.get("is_async", False),
                docstring=e_data.get("docstring"),
            ))

        # Reconstruct configs
        configs = []
        for c_data in data.get("configs", []):
            configs.append(ConfigInfo(
                path=c_data.get("path", ""),
                format=ConfigFormat(c_data.get("format", "unknown")),
                keys=c_data.get("keys", []),
                has_secrets=c_data.get("has_secrets", False),
                secret_keys=c_data.get("secret_keys", []),
                env_vars=c_data.get("env_vars", []),
                size_bytes=c_data.get("size_bytes", 0),
            ))

        # Reconstruct dependencies
        dependencies = []
        for d_data in data.get("dependencies", []):
            dependencies.append(DependencyInfo(
                name=d_data.get("name", ""),
                version_spec=d_data.get("version_spec"),
                installed_version=d_data.get("installed_version"),
                is_dev=d_data.get("is_dev", False),
                is_optional=d_data.get("is_optional", False),
                source=d_data.get("source", "unknown"),
                extras=d_data.get("extras", []),
            ))

        # Parse collected_at
        collected_at = data.get("collected_at")
        if isinstance(collected_at, str):
            try:
                collected_at = datetime.fromisoformat(collected_at.replace("Z", "+00:00"))
            except ValueError:
                collected_at = datetime.now()
        else:
            collected_at = datetime.now()

        return Inventory(
            repo=repo,
            files=files,
            models=models,
            endpoints=endpoints,
            configs=configs,
            dependencies=dependencies,
            collected_at=collected_at,
        )
