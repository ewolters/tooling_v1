"""
Exporters for Canon standards.

Convert parsed standards to various output formats.
"""

from __future__ import annotations
import json
from pathlib import Path
from typing import Optional, Any

from .ast import Standard, Section, Canon, Requirement, AntiPattern


class BaseExporter:
    """Base class for all exporters."""

    def export_standard(self, standard: Standard) -> str:
        """Export a single standard."""
        raise NotImplementedError

    def export_canon(self, canon: Canon) -> str:
        """Export a complete canon."""
        raise NotImplementedError


class MarkdownExporter(BaseExporter):
    """Export standards to Markdown format."""

    def __init__(self, include_toc: bool = True):
        self.include_toc = include_toc

    def export_standard(self, standard: Standard) -> str:
        """Export a single standard to Markdown."""
        lines = []

        # Title
        lines.append(f"# {standard.code}: {standard.title}")
        lines.append("")

        # Metadata
        if standard.metadata:
            lines.append("## Metadata")
            lines.append("")
            lines.append(f"- **Version:** {standard.metadata.version}")
            lines.append(f"- **Status:** {standard.metadata.status.value}")
            if standard.metadata.date:
                lines.append(f"- **Date:** {standard.metadata.date}")
            if standard.metadata.author:
                lines.append(f"- **Author:** {standard.metadata.author}")
            if standard.metadata.tags:
                lines.append(f"- **Tags:** {', '.join(standard.metadata.tags)}")
            lines.append("")

        # Stage
        lines.append(f"**Stage:** {standard.stage.value}")
        lines.append("")

        # Relationships
        if standard.relationships:
            lines.append("## Relationships")
            lines.append("")
            for rel in standard.relationships:
                lines.append(f"- **{rel.relation_type.value}:** {rel.target.code}")
                if rel.target.description:
                    lines.append(f"  - {rel.target.description}")
            lines.append("")

        # Table of contents
        if self.include_toc and standard.sections:
            lines.append("## Table of Contents")
            lines.append("")
            for section in standard.sections:
                self._add_toc_entry(lines, section, 0)
            lines.append("")

        # Sections
        for section in standard.sections:
            self._export_section(lines, section, 2)

        # Cross-references
        if standard.crossrefs:
            lines.append("## Cross-References")
            lines.append("")
            for xref in standard.crossrefs:
                arrow = "->" if xref.direction.value == "outbound" else "<-"
                lines.append(f"- {arrow} {xref.target.code}")
                if xref.target.description:
                    lines.append(f"  - {xref.target.description}")
            lines.append("")

        return "\n".join(lines)

    def _add_toc_entry(self, lines: list[str], section: Section, depth: int) -> None:
        """Add a TOC entry for a section."""
        indent = "  " * depth
        lines.append(f"{indent}- [{section.number}. {section.title}](#{section.number.replace('.', '')}-{section.title.lower().replace(' ', '-')})")
        for sub in section.subsections:
            self._add_toc_entry(lines, sub, depth + 1)

    def _export_section(self, lines: list[str], section: Section, level: int) -> None:
        """Export a section to Markdown."""
        header = "#" * level
        lines.append(f"{header} {section.number}. {section.title}")
        lines.append("")

        # Section type badge
        if section.section_type.value == "informative":
            lines.append("*[Informative]*")
            lines.append("")

        # Content
        if section.content:
            lines.append(section.content)
            lines.append("")

        # Requirements
        if section.requirements:
            for req in section.requirements:
                self._export_requirement(lines, req)
            lines.append("")

        # Anti-patterns
        if section.antipatterns:
            lines.append(f"{'#' * (level + 1)} Anti-Patterns")
            lines.append("")
            for anti in section.antipatterns:
                self._export_antipattern(lines, anti)
            lines.append("")

        # Subsections
        for sub in section.subsections:
            self._export_section(lines, sub, level + 1)

    def _export_requirement(self, lines: list[str], req: Requirement) -> None:
        """Export a requirement to Markdown."""
        lines.append(f"**{req.id}:** {req.text}")
        if req.keywords:
            lines.append(f"  - Keywords: {', '.join(req.keywords)}")
        if req.invariant:
            lines.append(f"  - Invariant: `{req.invariant}`")
        lines.append("")

    def _export_antipattern(self, lines: list[str], anti: AntiPattern) -> None:
        """Export an anti-pattern to Markdown."""
        lines.append(f"**{anti.id}** ({anti.severity.value}): {anti.description}")
        if anti.detect:
            lines.append(f"  - Detection: `{anti.detect}`")
        if anti.remediation:
            lines.append(f"  - Remediation: {anti.remediation}")
        lines.append("")

    def export_canon(self, canon: Canon) -> str:
        """Export a complete canon to Markdown."""
        lines = []
        lines.append("# Standards Canon")
        lines.append("")

        # Overview
        lines.append("## Standards Overview")
        lines.append("")
        lines.append("| Code | Title | Stage | Status |")
        lines.append("|------|-------|-------|--------|")
        for code, std in canon.standards.items():
            status = std.metadata.status.value if std.metadata else "draft"
            lines.append(f"| {code} | {std.title} | {std.stage.value} | {status} |")
        lines.append("")

        # Each standard
        for code, std in canon.standards.items():
            lines.append("---")
            lines.append("")
            lines.append(self.export_standard(std))

        return "\n".join(lines)


class JSONExporter(BaseExporter):
    """Export standards to JSON format."""

    def __init__(self, indent: int = 2):
        self.indent = indent

    def export_standard(self, standard: Standard) -> str:
        """Export a single standard to JSON."""
        return json.dumps(standard.to_dict(), indent=self.indent)

    def export_canon(self, canon: Canon) -> str:
        """Export a complete canon to JSON."""
        return json.dumps(canon.to_dict(), indent=self.indent)


class YAMLExporter(BaseExporter):
    """Export standards to YAML format."""

    def export_standard(self, standard: Standard) -> str:
        """Export a single standard to YAML."""
        import yaml
        return yaml.dump(standard.to_dict(), default_flow_style=False, sort_keys=False)

    def export_canon(self, canon: Canon) -> str:
        """Export a complete canon to YAML."""
        import yaml
        return yaml.dump(canon.to_dict(), default_flow_style=False, sort_keys=False)


class HTMLExporter(BaseExporter):
    """Export standards to HTML format."""

    def __init__(self, template: Optional[str] = None):
        self.template = template

    def export_standard(self, standard: Standard) -> str:
        """Export a single standard to HTML."""
        md = MarkdownExporter().export_standard(standard)
        return self._markdown_to_html(md, standard.title)

    def export_canon(self, canon: Canon) -> str:
        """Export a complete canon to HTML."""
        md = MarkdownExporter().export_canon(canon)
        return self._markdown_to_html(md, "Standards Canon")

    def _markdown_to_html(self, markdown: str, title: str) -> str:
        """Convert markdown to HTML with basic styling."""
        # Simple markdown conversion (could use a library like markdown2)
        import html
        import re

        content = html.escape(markdown)

        # Headers
        content = re.sub(r'^###### (.+)$', r'<h6>\1</h6>', content, flags=re.MULTILINE)
        content = re.sub(r'^##### (.+)$', r'<h5>\1</h5>', content, flags=re.MULTILINE)
        content = re.sub(r'^#### (.+)$', r'<h4>\1</h4>', content, flags=re.MULTILINE)
        content = re.sub(r'^### (.+)$', r'<h3>\1</h3>', content, flags=re.MULTILINE)
        content = re.sub(r'^## (.+)$', r'<h2>\1</h2>', content, flags=re.MULTILINE)
        content = re.sub(r'^# (.+)$', r'<h1>\1</h1>', content, flags=re.MULTILINE)

        # Bold and italic
        content = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', content)
        content = re.sub(r'\*(.+?)\*', r'<em>\1</em>', content)

        # Code
        content = re.sub(r'`(.+?)`', r'<code>\1</code>', content)

        # Lists
        content = re.sub(r'^- (.+)$', r'<li>\1</li>', content, flags=re.MULTILINE)

        # Paragraphs (simple)
        content = re.sub(r'\n\n', '</p><p>', content)

        return f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>{html.escape(title)}</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Oxygen-Sans, Ubuntu, Cantarell, "Helvetica Neue", sans-serif; max-width: 800px; margin: 0 auto; padding: 20px; line-height: 1.6; }}
        h1, h2, h3 {{ color: #333; }}
        code {{ background: #f4f4f4; padding: 2px 6px; border-radius: 3px; }}
        table {{ border-collapse: collapse; width: 100%; }}
        th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
        th {{ background: #f4f4f4; }}
        .badge {{ display: inline-block; padding: 2px 8px; border-radius: 3px; font-size: 0.8em; }}
        .badge-draft {{ background: #ffc107; }}
        .badge-approved {{ background: #28a745; color: white; }}
        .badge-deprecated {{ background: #dc3545; color: white; }}
    </style>
</head>
<body>
<p>{content}</p>
</body>
</html>"""


class RequirementsExporter(BaseExporter):
    """Export just requirements in a flat format."""

    def export_standard(self, standard: Standard) -> str:
        """Export requirements from a single standard."""
        lines = []
        lines.append(f"# Requirements from {standard.code}")
        lines.append("")

        for req in standard.all_requirements():
            lines.append(f"- [{req.id}] {req.text}")
            if req.keywords:
                lines.append(f"  Keywords: {', '.join(req.keywords)}")
            if req.invariant:
                lines.append(f"  Invariant: {req.invariant}")
            lines.append("")

        return "\n".join(lines)

    def export_canon(self, canon: Canon) -> str:
        """Export all requirements from canon."""
        lines = []
        lines.append("# All Requirements")
        lines.append("")

        for code, req in canon.all_requirements():
            lines.append(f"- [{code}/{req.id}] {req.text}")
            if req.keywords:
                lines.append(f"  Keywords: {', '.join(req.keywords)}")
            lines.append("")

        return "\n".join(lines)


def get_exporter(format: str) -> BaseExporter:
    """Get an exporter by format name."""
    exporters = {
        "markdown": MarkdownExporter,
        "md": MarkdownExporter,
        "json": JSONExporter,
        "yaml": YAMLExporter,
        "yml": YAMLExporter,
        "html": HTMLExporter,
        "requirements": RequirementsExporter,
        "reqs": RequirementsExporter,
    }

    if format.lower() not in exporters:
        raise ValueError(f"Unknown format: {format}. Available: {', '.join(exporters.keys())}")

    return exporters[format.lower()]()
