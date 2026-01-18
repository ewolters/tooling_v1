"""
API documentation extractor.
"""

import ast
import re
from pathlib import Path
from typing import Optional

from ..models import APIEndpoint, Parameter


class APIExtractor:
    """Extracts API documentation from FastAPI/Flask apps."""

    def __init__(self, root_path: Path):
        self.root_path = root_path.resolve()

    def extract_api(self, file_path: Path) -> list[APIEndpoint]:
        """Extract API endpoints from a file."""
        try:
            content = file_path.read_text(encoding="utf-8")
            tree = ast.parse(content, filename=str(file_path))
        except (SyntaxError, UnicodeDecodeError):
            return []

        endpoints = []

        # Find route-decorated functions
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                endpoint = self._extract_endpoint(node)
                if endpoint:
                    endpoints.append(endpoint)

        return endpoints

    def _extract_endpoint(self, node) -> Optional[APIEndpoint]:
        """Extract endpoint documentation from a function."""
        # Check for route decorators
        route_info = None
        for dec in node.decorator_list:
            info = self._parse_route_decorator(dec)
            if info:
                route_info = info
                break

        if not route_info:
            return None

        docstring = ast.get_docstring(node)

        # Get summary from first line of docstring
        summary = None
        description = None
        if docstring:
            lines = docstring.strip().split("\n")
            summary = lines[0] if lines else None
            if len(lines) > 1:
                description = "\n".join(lines[1:]).strip()

        # Extract parameters
        parameters = self._extract_parameters(node)

        return APIEndpoint(
            path=route_info["path"],
            method=route_info["method"],
            summary=summary,
            description=description,
            parameters=parameters,
            tags=route_info.get("tags", []),
        )

    def _parse_route_decorator(self, dec) -> Optional[dict]:
        """Parse a route decorator."""
        if isinstance(dec, ast.Call):
            func = dec.func

            # @router.get("/path") or @app.route("/path")
            if isinstance(func, ast.Attribute):
                method = func.attr.upper()
                if method in ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"):
                    path = "/"
                    tags = []

                    # Get path from first argument
                    if dec.args:
                        if isinstance(dec.args[0], ast.Constant):
                            path = dec.args[0].value

                    # Get tags from keywords
                    for kw in dec.keywords:
                        if kw.arg == "tags":
                            if isinstance(kw.value, ast.List):
                                tags = [
                                    e.value for e in kw.value.elts
                                    if isinstance(e, ast.Constant)
                                ]

                    return {"path": path, "method": method, "tags": tags}

                # @router.route("/path", methods=["GET"])
                elif method == "ROUTE":
                    path = "/"
                    methods = ["GET"]

                    if dec.args:
                        if isinstance(dec.args[0], ast.Constant):
                            path = dec.args[0].value

                    for kw in dec.keywords:
                        if kw.arg == "methods":
                            if isinstance(kw.value, ast.List):
                                methods = [
                                    e.value for e in kw.value.elts
                                    if isinstance(e, ast.Constant)
                                ]

                    return {"path": path, "method": methods[0] if methods else "GET", "tags": []}

        return None

    def _extract_parameters(self, node) -> list[Parameter]:
        """Extract API parameters from function arguments."""
        parameters = []
        args = node.args

        for arg in args.args:
            if arg.arg in ("self", "cls", "request", "db"):
                continue

            param = self._parse_api_param(node, arg)
            if param:
                parameters.append(param)

        return parameters

    def _parse_api_param(self, func_node, arg_node: ast.arg) -> Optional[Parameter]:
        """Parse an API parameter."""
        name = arg_node.arg
        param_type = None
        default = None
        description = None
        required = True
        source = "query"

        # Check annotation
        if arg_node.annotation:
            param_type = ast.unparse(arg_node.annotation)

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

                # Check for Query(), Path(), Body() etc.
                if isinstance(default_node, ast.Call):
                    call_info = self._parse_fastapi_call(default_node)
                    if call_info:
                        default = call_info.get("default")
                        description = call_info.get("description")
                        required = call_info.get("required", True)
                        source = call_info.get("source", "query")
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

    def _parse_fastapi_call(self, node: ast.Call) -> Optional[dict]:
        """Parse FastAPI Query, Path, Body calls."""
        func = node.func

        source = None
        if isinstance(func, ast.Name):
            if func.id == "Query":
                source = "query"
            elif func.id == "Path":
                source = "path"
            elif func.id == "Body":
                source = "body"
            elif func.id == "Header":
                source = "header"
            elif func.id == "Depends":
                return None  # Skip dependencies

        if not source:
            return None

        result = {"source": source}

        # Parse args
        for i, arg in enumerate(node.args):
            if i == 0:
                if isinstance(arg, ast.Constant) and arg.value == ...:
                    result["required"] = True
                else:
                    result["default"] = ast.unparse(arg)
                    result["required"] = False

        # Parse keywords
        for kw in node.keywords:
            if kw.arg == "description":
                if isinstance(kw.value, ast.Constant):
                    result["description"] = kw.value.value
            elif kw.arg == "default":
                result["default"] = ast.unparse(kw.value)
                result["required"] = False

        return result
