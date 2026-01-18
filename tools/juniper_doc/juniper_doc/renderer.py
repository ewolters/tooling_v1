"""
Markdown documentation renderer.
"""

from pathlib import Path
from typing import Optional

from .models import (
    Documentation,
    ModuleDoc,
    ClassDoc,
    FunctionDoc,
    CLICommand,
    APIEndpoint,
    Parameter,
)


class MarkdownRenderer:
    """Renders documentation as Markdown."""

    def render(self, doc: Documentation) -> str:
        """Render full documentation to markdown."""
        lines = []

        # Title
        lines.append(f"# {doc.name}")
        lines.append("")

        # Table of contents
        lines.append("## Table of Contents")
        lines.append("")

        if doc.modules:
            lines.append("- [Modules](#modules)")
        if doc.cli_commands:
            lines.append("- [CLI Commands](#cli-commands)")
        if doc.api_endpoints:
            lines.append("- [API Endpoints](#api-endpoints)")
        lines.append("")

        # Modules
        if doc.modules:
            lines.extend(self._render_modules(doc.modules))

        # CLI Commands
        if doc.cli_commands:
            lines.extend(self._render_cli(doc.cli_commands))

        # API Endpoints
        if doc.api_endpoints:
            lines.extend(self._render_api(doc.api_endpoints))

        return "\n".join(lines)

    def render_module(self, module: ModuleDoc) -> str:
        """Render a single module to markdown."""
        lines = []
        lines.extend(self._render_module(module))
        return "\n".join(lines)

    def _render_modules(self, modules: list[ModuleDoc]) -> list[str]:
        """Render modules section."""
        lines = []
        lines.append("## Modules")
        lines.append("")

        for module in sorted(modules, key=lambda m: m.name):
            lines.extend(self._render_module(module))

        return lines

    def _render_module(self, module: ModuleDoc) -> list[str]:
        """Render a single module."""
        lines = []

        # Module header
        lines.append(f"### `{module.name}`")
        lines.append("")

        if module.docstring:
            lines.append(module.docstring)
            lines.append("")

        # Classes
        for cls in module.classes:
            lines.extend(self._render_class(cls))

        # Functions
        for func in module.functions:
            if not func.name.startswith("_"):
                lines.extend(self._render_function(func))

        return lines

    def _render_class(self, cls: ClassDoc) -> list[str]:
        """Render a class."""
        lines = []

        # Class header
        bases_str = f"({', '.join(cls.bases)})" if cls.bases else ""
        lines.append(f"#### class `{cls.name}`{bases_str}")
        lines.append("")

        if cls.docstring:
            lines.append(cls.docstring)
            lines.append("")

        # Attributes
        if cls.attributes:
            lines.append("**Attributes:**")
            lines.append("")
            for attr in cls.attributes:
                type_str = f": {attr.type}" if attr.type else ""
                default_str = f" = {attr.default}" if attr.default else ""
                lines.append(f"- `{attr.name}{type_str}{default_str}`")
            lines.append("")

        # Methods
        public_methods = [m for m in cls.methods if not m.name.startswith("_")]
        if public_methods:
            lines.append("**Methods:**")
            lines.append("")
            for method in public_methods:
                lines.extend(self._render_method(method))

        return lines

    def _render_function(self, func: FunctionDoc) -> list[str]:
        """Render a function."""
        lines = []

        # Function signature
        lines.append(f"#### `{func.signature}`")
        lines.append("")

        if func.docstring:
            # Just the summary
            summary = func.docstring.split("\n")[0]
            lines.append(summary)
            lines.append("")

        # Parameters
        if func.parameters:
            lines.append("**Parameters:**")
            lines.append("")
            for param in func.parameters:
                lines.append(self._format_param(param))
            lines.append("")

        # Returns
        if func.returns or func.return_type:
            lines.append("**Returns:**")
            lines.append("")
            if func.return_type:
                lines.append(f"- `{func.return_type}`")
            if func.returns:
                lines.append(f"  {func.returns}")
            lines.append("")

        # Examples
        if func.examples:
            lines.append("**Examples:**")
            lines.append("")
            lines.append("```python")
            for ex in func.examples:
                lines.append(ex)
            lines.append("```")
            lines.append("")

        return lines

    def _render_method(self, method: FunctionDoc) -> list[str]:
        """Render a method (shorter form)."""
        lines = []

        sig = method.signature.replace("def ", "")
        lines.append(f"- `{sig}`")

        if method.docstring:
            summary = method.docstring.split("\n")[0]
            lines.append(f"  {summary}")

        return lines

    def _render_cli(self, commands: list[CLICommand]) -> list[str]:
        """Render CLI commands section."""
        lines = []
        lines.append("## CLI Commands")
        lines.append("")

        for cmd in commands:
            lines.extend(self._render_command(cmd))

        return lines

    def _render_command(self, cmd: CLICommand) -> list[str]:
        """Render a CLI command."""
        lines = []

        lines.append(f"### `{cmd.name}`")
        lines.append("")

        if cmd.help:
            lines.append(cmd.help)
            lines.append("")

        # Usage
        if cmd.usage:
            lines.append("**Usage:**")
            lines.append("")
            lines.append(f"```bash")
            lines.append(cmd.usage)
            lines.append("```")
            lines.append("")

        # Arguments
        if cmd.arguments:
            lines.append("**Arguments:**")
            lines.append("")
            for arg in cmd.arguments:
                lines.append(self._format_param(arg))
            lines.append("")

        # Options
        if cmd.options:
            lines.append("**Options:**")
            lines.append("")
            for opt in cmd.options:
                lines.append(self._format_param(opt))
            lines.append("")

        # Examples
        if cmd.examples:
            lines.append("**Examples:**")
            lines.append("")
            lines.append("```bash")
            for ex in cmd.examples:
                lines.append(ex)
            lines.append("```")
            lines.append("")

        # Subcommands
        for sub in cmd.subcommands:
            lines.extend(self._render_command(sub))

        return lines

    def _render_api(self, endpoints: list[APIEndpoint]) -> list[str]:
        """Render API endpoints section."""
        lines = []
        lines.append("## API Endpoints")
        lines.append("")

        # Group by tags if available
        tagged = {}
        untagged = []

        for endpoint in endpoints:
            if endpoint.tags:
                for tag in endpoint.tags:
                    if tag not in tagged:
                        tagged[tag] = []
                    tagged[tag].append(endpoint)
            else:
                untagged.append(endpoint)

        # Render tagged groups
        for tag, eps in sorted(tagged.items()):
            lines.append(f"### {tag}")
            lines.append("")
            for ep in eps:
                lines.extend(self._render_endpoint(ep))

        # Render untagged
        if untagged:
            if tagged:
                lines.append("### Other")
                lines.append("")
            for ep in untagged:
                lines.extend(self._render_endpoint(ep))

        return lines

    def _render_endpoint(self, ep: APIEndpoint) -> list[str]:
        """Render an API endpoint."""
        lines = []

        lines.append(f"#### `{ep.method}` {ep.path}")
        lines.append("")

        if ep.summary:
            lines.append(ep.summary)
            lines.append("")

        if ep.description:
            lines.append(ep.description)
            lines.append("")

        # Parameters
        if ep.parameters:
            lines.append("**Parameters:**")
            lines.append("")
            for param in ep.parameters:
                lines.append(self._format_param(param))
            lines.append("")

        # Responses
        if ep.responses:
            lines.append("**Responses:**")
            lines.append("")
            for status, desc in ep.responses.items():
                lines.append(f"- `{status}`: {desc}")
            lines.append("")

        return lines

    def _format_param(self, param: Parameter) -> str:
        """Format a parameter for display."""
        parts = [f"- `{param.name}`"]

        if param.type:
            parts.append(f"({param.type})")

        if not param.required:
            parts.append("*(optional)*")

        if param.default:
            parts.append(f"Default: `{param.default}`")

        if param.description:
            parts.append(f"- {param.description}")

        return " ".join(parts)
