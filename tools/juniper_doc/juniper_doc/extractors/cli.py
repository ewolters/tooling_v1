"""
CLI documentation extractor.
"""

import ast
import re
from pathlib import Path
from typing import Optional

from ..models import CLICommand, Parameter


class CLIExtractor:
    """Extracts CLI documentation from Typer/Click apps."""

    def __init__(self, root_path: Path):
        self.root_path = root_path.resolve()

    def extract_cli(self, file_path: Path) -> list[CLICommand]:
        """Extract CLI commands from a file."""
        try:
            content = file_path.read_text(encoding="utf-8")
            tree = ast.parse(content, filename=str(file_path))
        except (SyntaxError, UnicodeDecodeError):
            return []

        commands = []

        # Find the main app
        app_name = self._find_app_variable(tree)

        # Find command functions
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                command = self._extract_command(node)
                if command:
                    commands.append(command)

        return commands

    def _find_app_variable(self, tree: ast.Module) -> Optional[str]:
        """Find the Typer/Click app variable name."""
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        if isinstance(node.value, ast.Call):
                            func = node.value.func
                            # Check for typer.Typer() or click.Group()
                            if isinstance(func, ast.Attribute):
                                if func.attr in ("Typer", "Group", "group"):
                                    return target.id
                            elif isinstance(func, ast.Name):
                                if func.id in ("Typer", "create_app"):
                                    return target.id
        return None

    def _extract_command(self, node) -> Optional[CLICommand]:
        """Extract command documentation from a function."""
        # Check for @app.command() or @click.command() decorators
        is_command = False
        for dec in node.decorator_list:
            if isinstance(dec, ast.Call):
                if isinstance(dec.func, ast.Attribute):
                    if dec.func.attr in ("command", "callback"):
                        is_command = True
            elif isinstance(dec, ast.Attribute):
                if dec.attr in ("command", "callback"):
                    is_command = True

        if not is_command:
            return None

        name = node.name
        docstring = ast.get_docstring(node)

        # Extract help text from docstring
        help_text = None
        if docstring:
            # First line is usually the summary
            lines = docstring.strip().split("\n")
            help_text = lines[0] if lines else None

        # Extract arguments and options
        arguments = []
        options = []

        for arg in node.args.args:
            if arg.arg in ("self", "cls"):
                continue

            param = self._extract_typer_param(node, arg)
            if param:
                if param.name.startswith("-"):
                    options.append(param)
                else:
                    arguments.append(param)

        # Extract examples from docstring
        examples = []
        if docstring:
            examples = self._extract_examples(docstring)

        return CLICommand(
            name=name.replace("_", "-"),
            help=help_text,
            arguments=arguments,
            options=options,
            examples=examples,
        )

    def _extract_typer_param(self, func_node, arg_node: ast.arg) -> Optional[Parameter]:
        """Extract parameter info from Typer annotations."""
        name = arg_node.arg
        param_type = None
        default = None
        description = None
        required = True

        # Check for annotation
        if arg_node.annotation:
            ann = arg_node.annotation

            # Handle typer.Option or typer.Argument
            if isinstance(ann, ast.Subscript):
                # Annotated[type, typer.Option(...)]
                if isinstance(ann.value, ast.Name) and ann.value.id == "Annotated":
                    if isinstance(ann.slice, ast.Tuple):
                        elements = ann.slice.elts
                        if elements:
                            param_type = ast.unparse(elements[0])
                            for elem in elements[1:]:
                                if isinstance(elem, ast.Call):
                                    call_info = self._parse_typer_call(elem)
                                    if call_info:
                                        default = call_info.get("default")
                                        description = call_info.get("help")
                                        required = call_info.get("required", True)
            else:
                param_type = ast.unparse(ann)

        # Check defaults
        args = func_node.args
        defaults = args.defaults
        num_defaults = len(defaults)
        num_args = len(args.args)

        arg_idx = None
        for i, a in enumerate(args.args):
            if a.arg == name:
                arg_idx = i
                break

        if arg_idx is not None:
            default_idx = arg_idx - (num_args - num_defaults)
            if default_idx >= 0:
                default_node = defaults[default_idx]

                # Check for typer.Option() or typer.Argument()
                if isinstance(default_node, ast.Call):
                    call_info = self._parse_typer_call(default_node)
                    if call_info:
                        default = call_info.get("default")
                        description = call_info.get("help")
                        required = call_info.get("required", True)
                        if call_info.get("is_option"):
                            name = f"--{name.replace('_', '-')}"
                else:
                    default = ast.unparse(default_node)
                    required = False

        return Parameter(
            name=name,
            type=param_type,
            default=default,
            description=description,
            required=required,
        )

    def _parse_typer_call(self, node: ast.Call) -> Optional[dict]:
        """Parse a typer.Option or typer.Argument call."""
        func = node.func

        is_option = False
        is_argument = False

        if isinstance(func, ast.Attribute):
            if func.attr == "Option":
                is_option = True
            elif func.attr == "Argument":
                is_argument = True
        elif isinstance(func, ast.Name):
            if func.id == "Option":
                is_option = True
            elif func.id == "Argument":
                is_argument = True

        if not (is_option or is_argument):
            return None

        result = {"is_option": is_option}

        # Parse positional args
        for i, arg in enumerate(node.args):
            if i == 0:
                if isinstance(arg, ast.Constant) and arg.value == ...:
                    result["required"] = True
                else:
                    result["default"] = ast.unparse(arg)
                    result["required"] = False

        # Parse keyword args
        for kw in node.keywords:
            if kw.arg == "help":
                if isinstance(kw.value, ast.Constant):
                    result["help"] = kw.value.value
            elif kw.arg == "default":
                result["default"] = ast.unparse(kw.value)
                result["required"] = False

        return result

    def _extract_examples(self, docstring: str) -> list[str]:
        """Extract examples from docstring."""
        examples = []
        in_examples = False

        for line in docstring.split("\n"):
            stripped = line.strip()
            if stripped.lower().startswith("example"):
                in_examples = True
            elif in_examples:
                if stripped.startswith("$") or stripped.startswith(">"):
                    examples.append(stripped)
                elif stripped and not stripped.endswith(":"):
                    examples.append(stripped)
                elif not stripped:
                    in_examples = False

        return examples
