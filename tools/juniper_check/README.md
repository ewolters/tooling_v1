# Juniper Check

Pre-commit and CI hooks - tie audit rules to git workflows.

## Overview

Juniper Check enforces code quality standards at commit time:

- **Pre-commit hooks**: Run checks before commits
- **Pre-push hooks**: Run checks before pushing
- **Commit message validation**: Enforce message formats
- **CI integration**: GitHub Actions, GitLab CI support

## Installation

```bash
cd tools/juniper_check
pip install -e .
```

## Quick Start

```bash
# Install git hooks
juniper-check install

# Run checks manually
juniper-check run pre-commit

# Check specific files
juniper-check check src/main.py
```

## Commands

### `install` - Install Git Hooks

```bash
# Install all hooks
juniper-check install

# Install specific hooks
juniper-check install --hooks pre-commit,pre-push

# Force overwrite existing
juniper-check install --force
```

### `uninstall` - Remove Git Hooks

```bash
# Remove all juniper-check hooks
juniper-check uninstall

# Remove specific hooks
juniper-check uninstall --hooks pre-commit
```

### `run` - Run Hook Manually

```bash
# Run pre-commit hook
juniper-check run pre-commit

# Run on specific files
juniper-check run pre-commit --files "src/main.py,src/utils.py"

# Validate commit message
juniper-check run commit-msg --message "feat: add feature"

# CI mode (GitHub Actions format)
juniper-check run pre-commit --ci
```

### `check` - Run Checks on Files

```bash
# Check a directory
juniper-check check src/

# Check specific file
juniper-check check src/main.py

# Run specific checks
juniper-check check . --checks python-syntax,security
```

### `init` - Create Config File

```bash
# Create .juniper-check.yaml
juniper-check init

# Create JSON config
juniper-check init --format json
```

### `status` - Show Hook Status

```bash
juniper-check status
```

## Configuration

Create `.juniper-check.yaml` in your repo root:

```yaml
juniper-check:
  pre_commit:
    enabled: true
    severity_threshold: error
    checks:
      - python-syntax
      - format
      - security
    exclude_patterns:
      - "*.generated.py"
      - "vendor/*"
    fail_fast: false

  pre_push:
    enabled: true
    checks:
      - python-syntax
      - security
      - tests

  commit_msg:
    enabled: true
    checks:
      - length
      - subject-line
      - conventional
    extra:
      max_subject_length: 72
      max_body_line_length: 100

  global_excludes:
    - "__pycache__/*"
    - ".venv/*"
    - "node_modules/*"

  audit_rules:
    - PY-001
    - PY-002
```

## Available Checks

### Pre-commit / Pre-push

| Check | Description |
|-------|-------------|
| `python-syntax` | Validate Python syntax |
| `format` | Check formatting (trailing whitespace, newlines) |
| `security` | Detect potential secrets/credentials |
| `audit` | Run juniper-audit rules (requires juniper-audit) |
| `tests` | Run pytest (pre-push only) |

### Commit Message

| Check | Description |
|-------|-------------|
| `length` | Check subject/body line lengths |
| `subject-line` | Validate subject formatting |
| `conventional` | Enforce conventional commit format |
| `no-wip` | Block WIP commits |

## CI Integration

### GitHub Actions

```yaml
name: Checks
on: [push, pull_request]

jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install juniper-check
        run: pip install juniper-check

      - name: Run checks
        run: juniper-check run pre-commit --ci
```

### GitLab CI

```yaml
check:
  script:
    - pip install juniper-check
    - juniper-check run pre-commit --ci
```

## Exit Codes

| Code | Meaning |
|------|---------|
| 0 | All checks passed |
| 1 | One or more checks failed |

## Severity Levels

| Level | Description |
|-------|-------------|
| `error` | Must fix, blocks commit |
| `warning` | Should fix, may block based on config |
| `info` | Informational only |

## Integration with juniper-audit

Install juniper-audit to enable audit rule checks:

```bash
pip install juniper-audit

# Enable in config
juniper-check:
  pre_commit:
    checks:
      - audit
  audit_rules:
    - PY-001  # No unused imports
    - PY-002  # No print statements
```

## Philosophy

> "Shift enforcement left."

Juniper Check:
- Catches issues before they're committed
- Makes standards automatic, not optional
- Integrates with existing git workflows
- Provides clear, actionable feedback
