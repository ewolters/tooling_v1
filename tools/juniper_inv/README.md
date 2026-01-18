# Juniper Inv

Deep inventory and structural census tool for codebases.

**Philosophy:** Know what you have before you audit, migrate, or standardize it.

## Overview

Juniper Inv provides comprehensive inventory of codebases:

- **Models**: Classes, dataclasses, ORM models (Django, SQLAlchemy, Pydantic)
- **Endpoints**: API routes (FastAPI, Flask, Django)
- **Dependencies**: Package dependencies from various sources
- **Configurations**: Config files with secret detection
- **Files**: Language breakdown, line counts, test coverage
- **Repository**: Git info, framework detection, Python version

## Installation

```bash
cd tools/juniper_inv
pip install -e .
```

## Quick Start

```bash
# Collect inventory from current directory
juniper-inv collect .

# Collect with verbose output
juniper-inv collect . -v

# Save to JSON
juniper-inv collect . -o inventory.json

# Output as Markdown
juniper-inv collect . -f markdown > inventory.md
```

## Commands

### `collect` - Gather Full Inventory

```bash
# Basic collection
juniper-inv collect /path/to/repo

# Save snapshot
juniper-inv collect . -o snapshot.json

# Verbose with all details
juniper-inv collect . -v

# Markdown format
juniper-inv collect . -f markdown
```

### `models` - List Models/Classes

```bash
# All models
juniper-inv models .

# Filter by framework
juniper-inv models . --framework django
juniper-inv models . --framework pydantic
juniper-inv models . --framework sqlalchemy

# Save to JSON
juniper-inv models . -o models.json
```

### `endpoints` - List API Endpoints

```bash
# All endpoints
juniper-inv endpoints .

# Save to JSON
juniper-inv endpoints . -o endpoints.json
```

### `deps` - List Dependencies

```bash
# All dependencies
juniper-inv deps .

# Only dev dependencies
juniper-inv deps . --dev

# Save to JSON
juniper-inv deps . -o deps.json
```

### `configs` - List Configuration Files

```bash
# All config files
juniper-inv configs .

# Only files with potential secrets
juniper-inv configs . --secrets
```

### `compare` - Compare Snapshots

```bash
# Compare two inventory snapshots
juniper-inv compare baseline.json current.json

# Output as Markdown
juniper-inv compare before.json after.json -f markdown

# Save diff
juniper-inv compare before.json after.json -o diff.json
```

### `stats` - Detailed Statistics

```bash
# Stats from live codebase
juniper-inv stats .

# Stats from saved snapshot
juniper-inv stats inventory.json

# JSON format
juniper-inv stats . -f json
```

### `tree` - Tree View

```bash
# Show inventory as tree
juniper-inv tree .
```

### `snapshot` - Named Snapshots

```bash
# Create named snapshot
juniper-inv snapshot . --name "Pre-migration baseline"

# With tags
juniper-inv snapshot . --tags "release,v2.0" --notes "Before major refactor"

# Custom output path
juniper-inv snapshot . -o releases/v2.0-baseline.json
```

## Output Formats

- **text**: Rich terminal output with tables (default)
- **json**: Machine-readable JSON
- **markdown**: Documentation-friendly Markdown

## Collectors

Juniper Inv uses specialized collectors:

| Collector | What It Finds |
|-----------|---------------|
| `FileCollector` | All source files with language detection |
| `ModelCollector` | Classes, models (Django/SQLAlchemy/Pydantic) |
| `EndpointCollector` | API routes (FastAPI/Flask/Django) |
| `ConfigCollector` | Config files with secret detection |
| `DependencyCollector` | Dependencies from pyproject.toml, requirements.txt, etc. |
| `RepoCollector` | Git info, framework detection |

## Example Output

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ Inventory                                                                     │
│ my-project                                                                    │
│ /path/to/my-project                                                          │
└──────────────────────────────────────────────────────────────────────────────┘

           Summary
┌────────────────┬────────┐
│ Metric         │ Value  │
├────────────────┼────────┤
│ Files          │ 142    │
│ Lines          │ 15,234 │
│ Models         │ 28     │
│ Endpoints      │ 45     │
│ Dependencies   │ 32     │
│ Configs        │ 8      │
└────────────────┴────────┘

           Languages
┌────────────┬───────┬────────┬──────┐
│ Language   │ Files │ Lines  │ %    │
├────────────┼───────┼────────┼──────┤
│ python     │ 98    │ 12,456 │ 81.8 │
│ yaml       │ 12    │ 1,234  │ 8.1  │
│ markdown   │ 15    │ 1,012  │ 6.6  │
│ json       │ 8     │ 532    │ 3.5  │
└────────────┴───────┴────────┴──────┘
```

## Use Cases

1. **Pre-migration baseline**: Snapshot before major changes
2. **Documentation**: Generate Markdown inventory for docs
3. **Dependency audit**: Review all dependencies and versions
4. **Secret scanning**: Find configs that might contain secrets
5. **Code review**: Understand unfamiliar codebases quickly
6. **Change tracking**: Compare snapshots to see what changed

## Integrating with Other Tools

Juniper Inv provides the foundation for other Juniperware tools:

- **juniper-audit**: Use inventory to scope audits
- **juniper-migrate**: Know what needs migration
- **juniper-canon**: Validate against standards
- **juniper-deps**: Deep dive into dependency health
