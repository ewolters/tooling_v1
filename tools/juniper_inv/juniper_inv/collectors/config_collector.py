"""
Config collector - discovers and analyzes configuration files.
"""

from pathlib import Path
from typing import Optional
import re
import json

from ..models import ConfigInfo, ConfigFormat
from .base import BaseCollector


# Known config file patterns
CONFIG_PATTERNS = {
    "pyproject.toml": ConfigFormat.TOML,
    "setup.cfg": ConfigFormat.INI,
    "setup.py": ConfigFormat.PYTHON,
    "settings.py": ConfigFormat.PYTHON,
    "config.py": ConfigFormat.PYTHON,
    "config.yaml": ConfigFormat.YAML,
    "config.yml": ConfigFormat.YAML,
    "config.json": ConfigFormat.JSON,
    "config.toml": ConfigFormat.TOML,
    ".env": ConfigFormat.ENV,
    ".env.example": ConfigFormat.ENV,
    ".env.local": ConfigFormat.ENV,
    ".env.production": ConfigFormat.ENV,
    ".env.development": ConfigFormat.ENV,
    "requirements.txt": ConfigFormat.UNKNOWN,
    "requirements-dev.txt": ConfigFormat.UNKNOWN,
    "Pipfile": ConfigFormat.TOML,
    "poetry.lock": ConfigFormat.TOML,
    "tox.ini": ConfigFormat.INI,
    "pytest.ini": ConfigFormat.INI,
    ".flake8": ConfigFormat.INI,
    "mypy.ini": ConfigFormat.INI,
    ".pylintrc": ConfigFormat.INI,
    "ruff.toml": ConfigFormat.TOML,
    ".pre-commit-config.yaml": ConfigFormat.YAML,
    "docker-compose.yml": ConfigFormat.YAML,
    "docker-compose.yaml": ConfigFormat.YAML,
    "Dockerfile": ConfigFormat.UNKNOWN,
    ".dockerignore": ConfigFormat.UNKNOWN,
    ".gitignore": ConfigFormat.UNKNOWN,
    "Makefile": ConfigFormat.UNKNOWN,
    "package.json": ConfigFormat.JSON,
    "tsconfig.json": ConfigFormat.JSON,
}

# Patterns that suggest secrets
SECRET_PATTERNS = [
    r"password",
    r"secret",
    r"api_key",
    r"apikey",
    r"auth_token",
    r"access_token",
    r"private_key",
    r"credentials",
    r"db_pass",
    r"database_password",
    r"jwt_secret",
    r"encryption_key",
    r"signing_key",
    r"client_secret",
    r"aws_secret",
    r"stripe_key",
    r"sendgrid",
    r"twilio",
]


class ConfigCollector(BaseCollector):
    """Collects configuration file information."""

    def __init__(
        self,
        root: Path,
        exclude_patterns: Optional[list[str]] = None,
        include_patterns: Optional[list[str]] = None,
        detect_secrets: bool = True,
    ):
        """
        Initialize config collector.

        Args:
            root: Root directory
            exclude_patterns: Patterns to exclude
            include_patterns: Patterns to include
            detect_secrets: Whether to scan for potential secrets
        """
        super().__init__(root, exclude_patterns, include_patterns)
        self.detect_secrets = detect_secrets
        self._secret_pattern = re.compile(
            "|".join(SECRET_PATTERNS), re.IGNORECASE
        )

    def collect(self) -> list[ConfigInfo]:
        """Collect all configuration files."""
        configs = []

        for path in self.iter_files():
            config = self._check_config_file(path)
            if config:
                configs.append(config)

        return configs

    def _check_config_file(self, path: Path) -> Optional[ConfigInfo]:
        """Check if a file is a config file and analyze it."""
        # Check by name
        if path.name in CONFIG_PATTERNS:
            return self._analyze_config(path, CONFIG_PATTERNS[path.name])

        # Check by extension
        ext_formats = {
            ".yaml": ConfigFormat.YAML,
            ".yml": ConfigFormat.YAML,
            ".json": ConfigFormat.JSON,
            ".toml": ConfigFormat.TOML,
            ".ini": ConfigFormat.INI,
            ".cfg": ConfigFormat.INI,
            ".env": ConfigFormat.ENV,
        }

        if path.suffix in ext_formats:
            # Check if it looks like a config file
            if any(
                kw in path.name.lower()
                for kw in ["config", "settings", "conf", "env"]
            ):
                return self._analyze_config(path, ext_formats[path.suffix])

        # Check for settings.py pattern in Django
        if path.suffix == ".py" and "settings" in path.name.lower():
            return self._analyze_config(path, ConfigFormat.PYTHON)

        return None

    def _analyze_config(self, path: Path, format: ConfigFormat) -> ConfigInfo:
        """Analyze a configuration file."""
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
            stat = path.stat()
        except Exception:
            return ConfigInfo(
                path=self.relative_path(path),
                format=format,
            )

        keys = []
        secret_keys = []
        env_vars = []

        # Extract keys based on format
        if format == ConfigFormat.JSON:
            keys, secret_keys = self._extract_json_keys(content)
        elif format == ConfigFormat.YAML:
            keys, secret_keys = self._extract_yaml_keys(content)
        elif format == ConfigFormat.TOML:
            keys, secret_keys = self._extract_toml_keys(content)
        elif format == ConfigFormat.ENV:
            keys, secret_keys, env_vars = self._extract_env_keys(content)
        elif format == ConfigFormat.PYTHON:
            keys, secret_keys, env_vars = self._extract_python_keys(content)
        elif format == ConfigFormat.INI:
            keys, secret_keys = self._extract_ini_keys(content)

        return ConfigInfo(
            path=self.relative_path(path),
            format=format,
            keys=keys,
            has_secrets=bool(secret_keys),
            secret_keys=secret_keys if self.detect_secrets else [],
            env_vars=env_vars,
            size_bytes=stat.st_size,
        )

    def _is_secret_key(self, key: str) -> bool:
        """Check if a key name suggests it contains secrets."""
        return bool(self._secret_pattern.search(key))

    def _extract_json_keys(self, content: str) -> tuple[list[str], list[str]]:
        """Extract keys from JSON content."""
        keys = []
        secret_keys = []
        try:
            data = json.loads(content)
            self._collect_keys(data, "", keys, secret_keys)
        except json.JSONDecodeError:
            pass
        return keys, secret_keys

    def _collect_keys(
        self, data: any, prefix: str, keys: list[str], secret_keys: list[str]
    ) -> None:
        """Recursively collect keys from nested data."""
        if isinstance(data, dict):
            for key, value in data.items():
                full_key = f"{prefix}.{key}" if prefix else key
                keys.append(full_key)
                if self._is_secret_key(key):
                    secret_keys.append(full_key)
                self._collect_keys(value, full_key, keys, secret_keys)
        elif isinstance(data, list):
            for i, item in enumerate(data):
                self._collect_keys(item, f"{prefix}[{i}]", keys, secret_keys)

    def _extract_yaml_keys(self, content: str) -> tuple[list[str], list[str]]:
        """Extract keys from YAML content."""
        keys = []
        secret_keys = []
        try:
            import yaml

            data = yaml.safe_load(content)
            if data:
                self._collect_keys(data, "", keys, secret_keys)
        except Exception:
            # Fall back to regex
            for match in re.finditer(r"^(\s*)(\w+):", content, re.MULTILINE):
                key = match.group(2)
                keys.append(key)
                if self._is_secret_key(key):
                    secret_keys.append(key)
        return keys, secret_keys

    def _extract_toml_keys(self, content: str) -> tuple[list[str], list[str]]:
        """Extract keys from TOML content."""
        keys = []
        secret_keys = []
        try:
            import toml

            data = toml.loads(content)
            self._collect_keys(data, "", keys, secret_keys)
        except Exception:
            # Fall back to regex
            for match in re.finditer(r"^\[([^\]]+)\]|^(\w+)\s*=", content, re.MULTILINE):
                key = match.group(1) or match.group(2)
                if key:
                    keys.append(key)
                    if self._is_secret_key(key):
                        secret_keys.append(key)
        return keys, secret_keys

    def _extract_env_keys(self, content: str) -> tuple[list[str], list[str], list[str]]:
        """Extract keys from .env file."""
        keys = []
        secret_keys = []
        env_vars = []

        for line in content.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key = line.split("=", 1)[0].strip()
                keys.append(key)
                env_vars.append(key)
                if self._is_secret_key(key):
                    secret_keys.append(key)

        return keys, secret_keys, env_vars

    def _extract_python_keys(self, content: str) -> tuple[list[str], list[str], list[str]]:
        """Extract settings from Python config files."""
        keys = []
        secret_keys = []
        env_vars = []

        # Match UPPER_CASE = ... assignments (Django style)
        for match in re.finditer(r"^([A-Z][A-Z0-9_]+)\s*=", content, re.MULTILINE):
            key = match.group(1)
            keys.append(key)
            if self._is_secret_key(key):
                secret_keys.append(key)

        # Match os.environ.get() or os.getenv() calls
        for match in re.finditer(
            r"os\.(?:environ\.get|getenv)\s*\(\s*['\"]([^'\"]+)['\"]", content
        ):
            env_var = match.group(1)
            env_vars.append(env_var)

        return keys, secret_keys, env_vars

    def _extract_ini_keys(self, content: str) -> tuple[list[str], list[str]]:
        """Extract keys from INI file."""
        keys = []
        secret_keys = []
        current_section = ""

        for line in content.splitlines():
            line = line.strip()
            if not line or line.startswith(("#", ";")):
                continue

            # Section header
            if line.startswith("[") and line.endswith("]"):
                current_section = line[1:-1]
                keys.append(current_section)
            elif "=" in line:
                key = line.split("=", 1)[0].strip()
                full_key = f"{current_section}.{key}" if current_section else key
                keys.append(full_key)
                if self._is_secret_key(key):
                    secret_keys.append(full_key)

        return keys, secret_keys
