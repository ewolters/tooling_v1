"""
Statistics analyzer for inventories.
"""

from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from ..models import Inventory, Framework


@dataclass
class LanguageStats:
    """Statistics for a programming language."""
    files: int = 0
    lines: int = 0
    percentage: float = 0.0


@dataclass
class FrameworkStats:
    """Statistics for a framework."""
    models: int = 0
    endpoints: int = 0


@dataclass
class InventoryStats:
    """Comprehensive statistics about an inventory."""
    # Overall
    total_files: int = 0
    total_lines: int = 0
    total_models: int = 0
    total_endpoints: int = 0
    total_dependencies: int = 0
    total_configs: int = 0

    # By language
    languages: dict[str, LanguageStats] = field(default_factory=dict)

    # By framework
    frameworks: dict[str, FrameworkStats] = field(default_factory=dict)

    # Dependencies
    dev_dependencies: int = 0
    optional_dependencies: int = 0

    # Models
    models_with_docstrings: int = 0
    average_fields_per_model: float = 0.0
    average_methods_per_model: float = 0.0

    # Config
    configs_with_secrets: int = 0

    # Code organization
    files_with_tests: int = 0
    test_coverage_estimate: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_files": self.total_files,
            "total_lines": self.total_lines,
            "total_models": self.total_models,
            "total_endpoints": self.total_endpoints,
            "total_dependencies": self.total_dependencies,
            "total_configs": self.total_configs,
            "languages": {
                lang: {"files": s.files, "lines": s.lines, "percentage": s.percentage}
                for lang, s in self.languages.items()
            },
            "frameworks": {
                fw: {"models": s.models, "endpoints": s.endpoints}
                for fw, s in self.frameworks.items()
            },
            "dev_dependencies": self.dev_dependencies,
            "optional_dependencies": self.optional_dependencies,
            "models_with_docstrings": self.models_with_docstrings,
            "average_fields_per_model": self.average_fields_per_model,
            "average_methods_per_model": self.average_methods_per_model,
            "configs_with_secrets": self.configs_with_secrets,
            "files_with_tests": self.files_with_tests,
            "test_coverage_estimate": self.test_coverage_estimate,
        }


def analyze_inventory(inventory: Inventory) -> InventoryStats:
    """Generate comprehensive statistics for an inventory."""
    stats = InventoryStats()

    # Overall counts
    stats.total_files = len(inventory.files)
    stats.total_lines = sum(f.lines for f in inventory.files)
    stats.total_models = len(inventory.models)
    stats.total_endpoints = len(inventory.endpoints)
    stats.total_dependencies = len(inventory.dependencies)
    stats.total_configs = len(inventory.configs)

    # Language stats
    lang_files: Counter = Counter()
    lang_lines: Counter = Counter()

    for f in inventory.files:
        lang_files[f.language] += 1
        lang_lines[f.language] += f.lines

    for lang in lang_files:
        stats.languages[lang] = LanguageStats(
            files=lang_files[lang],
            lines=lang_lines[lang],
            percentage=round(lang_lines[lang] / stats.total_lines * 100, 1) if stats.total_lines else 0,
        )

    # Framework stats
    fw_models: Counter = Counter()
    for model in inventory.models:
        fw_models[model.framework.value] += 1

    for fw in fw_models:
        stats.frameworks[fw] = FrameworkStats(models=fw_models[fw])

    # Endpoint stats by framework (based on decorators)
    for endpoint in inventory.endpoints:
        if "fastapi" in str(endpoint.decorators).lower() or endpoint.is_async:
            if "fastapi" not in stats.frameworks:
                stats.frameworks["fastapi"] = FrameworkStats()
            stats.frameworks["fastapi"].endpoints += 1
        elif "django" in str(endpoint.decorators).lower():
            if "django" not in stats.frameworks:
                stats.frameworks["django"] = FrameworkStats()
            stats.frameworks["django"].endpoints += 1

    # Dependency stats
    stats.dev_dependencies = sum(1 for d in inventory.dependencies if d.is_dev)
    stats.optional_dependencies = sum(1 for d in inventory.dependencies if d.is_optional)

    # Model stats
    if inventory.models:
        stats.models_with_docstrings = sum(1 for m in inventory.models if m.docstring)
        total_fields = sum(len(m.fields) for m in inventory.models)
        total_methods = sum(len(m.methods) for m in inventory.models)
        stats.average_fields_per_model = round(total_fields / len(inventory.models), 1)
        stats.average_methods_per_model = round(total_methods / len(inventory.models), 1)

    # Config stats
    stats.configs_with_secrets = sum(1 for c in inventory.configs if c.has_secrets)

    # Test stats
    stats.files_with_tests = sum(1 for f in inventory.files if f.has_tests)
    python_files = sum(1 for f in inventory.files if f.language == "python")
    if python_files:
        stats.test_coverage_estimate = round(
            stats.files_with_tests / python_files * 100, 1
        )

    return stats
