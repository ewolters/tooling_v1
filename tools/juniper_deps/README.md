# Juniper Deps

Dependency auditing tool - find outdated, vulnerable, and problematic packages.

## Overview

Juniper Deps performs comprehensive dependency audits:

- **Outdated packages**: Find packages with available updates
- **Vulnerabilities**: Check against OSV database for known CVEs
- **License compliance**: Verify license compatibility
- **Version information**: Compare installed vs available versions

## Installation

```bash
cd tools/juniper_deps
pip install -e .
```

## Quick Start

```bash
# Full audit
juniper-deps audit .

# Check for outdated packages only
juniper-deps outdated .

# Check for vulnerabilities only
juniper-deps vulnerabilities .

# Check licenses
juniper-deps licenses .

# List all dependencies
juniper-deps list .
```

## Commands

### `audit` - Full Dependency Audit

```bash
# Basic audit
juniper-deps audit .

# Disable specific checks
juniper-deps audit . --no-vulns
juniper-deps audit . --no-licenses

# Allow copyleft licenses
juniper-deps audit . --allow-copyleft

# Fail on specific severity
juniper-deps audit . --fail-on high

# Save results
juniper-deps audit . -o audit-results.json
```

### `outdated` - Check for Updates

```bash
# Find outdated packages
juniper-deps outdated .

# Shows:
# - Package name
# - Installed version
# - Latest version
# - Severity (major/minor/patch behind)
```

### `vulnerabilities` - Security Scan

```bash
# Check for known vulnerabilities
juniper-deps vulnerabilities .

# Uses OSV (Open Source Vulnerabilities) database
# Includes CVE IDs, severity, and fix suggestions
```

### `licenses` - License Compliance

```bash
# Check license compatibility
juniper-deps licenses .

# Allow copyleft licenses (GPL, AGPL, etc.)
juniper-deps licenses . --allow-copyleft
```

### `list` - List Dependencies

```bash
# List all dependencies
juniper-deps list .

# List only dev dependencies
juniper-deps list . --dev

# Save to JSON
juniper-deps list . -o deps.json
```

## Exit Codes

- `0`: No issues (or issues below threshold)
- `1`: Issues found at or above `--fail-on` level

## Data Sources

| Check | Source |
|-------|--------|
| Package info | PyPI JSON API |
| Vulnerabilities | OSV (api.osv.dev) |
| Installed versions | pip list |

## Example Output

```
┌──────────────────────── Dependency Audit ────────────────────────┐
│ Total Dependencies: 32                                           │
│ Outdated: 5                                                      │
│ Vulnerable: 1                                                    │
│ Critical Issues: 1                                               │
│ High Issues: 2                                                   │
└──────────────────────────────────────────────────────────────────┘

CRITICAL (1)
  > requests: Vulnerability: CVE-2023-32681
      Fix: Upgrade to 2.31.0

HIGH (2)
  > django: Outdated: 4.1.0 -> 5.0.0
      Fix: pip install --upgrade django
  > sqlalchemy: Outdated: 1.4.0 -> 2.0.0
      Fix: pip install --upgrade sqlalchemy
```

## Severity Levels

| Level | Description |
|-------|-------------|
| CRITICAL | Known vulnerabilities, must fix |
| HIGH | Major version behind, deprecated |
| MEDIUM | Minor version behind, license concern |
| LOW | Patch available, informational |

## Integration with CI/CD

```yaml
# GitHub Actions example
- name: Dependency Audit
  run: |
    pip install juniper-deps
    juniper-deps audit . --fail-on high
```

## Comparison with Other Tools

| Feature | juniper-deps | pip-audit | safety |
|---------|--------------|-----------|--------|
| Outdated check | Yes | No | No |
| Vulnerability check | Yes | Yes | Yes |
| License check | Yes | No | No |
| Rich CLI output | Yes | Yes | Yes |
| JSON output | Yes | Yes | Yes |
| Free | Yes | Yes | Paid |
