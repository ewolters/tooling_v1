"""Built-in templates for code generation."""

from pathlib import Path

TEMPLATE_DIR = Path(__file__).parent


def get_template_path(name: str) -> Path:
    """Get path to a built-in template."""
    return TEMPLATE_DIR / name
