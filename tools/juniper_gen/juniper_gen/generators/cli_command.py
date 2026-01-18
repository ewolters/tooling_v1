"""
CLI command generator - generates Typer commands.
"""

from ..models import TemplateType
from .base import BaseGenerator


class CLICommandGenerator(BaseGenerator):
    """Generate CLI commands using Typer."""

    template_type = TemplateType.CLI_COMMAND
    template_name = "cli_command"

    def get_default_template(self) -> str:
        return '''"""
{{ name_pascal }} CLI command.
"""

from pathlib import Path
from typing import Optional

import typer

from juniperware.cli import create_app, print_success, print_error, print_warning, print_info, print_table


{% if standalone %}
app = create_app("{{ name_kebab }}", help="{{ description | default(name_pascal + ' command.') }}")
{% else %}
# Add to existing app:
# from .{{ name_snake }} import {{ name_snake }}_cmd
# app.add_typer({{ name_snake }}_cmd, name="{{ name_kebab }}")

{{ name_snake }}_cmd = typer.Typer(help="{{ description | default(name_pascal + ' commands.') }}")
{% endif %}


{% if standalone %}
@app.callback()
def main(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show verbose output"),
) -> None:
    """{{ description | default(name_pascal + " - A Juniperware tool.") }}"""
    pass


@app.command()
{% else %}
@{{ name_snake }}_cmd.command()
{% endif %}
def run(
    {% for p in parameters %}
    {% if p.source == "argument" %}
    {{ p.name }}: {{ p.type }} = typer.Argument({% if not p.required %}{{ p.default | default("None") }}{% else %}...{% endif %}, help="{{ p.description | default(p.name) }}"),
    {% else %}
    {{ p.name }}: {{ p.type }} = typer.Option({{ p.default | default("None") if not p.required else '...' }}, "--{{ p.name | replace('_', '-') }}", help="{{ p.description | default(p.name) }}"),
    {% endif %}
    {% endfor %}
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output file"),
) -> None:
    """{{ command_description | default("Run the " + name_snake + " command.") }}"""
    print_info("Running {{ name_snake }}...")

    # TODO: Implement {{ name_snake }} logic
    {% for p in parameters %}
    {% if p.source == "argument" %}
    print_info(f"  {{ p.name }}: { {{ p.name }} }")
    {% endif %}
    {% endfor %}

    print_success("{{ name_pascal }} complete!")


{% if standalone %}
@app.command()
def version() -> None:
    """Show version."""
    print_info("{{ name_kebab }} v0.1.0")


if __name__ == "__main__":
    app()
{% endif %}
'''
