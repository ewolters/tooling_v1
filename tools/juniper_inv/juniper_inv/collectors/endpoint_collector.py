"""
Endpoint collector - extracts API endpoints from web frameworks.

Supports:
- FastAPI
- Flask
- Django (urls.py patterns)
"""

from pathlib import Path
from typing import Optional
import ast
import re

from ..models import EndpointInfo, EndpointMethod, Location
from .base import BaseCollector


# Decorator to method mapping
FASTAPI_DECORATORS = {
    "get": EndpointMethod.GET,
    "post": EndpointMethod.POST,
    "put": EndpointMethod.PUT,
    "patch": EndpointMethod.PATCH,
    "delete": EndpointMethod.DELETE,
    "head": EndpointMethod.HEAD,
    "options": EndpointMethod.OPTIONS,
    "api_route": EndpointMethod.ANY,
}

FLASK_DECORATORS = {
    "route": EndpointMethod.ANY,
    "get": EndpointMethod.GET,
    "post": EndpointMethod.POST,
    "put": EndpointMethod.PUT,
    "patch": EndpointMethod.PATCH,
    "delete": EndpointMethod.DELETE,
}


class EndpointCollector(BaseCollector):
    """Collects API endpoint definitions from web framework code."""

    def collect(self) -> list[EndpointInfo]:
        """Collect all endpoint definitions."""
        endpoints = []

        for path in self.iter_files(extensions=[".py"]):
            try:
                content = path.read_text(encoding="utf-8", errors="ignore")

                # Try FastAPI/Flask decorators
                file_endpoints = self._extract_decorator_endpoints(content, path)
                endpoints.extend(file_endpoints)

                # Try Django URL patterns
                if "urls.py" in path.name or "urlpatterns" in content:
                    django_endpoints = self._extract_django_urls(content, path)
                    endpoints.extend(django_endpoints)

            except Exception:
                continue

        return endpoints

    def _extract_decorator_endpoints(self, content: str, path: Path) -> list[EndpointInfo]:
        """Extract endpoints defined via decorators (FastAPI, Flask)."""
        try:
            tree = ast.parse(content)
        except SyntaxError:
            return []

        endpoints = []

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                endpoint = self._process_function(node, path)
                if endpoint:
                    endpoints.append(endpoint)

        return endpoints

    def _process_function(
        self, node: ast.FunctionDef | ast.AsyncFunctionDef, path: Path
    ) -> Optional[EndpointInfo]:
        """Process a function to see if it's an endpoint."""
        for decorator in node.decorator_list:
            endpoint = self._check_decorator(decorator, node, path)
            if endpoint:
                return endpoint
        return None

    def _check_decorator(
        self,
        decorator: ast.AST,
        func: ast.FunctionDef | ast.AsyncFunctionDef,
        path: Path,
    ) -> Optional[EndpointInfo]:
        """Check if a decorator defines an endpoint."""
        if isinstance(decorator, ast.Call):
            # @app.get("/path") or @router.get("/path")
            if isinstance(decorator.func, ast.Attribute):
                method_name = decorator.func.attr.lower()

                # Check FastAPI
                if method_name in FASTAPI_DECORATORS:
                    return self._create_endpoint(
                        decorator, func, path, FASTAPI_DECORATORS[method_name], "fastapi"
                    )

                # Check Flask
                if method_name in FLASK_DECORATORS:
                    return self._create_endpoint(
                        decorator, func, path, FLASK_DECORATORS[method_name], "flask"
                    )

            # @app.route("/path", methods=["GET"])
            if isinstance(decorator.func, ast.Attribute) and decorator.func.attr == "route":
                methods = self._extract_flask_methods(decorator)
                if methods:
                    # Create endpoint for each method
                    return self._create_endpoint(
                        decorator, func, path, methods[0], "flask"
                    )

        return None

    def _create_endpoint(
        self,
        decorator: ast.Call,
        func: ast.FunctionDef | ast.AsyncFunctionDef,
        path: Path,
        method: EndpointMethod,
        framework: str,
    ) -> EndpointInfo:
        """Create an EndpointInfo from a decorator."""
        # Extract path from first argument
        endpoint_path = "/"
        if decorator.args and isinstance(decorator.args[0], ast.Constant):
            endpoint_path = decorator.args[0].value

        # Extract parameters from function signature
        params = []
        query_params = []
        for arg in func.args.args:
            if arg.arg not in ("self", "cls", "request", "db", "session"):
                # If it's in the path, it's a path param
                if f"{{{arg.arg}}}" in endpoint_path or f":{arg.arg}" in endpoint_path:
                    params.append(arg.arg)
                else:
                    query_params.append(arg.arg)

        # Extract response model if specified
        response_schema = None
        for keyword in decorator.keywords:
            if keyword.arg == "response_model" and isinstance(keyword.value, ast.Name):
                response_schema = keyword.value.id

        # Extract tags
        tags = []
        for keyword in decorator.keywords:
            if keyword.arg == "tags" and isinstance(keyword.value, ast.List):
                for elt in keyword.value.elts:
                    if isinstance(elt, ast.Constant):
                        tags.append(elt.value)

        # Get all decorator names
        decorators = []
        for dec in func.decorator_list:
            if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute):
                decorators.append(dec.func.attr)
            elif isinstance(dec, ast.Attribute):
                decorators.append(dec.attr)
            elif isinstance(dec, ast.Name):
                decorators.append(dec.id)

        return EndpointInfo(
            path=endpoint_path,
            method=method,
            location=Location(self.relative_path(path), func.lineno, func.col_offset),
            function_name=func.name,
            parameters=params,
            query_params=query_params,
            response_schema=response_schema,
            decorators=decorators,
            is_async=isinstance(func, ast.AsyncFunctionDef),
            docstring=ast.get_docstring(func),
            tags=tags,
        )

    def _extract_flask_methods(self, decorator: ast.Call) -> list[EndpointMethod]:
        """Extract HTTP methods from Flask's @app.route(methods=[...])."""
        for keyword in decorator.keywords:
            if keyword.arg == "methods" and isinstance(keyword.value, ast.List):
                methods = []
                for elt in keyword.value.elts:
                    if isinstance(elt, ast.Constant):
                        method_str = elt.value.upper()
                        try:
                            methods.append(EndpointMethod(method_str))
                        except ValueError:
                            pass
                return methods
        return [EndpointMethod.GET]  # Flask default

    def _extract_django_urls(self, content: str, path: Path) -> list[EndpointInfo]:
        """Extract endpoints from Django URL patterns."""
        endpoints = []

        # Pattern to match url patterns
        # path('endpoint/', views.view_func, name='name')
        # re_path(r'^endpoint/$', views.view_func, name='name')
        pattern = r"(?:path|re_path)\s*\(\s*['\"]([^'\"]+)['\"].*?(?:views\.)?(\w+)"

        for match in re.finditer(pattern, content):
            url_path = match.group(1)
            view_name = match.group(2)

            # Try to find the line number
            line_num = content[:match.start()].count("\n") + 1

            endpoints.append(
                EndpointInfo(
                    path="/" + url_path.lstrip("^").rstrip("$"),
                    method=EndpointMethod.ANY,  # Django views can handle any method
                    location=Location(self.relative_path(path), line_num),
                    function_name=view_name,
                    decorators=["django_url"],
                )
            )

        return endpoints
