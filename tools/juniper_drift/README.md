# juniper-drift

**Detect architectural entropy over time.**

> "This rule used to fire 50 times, now it fires 3. What changed?"

juniper-drift tracks changes across snapshots from juniper-audit and juniper-inv to identify silent decay, trending issues, and architectural drift that accumulates over time.

## Philosophy

- **Snapshots are truth** - Point-in-time captures don't lie
- **Drift is inevitable** - Systems decay without attention
- **Visibility enables action** - You can't fix what you can't see
- **Trends matter more than points** - One bad day isn't drift; a bad month is

## Quick Start

```bash
# Install
pip install -e tools/juniper_drift

# Import snapshots from your other tools
juniper-drift import audit-baseline.json --type audit --tags "baseline,v1.0"
juniper-drift import audit-current.json --type audit --tags "current"

# Or import inventory snapshots
juniper-drift import inventory.json --type inventory

# Compare the two most recent snapshots
juniper-drift compare --auto --type audit

# Generate a formal report
juniper-drift report --type audit --output drift-report.json
```

## Workflow

### 1. Capture Snapshots Regularly

Run juniper-audit or juniper-inv and save the JSON output:

```bash
# Audit snapshot
juniper-audit scan ./src --format json --output audit-$(date +%Y%m%d).json

# Inventory snapshot
juniper-inv collect ./src --format json --output inv-$(date +%Y%m%d).json
```

### 2. Import Into Drift Storage

```bash
juniper-drift import audit-20240115.json --type audit
juniper-drift import audit-20240122.json --type audit
```

### 3. Analyze Drift

```bash
# Auto-compare most recent pair
juniper-drift compare --auto --type audit

# Compare specific snapshots
juniper-drift compare audit_20240115_abc123 audit_20240122_def456

# Generate report
juniper-drift report --type audit
```

### 4. Track Trends

```bash
# See how a metric changes over time
juniper-drift trend --type audit --metric total_findings
juniper-drift trend --type audit --metric findings_critical
juniper-drift trend --type inventory --metric total_models
```

## Commands

### Import & Storage

```bash
# Import snapshot
juniper-drift import <json-file> --type audit|inventory [--tags tag1,tag2] [--notes "..."]

# List snapshots
juniper-drift snapshots [--type audit|inventory] [--source /path]

# Delete snapshot
juniper-drift delete <snapshot-id> [--force]

# Storage stats
juniper-drift stats
```

### Analysis

```bash
# Compare two snapshots
juniper-drift compare <baseline-id> <current-id>
juniper-drift compare --auto --type audit  # Most recent pair

# Generate report
juniper-drift report --type audit [--output report.json]

# View reports
juniper-drift reports [--type audit]

# Track metric trends
juniper-drift trend --type audit --metric <metric-name>
```

## What It Tracks

### From Audit Snapshots

| Metric | What It Measures |
|--------|------------------|
| `total_findings` | Overall issue count |
| `findings_critical` | Critical severity issues |
| `findings_error` | Error severity issues |
| `findings_warning` | Warning severity issues |
| `findings_introduced` | New issues since baseline |
| `findings_fixed` | Issues resolved since baseline |
| `findings_per_kloc` | Issue density (per 1000 lines) |
| `rules_firing_more` | Rules with increased triggers |
| `rules_firing_less` | Rules with decreased triggers |

### From Inventory Snapshots

| Metric | What It Measures |
|--------|------------------|
| `total_files` | File count |
| `total_lines` | Lines of code |
| `total_models` | Data model count |
| `total_endpoints` | API endpoint count |
| `models_added/removed` | Model changes |
| `endpoints_added/removed` | API changes |
| `dependencies_added/removed` | Package changes |
| `dependency_versions_changed` | Version updates |
| `configs_with_secrets` | Security concern |

## Drift Score

Each comparison produces a **Drift Score** (0-100):

| Score | Grade | Meaning |
|-------|-------|---------|
| 90-100 | A | Excellent - stable or improving |
| 70-89 | B | Good - minor issues |
| 50-69 | C | Fair - attention needed |
| 30-49 | D | Poor - significant drift |
| 0-29 | F | Critical - immediate action |

The score is calculated from drift vectors, weighted by severity and category.

## Drift Vectors

A **Drift Vector** represents a single measurable change:

```json
{
  "name": "total_findings",
  "category": "quality",
  "direction": "degrading",
  "severity": "high",
  "old_value": 50,
  "new_value": 75,
  "delta": 25,
  "delta_percent": 50.0,
  "description": "total_findings increased from 50 to 75 (+50.0%) - degrading"
}
```

Directions:
- **IMPROVING** - Getting better (fewer issues, less debt)
- **STABLE** - No significant change
- **DEGRADING** - Getting worse (more issues, more debt)

## Storage

Snapshots are stored at `~/.juniper/drift/`:

```
~/.juniper/drift/
├── snapshots/
│   ├── audit/
│   │   └── audit_20240115_abc123.json
│   └── inventory/
│       └── inventory_20240115_def456.json
├── reports/
│   └── drift_audit_20240122_xyz.json
└── index.json
```

Override with `--dir /custom/path` on any command.

## CI/CD Integration

### GitHub Actions

```yaml
- name: Run audit
  run: juniper-audit scan ./src --format json --output audit.json

- name: Import snapshot
  run: juniper-drift import audit.json --type audit --tags "ci,${{ github.sha }}"

- name: Check drift
  run: |
    juniper-drift compare --auto --type audit --format json > drift.json
    SCORE=$(jq '.score.overall' drift.json)
    if (( $(echo "$SCORE < 50" | bc -l) )); then
      echo "Drift score below threshold: $SCORE"
      exit 1
    fi
```

### GitLab CI

```yaml
drift-check:
  script:
    - juniper-audit scan ./src --format json --output audit.json
    - juniper-drift import audit.json --type audit
    - juniper-drift report --type audit
```

## Integration with Other Tools

juniper-drift consumes output from:
- **juniper-audit** - Scan results with findings, models, functions
- **juniper-inv** - Inventory with models, endpoints, dependencies

Future integrations planned:
- **juniper-notes** - Track debt age and resolution velocity
- **juniper-canon** - Detect invariants no longer triggered

## Example Output

```
╭─────────────────── Drift Comparison ───────────────────╮
│ Baseline: audit_20240115_abc123                        │
│   Captured: 2024-01-15 10:30                           │
│                                                        │
│ Current: audit_20240122_def456                         │
│   Captured: 2024-01-22 10:30                           │
│                                                        │
│ Time Span: 7.0 days                                    │
╰────────────────────────────────────────────────────────╯

╭─────────────────── Drift Score ────────────────────────╮
│ Score: 72.5 (C)                                        │
│ Direction: DEGRADING                                   │
│ Assessment: Good - Minor issues, generally healthy     │
│                                                        │
│ Improving: 3 | Stable: 12 | Degrading: 5               │
╰────────────────────────────────────────────────────────╯

Degrading
┌────────────────────┬──────────┬─────────────┬────────────────────┐
│ Metric             │ Severity │ Change      │ Description        │
├────────────────────┼──────────┼─────────────┼────────────────────┤
│ total_findings     │ MEDIUM   │ 50 -> 58 (+ │ total_findings in… │
│ findings_warning   │ LOW      │ 30 -> 35 (+ │ findings_warning … │
└────────────────────┴──────────┴─────────────┴────────────────────┘

Improving
┌────────────────────┬─────────────┬────────────────────────────────┐
│ Metric             │ Change      │ Description                    │
├────────────────────┼─────────────┼────────────────────────────────┤
│ findings_critical  │ 5 -> 2 (-60 │ findings_critical decreased…   │
│ findings_fixed     │ 8 -> 0      │ 8 findings fixed               │
└────────────────────┴─────────────┴────────────────────────────────┘
```

---

*Part of the Juniperware tooling suite.*
