"""
CLI for Juniper Gen - code generation from templates.

Commands:
- model: Generate a data model
- cli: Generate a CLI command
- api: Generate API endpoints
- test: Generate test file
- tool: Generate a complete Juniper tool
- templates: List available templates
"""

from pathlib import Path
from typing import Optional
import json

import typer
from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax

from juniperware.cli import create_app, print_success, print_error, print_warning, print_info, print_table

from .models import (
    GeneratorSpec,
    TemplateType,
    FieldSpec,
    ParameterSpec,
    ProjectContext,
)
from .generators import (
    ModelGenerator,
    CLICommandGenerator,
    APIEndpointGenerator,
    TestGenerator,
    ToolGenerator,
)

app = create_app("juniper-gen", help="Code generation from templates - scaffold, don't architect")
console = Console()


def parse_fields(fields_str: Optional[str]) -> list[FieldSpec]:
    """Parse fields from string format: name:type,name:type?,..."""
    if not fields_str:
        return []

    fields = []
    for field in fields_str.split(","):
        field = field.strip()
        if not field:
            continue

        required = True
        if field.endswith("?"):
            required = False
            field = field[:-1]

        if ":" in field:
            name, type_ = field.split(":", 1)
        else:
            name = field
            type_ = "str"

        fields.append(FieldSpec(name=name.strip(), type=type_.strip(), required=required))

    return fields


def parse_params(params_str: Optional[str]) -> list[ParameterSpec]:
    """Parse parameters from string format: name:type,name:type?,..."""
    if not params_str:
        return []

    params = []
    for param in params_str.split(","):
        param = param.strip()
        if not param:
            continue

        required = True
        source = "query"

        if param.startswith("@"):
            source = "argument"
            param = param[1:]

        if param.endswith("?"):
            required = False
            param = param[:-1]

        if ":" in param:
            name, type_ = param.split(":", 1)
        else:
            name = param
            type_ = "str"

        params.append(ParameterSpec(
            name=name.strip(),
            type=type_.strip(),
            required=required,
            source=source,
        ))

    return params


@app.callback()
def main(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show verbose output"),
) -> None:
    """Juniper Gen - Code generation from templates."""
    pass


@app.command()
def model(
    name: str = typer.Argument(..., help="Name of the model"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output file path"),
    fields: Optional[str] = typer.Option(None, "--fields", "-f", help="Fields: name:type,name:type?,..."),
    use_pydantic: bool = typer.Option(False, "--pydantic", help="Generate Pydantic model"),
    use_sqlalchemy: bool = typer.Option(False, "--sqlalchemy", help="Generate SQLAlchemy model"),
    description: Optional[str] = typer.Option(None, "--description", "-d", help="Model description"),
    dry_run: bool = typer.Option(False, "--dry-run", "-n", help="Preview without writing"),
) -> None:
    """Generate a data model (dataclass, Pydantic, or SQLAlchemy).

    Examples:
        juniper-gen model User --fields "id:int,name:str,email:str,active:bool?"
        juniper-gen model User --pydantic --fields "id:int,name:str"
        juniper-gen model User --sqlalchemy --fields "id:int,name:str,created_at:datetime"
    """
    parsed_fields = parse_fields(fields)

    # Default output path
    if output is None:
        output = Path(f"{name.lower()}.py")

    spec = GeneratorSpec(
        name=name,
        template_type=TemplateType.MODEL,
        output_path=output,
        fields=parsed_fields,
        context={
            "use_pydantic": use_pydantic,
            "use_sqlalchemy": use_sqlalchemy,
            "description": description,
        },
    )

    generator = ModelGenerator()

    if dry_run:
        preview = generator.preview(spec)
        console.print(Panel(Syntax(preview, "python", theme="monokai"), title=f"Preview: {output}"))
        return

    result = generator.generate(spec)

    if result.success:
        print_success(f"Generated: {output}")
    else:
        for error in result.errors:
            print_error(error)
        raise typer.Exit(1)


@app.command("cli")
def cli_command(
    name: str = typer.Argument(..., help="Name of the command"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output file path"),
    params: Optional[str] = typer.Option(None, "--params", "-p", help="Parameters: @name:type (arg) or name:type (opt)"),
    description: Optional[str] = typer.Option(None, "--description", "-d", help="Command description"),
    standalone: bool = typer.Option(False, "--standalone", "-s", help="Create standalone app"),
    dry_run: bool = typer.Option(False, "--dry-run", "-n", help="Preview without writing"),
) -> None:
    """Generate a CLI command using Typer.

    Examples:
        juniper-gen cli process --params "@path:Path,verbose:bool?"
        juniper-gen cli scan --standalone --params "@target:str,output:Path?"
    """
    parsed_params = parse_params(params)

    if output is None:
        output = Path(f"{name.lower()}_cmd.py")

    spec = GeneratorSpec(
        name=name,
        template_type=TemplateType.CLI_COMMAND,
        output_path=output,
        parameters=parsed_params,
        context={
            "standalone": standalone,
            "description": description,
        },
    )

    generator = CLICommandGenerator()

    if dry_run:
        preview = generator.preview(spec)
        console.print(Panel(Syntax(preview, "python", theme="monokai"), title=f"Preview: {output}"))
        return

    result = generator.generate(spec)

    if result.success:
        print_success(f"Generated: {output}")
    else:
        for error in result.errors:
            print_error(error)
        raise typer.Exit(1)


@app.command()
def api(
    name: str = typer.Argument(..., help="Name of the resource"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output file path"),
    fields: Optional[str] = typer.Option(None, "--fields", "-f", help="Model fields: name:type,..."),
    use_db: bool = typer.Option(False, "--db", help="Include database session dependency"),
    id_type: str = typer.Option("int", "--id-type", help="Type for ID field"),
    dry_run: bool = typer.Option(False, "--dry-run", "-n", help="Preview without writing"),
) -> None:
    """Generate FastAPI CRUD endpoints.

    Examples:
        juniper-gen api User --fields "name:str,email:str,active:bool?"
        juniper-gen api Product --db --fields "name:str,price:float,stock:int"
    """
    parsed_fields = parse_fields(fields)

    if output is None:
        output = Path(f"{name.lower()}_routes.py")

    spec = GeneratorSpec(
        name=name,
        template_type=TemplateType.API_ENDPOINT,
        output_path=output,
        fields=parsed_fields,
        context={
            "use_db": use_db,
            "id_type": id_type,
            "has_timestamps": any(f.name in ["created_at", "updated_at"] for f in parsed_fields),
        },
    )

    generator = APIEndpointGenerator()

    if dry_run:
        preview = generator.preview(spec)
        console.print(Panel(Syntax(preview, "python", theme="monokai"), title=f"Preview: {output}"))
        return

    result = generator.generate(spec)

    if result.success:
        print_success(f"Generated: {output}")
    else:
        for error in result.errors:
            print_error(error)
        raise typer.Exit(1)


@app.command()
def test(
    name: str = typer.Argument(..., help="Name of the thing to test"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output file path"),
    test_type: str = typer.Option("unit", "--type", "-t", help="Test type: unit, api, cli"),
    module_path: Optional[str] = typer.Option(None, "--module", "-m", help="Module import path"),
    fields: Optional[str] = typer.Option(None, "--fields", "-f", help="Fields for fixtures"),
    dry_run: bool = typer.Option(False, "--dry-run", "-n", help="Preview without writing"),
) -> None:
    """Generate pytest test file.

    Examples:
        juniper-gen test User --module myapp.models
        juniper-gen test UserAPI --type api --fields "name:str,email:str"
        juniper-gen test process --type cli
    """
    parsed_fields = parse_fields(fields)

    if output is None:
        output = Path(f"test_{name.lower()}.py")

    spec = GeneratorSpec(
        name=name,
        template_type=TemplateType.TEST,
        output_path=output,
        fields=parsed_fields,
        context={
            "test_type": test_type,
            "module_path": module_path,
            "has_to_dict": True,
            "has_fixtures": len(parsed_fields) > 0,
        },
    )

    generator = TestGenerator()

    if dry_run:
        preview = generator.preview(spec)
        console.print(Panel(Syntax(preview, "python", theme="monokai"), title=f"Preview: {output}"))
        return

    result = generator.generate(spec)

    if result.success:
        print_success(f"Generated: {output}")
    else:
        for error in result.errors:
            print_error(error)
        raise typer.Exit(1)


@app.command()
def tool(
    name: str = typer.Argument(..., help="Name of the tool (e.g., juniper-foo)"),
    output_dir: Path = typer.Option(".", "--output", "-o", help="Output directory"),
    description: Optional[str] = typer.Option(None, "--description", "-d", help="Tool description"),
    dry_run: bool = typer.Option(False, "--dry-run", "-n", help="Preview structure"),
) -> None:
    """Generate a complete Juniper tool scaffold.

    Examples:
        juniper-gen tool juniper-foo --description "Does foo things"
        juniper-gen tool juniper-bar -o ./tools
    """
    # Normalize name
    tool_name = name.lower().replace("_", "-")
    if not tool_name.startswith("juniper-"):
        tool_name = f"juniper-{tool_name}"

    package_name = tool_name.replace("-", "_")
    pascal_name = "".join(word.capitalize() for word in tool_name.split("-"))

    tool_dir = output_dir / package_name
    package_dir = tool_dir / package_name

    if dry_run:
        console.print(Panel(f"""
Tool: {tool_name}
Package: {package_name}

Files to create:
  {tool_dir}/
    pyproject.toml
    README.md
    {package_name}/
      __init__.py
      cli.py
      models.py
""".strip(), title="Preview: Tool Structure"))
        return

    # Create directories
    package_dir.mkdir(parents=True, exist_ok=True)

    # Create context
    context = {
        "name": tool_name,
        "name_snake": package_name,
        "name_pascal": pascal_name,
        "name_kebab": tool_name,
        "description": description or f"{pascal_name} - A Juniperware tool",
        "dependencies": [],
    }

    generator = ToolGenerator()

    # Generate __init__.py
    spec = GeneratorSpec(
        name=tool_name,
        template_type=TemplateType.TOOL,
        output_path=package_dir / "__init__.py",
        context=context,
    )
    generator.generate(spec)

    # Generate cli.py
    cli_template = generator.get_cli_template()
    cli_content = generator.env.from_string(cli_template).render(**context)
    (package_dir / "cli.py").write_text(cli_content, encoding="utf-8")

    # Generate models.py
    models_content = f'''"""
Models for {pascal_name}.
"""

from dataclasses import dataclass, field
from typing import Optional
import json


@dataclass
class {pascal_name}Result:
    """Result of {package_name} operation."""
    success: bool = True
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {{
            "success": self.success,
            "errors": self.errors,
        }}

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)
'''
    (package_dir / "models.py").write_text(models_content, encoding="utf-8")

    # Generate pyproject.toml
    pyproject_template = generator.get_pyproject_template()
    pyproject_content = generator.env.from_string(pyproject_template).render(**context)
    (tool_dir / "pyproject.toml").write_text(pyproject_content, encoding="utf-8")

    # Generate README.md
    readme_template = generator.get_readme_template()
    readme_content = generator.env.from_string(readme_template).render(**context)
    (tool_dir / "README.md").write_text(readme_content, encoding="utf-8")

    print_success(f"Generated tool: {tool_dir}")
    print_info(f"  cd {tool_dir}")
    print_info("  pip install -e .")


@app.command()
def templates() -> None:
    """List available templates."""
    generators = [
        ModelGenerator(),
        CLICommandGenerator(),
        APIEndpointGenerator(),
        TestGenerator(),
        ToolGenerator(),
    ]

    data = []
    for gen in generators:
        info = gen.get_template_info()
        data.append({
            "Type": info.template_type.value,
            "Name": info.name,
            "Variables": ", ".join(info.variables[:5]) + ("..." if len(info.variables) > 5 else ""),
        })

    print_table(data, title="Available Templates")


@app.command()
def from_spec(
    spec_file: Path = typer.Argument(..., help="Path to JSON spec file"),
    output_dir: Path = typer.Option(".", "--output", "-o", help="Output directory"),
    dry_run: bool = typer.Option(False, "--dry-run", "-n", help="Preview without writing"),
) -> None:
    """Generate from a JSON specification file.

    Example spec.json:
    {
        "name": "User",
        "template_type": "model",
        "fields": [
            {"name": "id", "type": "int", "required": true},
            {"name": "name", "type": "str", "required": true}
        ]
    }
    """
    if not spec_file.exists():
        print_error(f"Spec file not found: {spec_file}")
        raise typer.Exit(1)

    try:
        data = json.loads(spec_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print_error(f"Invalid JSON: {e}")
        raise typer.Exit(1)

    # Handle single spec or list
    specs = data if isinstance(data, list) else [data]

    for spec_data in specs:
        template_type = TemplateType(spec_data.get("template_type", "model"))

        # Get output path
        output_path = spec_data.get("output_path")
        if not output_path:
            name = spec_data["name"].lower()
            output_path = f"{name}.py"
        output_path = output_dir / output_path

        spec = GeneratorSpec(
            name=spec_data["name"],
            template_type=template_type,
            output_path=output_path,
            fields=[FieldSpec.from_dict(f) for f in spec_data.get("fields", [])],
            parameters=[ParameterSpec.from_dict(p) for p in spec_data.get("parameters", [])],
            context=spec_data.get("context", {}),
        )

        # Select generator
        generators = {
            TemplateType.MODEL: ModelGenerator,
            TemplateType.CLI_COMMAND: CLICommandGenerator,
            TemplateType.API_ENDPOINT: APIEndpointGenerator,
            TemplateType.TEST: TestGenerator,
            TemplateType.TOOL: ToolGenerator,
        }

        generator_cls = generators.get(template_type, ModelGenerator)
        generator = generator_cls()

        if dry_run:
            preview = generator.preview(spec)
            console.print(Panel(Syntax(preview, "python", theme="monokai"), title=f"Preview: {output_path}"))
        else:
            result = generator.generate(spec)
            if result.success:
                print_success(f"Generated: {output_path}")
            else:
                for error in result.errors:
                    print_error(error)


if __name__ == "__main__":
    app()
