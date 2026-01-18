"""Built-in rules for common patterns.

These are generic rules that work across most Python projects.
Project-specific rules should be defined in a config file.
"""

from ..models import Severity, FindingCategory
from .base import Rule, RuleSet, RuleType


# =============================================================================
# GENERAL PYTHON RULES
# =============================================================================

PYTHON_RULES = RuleSet(
    name="python",
    description="General Python best practices and patterns",
    rules=[
        Rule(
            id="PY-001",
            name="Bare except",
            description="Bare except clause catches all exceptions including KeyboardInterrupt",
            pattern=r"^\s*except\s*:",
            severity=Severity.WARNING,
            category=FindingCategory.PATTERN,
            suggestion="Use 'except Exception:' or catch specific exceptions",
            tags=["exceptions", "best-practice"],
        ),
        Rule(
            id="PY-002",
            name="Mutable default argument",
            description="Mutable default argument (list, dict, set) can cause unexpected behavior",
            pattern=r"def\s+\w+\s*\([^)]*(?:=\s*\[\]|=\s*\{\}|=\s*set\(\))",
            severity=Severity.WARNING,
            category=FindingCategory.PATTERN,
            suggestion="Use None as default and initialize inside the function",
            tags=["gotcha", "best-practice"],
        ),
        Rule(
            id="PY-003",
            name="Star import",
            description="Star import makes it unclear what names are present",
            pattern=r"from\s+\S+\s+import\s+\*",
            severity=Severity.WARNING,
            category=FindingCategory.PATTERN,
            suggestion="Import specific names instead of using *",
            tags=["imports", "readability"],
            context_exclude=r"__init__\.py",  # OK in __init__.py
        ),
        Rule(
            id="PY-004",
            name="Print statement (debugging)",
            description="Print statement may be leftover debugging code",
            pattern=r"^\s*print\s*\(",
            severity=Severity.INFO,
            category=FindingCategory.PATTERN,
            suggestion="Use logging instead of print for production code",
            tags=["debugging", "logging"],
            context_exclude=r"(test_|_test\.py|conftest|cli\.py)",
        ),
        Rule(
            id="PY-005",
            name="TODO comment",
            description="TODO comment indicates incomplete work",
            pattern=r"#\s*(TODO|FIXME|XXX|HACK)\b",
            severity=Severity.INFO,
            category=FindingCategory.PATTERN,
            suggestion="Address or track TODO items",
            tags=["comments", "technical-debt"],
        ),
        Rule(
            id="PY-006",
            name="Hardcoded password/secret",
            description="Possible hardcoded password or secret",
            pattern=r'(?i)(password|secret|api_key|apikey|token)\s*=\s*["\'][^"\']+["\']',
            severity=Severity.ERROR,
            category=FindingCategory.INVARIANT,
            suggestion="Use environment variables or secret management",
            tags=["security"],
            context_exclude=r"(test_|_test\.py|example|sample)",
        ),
        Rule(
            id="PY-007",
            name="Assert in production code",
            description="Assert statements are removed when Python runs with -O flag",
            pattern=r"^\s*assert\s+",
            severity=Severity.INFO,
            category=FindingCategory.PATTERN,
            suggestion="Use proper error handling instead of assert for runtime checks",
            tags=["reliability"],
            context_exclude=r"(test_|_test\.py|conftest)",
        ),
        Rule(
            id="PY-008",
            name="Commented out code",
            description="Large block of commented code detected",
            pattern=r"^\s*#\s*(def|class|if|for|while|import|from)\s+",
            severity=Severity.INFO,
            category=FindingCategory.ORPHAN,
            suggestion="Remove commented code or document why it's kept",
            tags=["cleanup", "technical-debt"],
        ),
    ],
)


# =============================================================================
# DJANGO-SPECIFIC RULES
# =============================================================================

DJANGO_RULES = RuleSet(
    name="django",
    description="Django-specific patterns and best practices",
    rules=[
        Rule(
            id="DJ-001",
            name="Signal for business logic",
            description="Django signal used for business logic",
            pattern=r"@receiver\s*\(\s*(post_save|pre_save|post_delete|pre_delete)",
            severity=Severity.WARNING,
            category=FindingCategory.PATTERN,
            suggestion="Consider using explicit function calls instead of signals for business logic",
            tags=["django", "signals", "architecture"],
        ),
        Rule(
            id="DJ-002",
            name="Signal connect()",
            description="Signal.connect() call for business logic",
            pattern=r"\.(post_save|pre_save|post_delete|pre_delete)\.connect\s*\(",
            severity=Severity.WARNING,
            category=FindingCategory.PATTERN,
            suggestion="Consider using explicit function calls instead of signals",
            tags=["django", "signals", "architecture"],
        ),
        Rule(
            id="DJ-003",
            name="Raw SQL query",
            description="Raw SQL query detected",
            pattern=r"\.(raw|execute)\s*\(\s*[\"']",
            severity=Severity.WARNING,
            category=FindingCategory.PATTERN,
            suggestion="Use ORM queries when possible; ensure parameterized queries if raw SQL is needed",
            tags=["django", "security", "sql"],
        ),
        Rule(
            id="DJ-004",
            name="Model without __str__",
            description="Django model class may be missing __str__ method",
            pattern=r"class\s+\w+\s*\([^)]*models\.Model[^)]*\):",
            severity=Severity.INFO,
            category=FindingCategory.MODEL,
            suggestion="Add __str__ method for better admin/debugging experience",
            tags=["django", "models"],
        ),
        Rule(
            id="DJ-005",
            name="Missing related_name",
            description="ForeignKey/ManyToMany without explicit related_name",
            pattern=r"(ForeignKey|ManyToManyField|OneToOneField)\s*\([^)]*\)(?!.*related_name)",
            severity=Severity.INFO,
            category=FindingCategory.MODEL,
            suggestion="Add explicit related_name to avoid auto-generated names",
            tags=["django", "models"],
        ),
        Rule(
            id="DJ-006",
            name="DEBUG = True",
            description="DEBUG set to True (likely in settings)",
            pattern=r"^\s*DEBUG\s*=\s*True",
            severity=Severity.ERROR,
            category=FindingCategory.INVARIANT,
            suggestion="Use environment variable for DEBUG setting",
            tags=["django", "security", "settings"],
            file_patterns=["*settings*.py", "*config*.py"],
        ),
        Rule(
            id="DJ-007",
            name="Hardcoded SECRET_KEY",
            description="Django SECRET_KEY is hardcoded",
            pattern=r"^\s*SECRET_KEY\s*=\s*[\"']",
            severity=Severity.ERROR,
            category=FindingCategory.INVARIANT,
            suggestion="Use environment variable for SECRET_KEY",
            tags=["django", "security", "settings"],
            file_patterns=["*settings*.py", "*config*.py"],
        ),
        Rule(
            id="DJ-008",
            name="ALLOWED_HOSTS with *",
            description="ALLOWED_HOSTS contains wildcard",
            pattern=r'ALLOWED_HOSTS\s*=\s*\[\s*["\']?\*["\']?\s*\]',
            severity=Severity.ERROR,
            category=FindingCategory.INVARIANT,
            suggestion="Specify exact allowed hosts for production",
            tags=["django", "security", "settings"],
            file_patterns=["*settings*.py"],
        ),
    ],
)


# =============================================================================
# GENERAL CODE QUALITY RULES
# =============================================================================

GENERAL_RULES = RuleSet(
    name="general",
    description="General code quality and organization patterns",
    rules=[
        Rule(
            id="GEN-001",
            name="Long file",
            description="File exceeds 500 lines",
            severity=Severity.INFO,
            category=FindingCategory.STRUCTURE,
            rule_type=RuleType.CUSTOM,
            check_func=lambda content, path: [(1, f"{len(content.splitlines())} lines")]
            if len(content.splitlines()) > 500
            else [],
            suggestion="Consider splitting into smaller modules",
            tags=["organization", "maintainability"],
        ),
        Rule(
            id="GEN-002",
            name="No docstring",
            description="Module lacks module-level docstring",
            pattern=r"^(?!\s*[\"']{3})",
            severity=Severity.INFO,
            category=FindingCategory.PATTERN,
            suggestion="Add module-level docstring describing purpose",
            tags=["documentation"],
            file_patterns=["*.py"],
            context_exclude=r"(__init__|test_|_test\.py|conftest)",
        ),
        Rule(
            id="GEN-003",
            name="Magic number",
            description="Magic number in code (unexplained literal)",
            pattern=r"(?<![a-zA-Z_])[=<>!]=?\s*(?!0|1|-1)\d{2,}(?!\d)",
            severity=Severity.INFO,
            category=FindingCategory.PATTERN,
            suggestion="Extract magic numbers to named constants",
            tags=["readability"],
            context_exclude=r"(test_|_test\.py|migrations)",
        ),
    ],
)


# =============================================================================
# ALL BUILT-IN RULES
# =============================================================================

ALL_BUILTIN_RULES = [PYTHON_RULES, DJANGO_RULES, GENERAL_RULES]


def get_all_rules() -> list[Rule]:
    """Get all enabled rules from all built-in rule sets."""
    rules = []
    for ruleset in ALL_BUILTIN_RULES:
        rules.extend(ruleset.get_enabled_rules())
    return rules


def get_rules_by_tag(tag: str) -> list[Rule]:
    """Get all rules with a specific tag."""
    rules = []
    for ruleset in ALL_BUILTIN_RULES:
        rules.extend(ruleset.get_rules_by_tag(tag))
    return rules


def get_rule(rule_id: str) -> Rule | None:
    """Get a rule by its ID."""
    for ruleset in ALL_BUILTIN_RULES:
        if rule := ruleset.get_rule(rule_id):
            return rule
    return None
