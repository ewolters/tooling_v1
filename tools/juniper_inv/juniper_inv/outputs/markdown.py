"""
Markdown output formatter for documentation.
"""

from ..models import Inventory, InventoryDiff
from ..analyzers.stats import analyze_inventory


class MarkdownOutput:
    """Generates Markdown output for documentation."""

    def format_inventory(self, inventory: Inventory) -> str:
        """Format inventory as Markdown."""
        stats = analyze_inventory(inventory)
        lines = []

        # Header
        lines.append(f"# Inventory: {inventory.repo.name}")
        lines.append("")
        lines.append(f"**Path:** `{inventory.repo.path}`")
        if inventory.repo.branch:
            lines.append(f"**Branch:** {inventory.repo.branch}")
        if inventory.repo.commit:
            lines.append(f"**Commit:** `{inventory.repo.commit}`")
        lines.append(f"**Collected:** {inventory.collected_at.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        lines.append("")

        # Summary
        lines.append("## Summary")
        lines.append("")
        lines.append("| Metric | Value |")
        lines.append("|--------|-------|")
        lines.append(f"| Files | {stats.total_files} |")
        lines.append(f"| Lines | {stats.total_lines:,} |")
        lines.append(f"| Models | {stats.total_models} |")
        lines.append(f"| Endpoints | {stats.total_endpoints} |")
        lines.append(f"| Dependencies | {stats.total_dependencies} |")
        lines.append(f"| Config Files | {stats.total_configs} |")
        lines.append("")

        # Frameworks
        if stats.frameworks:
            lines.append("## Frameworks")
            lines.append("")
            lines.append("| Framework | Models | Endpoints |")
            lines.append("|-----------|--------|-----------|")
            for fw, fs in stats.frameworks.items():
                lines.append(f"| {fw} | {fs.models} | {fs.endpoints} |")
            lines.append("")

        # Languages
        if stats.languages:
            lines.append("## Languages")
            lines.append("")
            lines.append("| Language | Files | Lines | % |")
            lines.append("|----------|-------|-------|---|")
            for lang, ls in sorted(
                stats.languages.items(), key=lambda x: x[1].lines, reverse=True
            ):
                lines.append(f"| {lang} | {ls.files} | {ls.lines:,} | {ls.percentage}% |")
            lines.append("")

        # Models
        if inventory.models:
            lines.append("## Models")
            lines.append("")
            lines.append("| Name | Location | Framework | Fields |")
            lines.append("|------|----------|-----------|--------|")
            for model in sorted(inventory.models, key=lambda m: m.name):
                loc = f"`{model.location.file}:{model.location.line}`"
                lines.append(
                    f"| {model.name} | {loc} | {model.framework.value} | {len(model.fields)} |"
                )
            lines.append("")

        # Endpoints
        if inventory.endpoints:
            lines.append("## Endpoints")
            lines.append("")
            lines.append("| Method | Path | Function | Async |")
            lines.append("|--------|------|----------|-------|")
            for ep in sorted(inventory.endpoints, key=lambda e: e.path):
                async_str = "Yes" if ep.is_async else "No"
                lines.append(
                    f"| {ep.method.value} | `{ep.path}` | {ep.function_name} | {async_str} |"
                )
            lines.append("")

        # Dependencies
        if inventory.dependencies:
            lines.append("## Dependencies")
            lines.append("")

            # Group by type
            main_deps = [d for d in inventory.dependencies if not d.is_dev and not d.is_optional]
            dev_deps = [d for d in inventory.dependencies if d.is_dev]
            opt_deps = [d for d in inventory.dependencies if d.is_optional and not d.is_dev]

            if main_deps:
                lines.append("### Main Dependencies")
                lines.append("")
                for dep in sorted(main_deps, key=lambda d: d.name):
                    version = dep.version_spec or "any"
                    lines.append(f"- **{dep.name}** ({version})")
                lines.append("")

            if dev_deps:
                lines.append("### Development Dependencies")
                lines.append("")
                for dep in sorted(dev_deps, key=lambda d: d.name):
                    version = dep.version_spec or "any"
                    lines.append(f"- **{dep.name}** ({version})")
                lines.append("")

            if opt_deps:
                lines.append("### Optional Dependencies")
                lines.append("")
                for dep in sorted(opt_deps, key=lambda d: d.name):
                    version = dep.version_spec or "any"
                    extras = ", ".join(dep.extras) if dep.extras else ""
                    lines.append(f"- **{dep.name}** ({version}) [{extras}]")
                lines.append("")

        # Configs
        if inventory.configs:
            lines.append("## Configuration Files")
            lines.append("")
            lines.append("| Path | Format | Keys | Secrets |")
            lines.append("|------|--------|------|---------|")
            for config in sorted(inventory.configs, key=lambda c: c.path):
                secrets = "Yes" if config.has_secrets else "No"
                lines.append(
                    f"| `{config.path}` | {config.format.value} | {len(config.keys)} | {secrets} |"
                )
            lines.append("")

        return "\n".join(lines)

    def format_diff(self, diff: InventoryDiff) -> str:
        """Format inventory diff as Markdown."""
        lines = []

        lines.append("# Inventory Changes")
        lines.append("")

        if not diff.has_changes:
            lines.append("No changes detected.")
            return "\n".join(lines)

        # Models
        if diff.added_models or diff.removed_models or diff.modified_models:
            lines.append("## Models")
            lines.append("")
            if diff.added_models:
                lines.append("### Added")
                for name in diff.added_models:
                    lines.append(f"- {name}")
                lines.append("")
            if diff.removed_models:
                lines.append("### Removed")
                for name in diff.removed_models:
                    lines.append(f"- {name}")
                lines.append("")
            if diff.modified_models:
                lines.append("### Modified")
                for name in diff.modified_models:
                    lines.append(f"- {name}")
                lines.append("")

        # Endpoints
        if diff.added_endpoints or diff.removed_endpoints:
            lines.append("## Endpoints")
            lines.append("")
            if diff.added_endpoints:
                lines.append("### Added")
                for ep in diff.added_endpoints:
                    lines.append(f"- `{ep}`")
                lines.append("")
            if diff.removed_endpoints:
                lines.append("### Removed")
                for ep in diff.removed_endpoints:
                    lines.append(f"- `{ep}`")
                lines.append("")

        # Dependencies
        if diff.added_dependencies or diff.removed_dependencies or diff.version_changes:
            lines.append("## Dependencies")
            lines.append("")
            if diff.added_dependencies:
                lines.append("### Added")
                for name in diff.added_dependencies:
                    lines.append(f"- {name}")
                lines.append("")
            if diff.removed_dependencies:
                lines.append("### Removed")
                for name in diff.removed_dependencies:
                    lines.append(f"- {name}")
                lines.append("")
            if diff.version_changes:
                lines.append("### Version Changes")
                lines.append("")
                lines.append("| Package | Old | New |")
                lines.append("|---------|-----|-----|")
                for name, (old, new) in diff.version_changes.items():
                    lines.append(f"| {name} | {old} | {new} |")
                lines.append("")

        # Summary
        lines.append("## Summary")
        lines.append("")
        if diff.file_count_delta:
            sign = "+" if diff.file_count_delta > 0 else ""
            lines.append(f"- Files: {sign}{diff.file_count_delta}")
        if diff.line_count_delta:
            sign = "+" if diff.line_count_delta > 0 else ""
            lines.append(f"- Lines: {sign}{diff.line_count_delta:,}")

        return "\n".join(lines)
