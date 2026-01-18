# juniper-audit

A repository audit tool - structural census for codebases.

**Philosophy**: Read-only. Deterministic. Snapshot-based. No opinions beyond what you declare.

## Quick Start

```powershell
# Scan current directory
juniper-audit scan .

# Scan with specific output format
juniper-audit scan . --format markdown --output report.md

# See available rules
juniper-audit rules

# Get an inventory of what exists
juniper-audit inventory .
```

## Commands

### scan

Scan a codebase and report findings.

```powershell
juniper-audit scan <path> [options]

Options:
  --format, -f      Output format: text, json, markdown, sarif (default: text)
  --output, -o      Write to file instead of stdout
  --rules, -r       Comma-separated rule IDs to enable
  --exclude-rules, -x  Comma-separated rule IDs to disable
  --min-severity, -s   Minimum severity: critical, error, warning, info
  --models, -m      Include model inventory in output
  --fail-on         Exit code 1 if findings at this severity or higher
```

**Examples:**

```powershell
# Basic scan
juniper-audit scan ./src

# Only show warnings and above
juniper-audit scan . --min-severity warning

# Skip noisy rules
juniper-audit scan . --exclude-rules PY-004,PY-005

# Generate JSON snapshot
juniper-audit scan . --format json --output baseline.json

# Generate CI-compatible SARIF
juniper-audit scan . --format sarif --output results.sarif

# Fail CI on errors
juniper-audit scan . --fail-on error
```

### rules

List available audit rules.

```powershell
juniper-audit rules [options]

Options:
  --format, -f   Output format: table, json
  --tag, -t      Filter by tag (e.g., "security", "django")
  --severity, -s Filter by severity
```

**Examples:**

```powershell
# List all rules
juniper-audit rules

# Show only security rules
juniper-audit rules --tag security

# Show only error-level rules
juniper-audit rules --severity error
```

### rulesets

List available rule sets.

```powershell
juniper-audit rulesets
```

### inventory

Show what exists in a codebase without checking rules.

```powershell
juniper-audit inventory <path> [options]

Options:
  --what, -w      What to show: all, files, models, functions, imports
  --format, -f    Output format: table, json
  --language, -l  Filter files by language
```

**Examples:**

```powershell
# Full inventory
juniper-audit inventory .

# Just models
juniper-audit inventory . --what models

# Just Python files
juniper-audit inventory . --language python

# Export to JSON
juniper-audit inventory . --format json > inventory.json
```

### compare

Compare two audit snapshots to see what changed.

```powershell
juniper-audit compare <baseline.json> <current>

# current can be:
#   - Another JSON snapshot file
#   - A path to scan fresh
```

**Examples:**

```powershell
# Compare saved snapshots
juniper-audit compare baseline.json current.json

# Compare baseline to current state
juniper-audit compare baseline.json ./src
```

## Built-in Rules

### Python Rules (PY-*)

| ID | Severity | Description |
|----|----------|-------------|
| PY-001 | WARNING | Bare except clause |
| PY-002 | WARNING | Mutable default argument |
| PY-003 | WARNING | Star import |
| PY-004 | INFO | Print statement (debugging) |
| PY-005 | INFO | TODO comment |
| PY-006 | ERROR | Hardcoded password/secret |
| PY-007 | INFO | Assert in production code |
| PY-008 | INFO | Commented out code |

### Django Rules (DJ-*)

| ID | Severity | Description |
|----|----------|-------------|
| DJ-001 | WARNING | Signal for business logic |
| DJ-002 | WARNING | Signal connect() |
| DJ-003 | WARNING | Raw SQL query |
| DJ-004 | INFO | Model without __str__ |
| DJ-005 | INFO | Missing related_name |
| DJ-006 | ERROR | DEBUG = True in settings |
| DJ-007 | ERROR | Hardcoded SECRET_KEY |
| DJ-008 | ERROR | ALLOWED_HOSTS with * |

### General Rules (GEN-*)

| ID | Severity | Description |
|----|----------|-------------|
| GEN-001 | INFO | Long file (>500 lines) |
| GEN-002 | INFO | No docstring |
| GEN-003 | INFO | Magic number |

## Output Formats

### Text (default)

Human-readable output for terminal display with severity icons and grouping.

### JSON

Structured data for programmatic use and snapshots:

```json
{
  "root_path": "./src",
  "scan_time": "2024-01-15T10:30:00Z",
  "summary": {
    "total_files": 42,
    "total_lines": 5000,
    "total_findings": 15
  },
  "findings": [...]
}
```

### Markdown

Documentation-friendly format with tables and emojis, suitable for PRs or reports.

### SARIF

Static Analysis Results Interchange Format for CI integration:
- GitHub Code Scanning
- GitLab SAST
- Azure DevOps
- VS Code SARIF Viewer

## Custom Rules

Rules can be defined in code by creating `Rule` objects:

```python
from juniper_audit.rules import Rule, RuleSet
from juniper_audit.models import Severity, FindingCategory

my_rule = Rule(
    id="CUSTOM-001",
    name="No print debugging",
    description="Print statement found",
    pattern=r"^\s*print\s*\(",
    severity=Severity.WARNING,
    category=FindingCategory.PATTERN,
    suggestion="Use logging instead",
    tags=["custom", "debugging"],
)
```

## CI/CD Integration

### GitHub Actions

```yaml
- name: Run audit
  run: |
    juniper-audit scan . --format sarif --output results.sarif --fail-on error

- name: Upload SARIF
  uses: github/codeql-action/upload-sarif@v2
  with:
    sarif_file: results.sarif
```

### GitLab CI

```yaml
audit:
  script:
    - juniper-audit scan . --format json --output audit.json
  artifacts:
    reports:
      codequality: audit.json
```

## Philosophy

juniper-audit is an **observer, not an actor**.

It should:
- Report what exists (structural census)
- Check declared invariants
- Output deterministic results
- Support snapshots for comparison

It should NOT:
- Rewrite code
- Enforce fixes
- Guess intent
- Be clever

> "Synara doesn't refactor code. Synara explains systems until the refactor is obvious."

That starts with an audit tool.
