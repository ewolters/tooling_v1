"""
Base generator class.
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Optional

from jinja2 import Environment, FileSystemLoader, BaseLoader, TemplateNotFound

from ..models import GeneratorSpec, GeneratorResult, ProjectContext, Template, TemplateType
from ..templates import TEMPLATE_DIR


class StringLoader(BaseLoader):
    """Load templates from strings."""

    def __init__(self, templates: dict[str, str]):
        self.templates = templates

    def get_source(self, environment: Environment, template: str) -> tuple[str, str, callable]:
        if template in self.templates:
            source = self.templates[template]
            return source, template, lambda: True
        raise TemplateNotFound(template)


class BaseGenerator(ABC):
    """Base class for code generators."""

    template_type: TemplateType
    template_name: str
    default_extension: str = ".py"

    def __init__(self, project_context: Optional[ProjectContext] = None):
        self.project_context = project_context

        # Setup Jinja2 environment
        self.env = Environment(
            loader=FileSystemLoader(TEMPLATE_DIR),
            trim_blocks=True,
            lstrip_blocks=True,
            keep_trailing_newline=True,
        )

        # Add custom filters
        self.env.filters["snake_case"] = self._to_snake_case
        self.env.filters["pascal_case"] = self._to_pascal_case
        self.env.filters["camel_case"] = self._to_camel_case
        self.env.filters["kebab_case"] = self._to_kebab_case

    @abstractmethod
    def get_default_template(self) -> str:
        """Return the default template content."""
        pass

    def generate(self, spec: GeneratorSpec, dry_run: bool = False) -> GeneratorResult:
        """Generate code from specification."""
        result = GeneratorResult(specs=[spec], dry_run=dry_run)

        try:
            # Build context
            context = self._build_context(spec)

            # Get template
            if spec.custom_template:
                template_content = spec.custom_template.read_text(encoding="utf-8")
            else:
                template_content = self.get_default_template()

            # Create template from string
            template = self.env.from_string(template_content)

            # Render
            output = template.render(**context)

            # Write or preview
            if dry_run:
                result.generated_files.append(spec.output_path)
            else:
                spec.output_path.parent.mkdir(parents=True, exist_ok=True)
                spec.output_path.write_text(output, encoding="utf-8")
                result.generated_files.append(spec.output_path)

        except Exception as e:
            result.errors.append(f"Failed to generate {spec.name}: {e}")

        return result

    def _build_context(self, spec: GeneratorSpec) -> dict[str, Any]:
        """Build template context from spec."""
        context = {
            "name": spec.name,
            "name_snake": self._to_snake_case(spec.name),
            "name_pascal": self._to_pascal_case(spec.name),
            "name_camel": self._to_camel_case(spec.name),
            "name_kebab": self._to_kebab_case(spec.name),
            "fields": spec.fields,
            "parameters": spec.parameters,
            **spec.context,
        }

        if self.project_context:
            context["project"] = self.project_context.to_dict()

        return context

    def preview(self, spec: GeneratorSpec) -> str:
        """Preview what would be generated."""
        context = self._build_context(spec)

        if spec.custom_template:
            template_content = spec.custom_template.read_text(encoding="utf-8")
        else:
            template_content = self.get_default_template()

        template = self.env.from_string(template_content)
        return template.render(**context)

    @staticmethod
    def _to_snake_case(name: str) -> str:
        """Convert to snake_case."""
        import re
        name = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name)
        name = re.sub(r"([a-z\d])([A-Z])", r"\1_\2", name)
        return name.replace("-", "_").lower()

    @staticmethod
    def _to_pascal_case(name: str) -> str:
        """Convert to PascalCase."""
        return "".join(word.capitalize() for word in name.replace("-", "_").split("_"))

    @staticmethod
    def _to_camel_case(name: str) -> str:
        """Convert to camelCase."""
        pascal = BaseGenerator._to_pascal_case(name)
        return pascal[0].lower() + pascal[1:] if pascal else ""

    @staticmethod
    def _to_kebab_case(name: str) -> str:
        """Convert to kebab-case."""
        return BaseGenerator._to_snake_case(name).replace("_", "-")

    def get_template_info(self) -> Template:
        """Get information about this generator's template."""
        template_content = self.get_default_template()

        # Extract variables from template
        import re
        variables = list(set(re.findall(r"\{\{\s*(\w+)", template_content)))

        return Template(
            name=self.template_name,
            template_type=self.template_type,
            path=TEMPLATE_DIR / f"{self.template_name}.j2",
            description=self.__doc__,
            variables=variables,
        )
