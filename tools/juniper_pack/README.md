# juniper-pack

Bundle reusable patterns for rapid project scaffolding.

> "Solve it once, pack it, reuse everywhere."

## Philosophy

juniper-pack captures proven patterns so you don't re-solve the same problems. It's not about selling tools — it's about compounding your work across projects.

Pack your:
- **Rulesets** — Audit rules that caught real bugs
- **Standards** — Canon specifications for consistent APIs
- **Templates** — Code generation patterns that work
- **Schemas** — Data models you keep rebuilding
- **Hooks** — Pre-commit configs that enforce quality
- **Configs** — Tool configurations tuned over time

## Quick Start

```bash
# Install
pip install -e ./tools/juniper_pack

# Create a new pack
juniper-pack create my-patterns

# Add artifacts
cd my-patterns
juniper-pack add ruleset ../rules/security.yaml
juniper-pack add template ../templates/model.py.jinja
juniper-pack add hook ../.pre-commit-config.yaml

# Build distributable archive
juniper-pack build

# Apply to a new project
juniper-pack apply my-patterns-1.0.0.zip --target ../new-project
```

## Commands

### `create` — Initialize a new pack

```bash
juniper-pack create fastapi-starter
juniper-pack create my-pack --description "Standard patterns" --author "Team"
juniper-pack create my-pack --tags "api,auth,postgres"
```

Creates a pack directory with:
```
my-pack/
  pack.json           # Manifest
  ruleset/            # Audit rules
  canon/              # Standards/specs
  snapshot/           # Baseline data
  template/           # Code templates
  schema/             # Data models
  hook/               # Pre-commit configs
  config/             # Tool configs
```

### `add` — Add artifacts to a pack

```bash
# Add audit rules
juniper-pack add ruleset ./rules/security.yaml

# Add standards
juniper-pack add canon ./standards/api-design.canon

# Add baseline snapshot
juniper-pack add snapshot ./audit-baseline.json

# Add code template
juniper-pack add template ./templates/crud.py.jinja

# Add data schema
juniper-pack add schema ./schemas/user.json

# Add pre-commit config
juniper-pack add hook ./.pre-commit-config.yaml

# Add tool configuration
juniper-pack add config ./.juniper-check.yaml
```

Options:
- `--name, -n` — Custom artifact name
- `--description, -d` — Artifact description
- `--pack, -p` — Pack directory (defaults to current)

### `remove` — Remove an artifact

```bash
juniper-pack remove security-rules
juniper-pack remove old-template --type template
juniper-pack remove something --force  # Skip confirmation
```

### `list` — List artifacts

```bash
juniper-pack list
juniper-pack list --type ruleset
juniper-pack list --format json
```

### `build` — Create distributable archive

```bash
juniper-pack build
juniper-pack build --output ./dist/my-pack-v1.zip
```

Creates a `.zip` containing all artifacts and the manifest.

### `inspect` — View archive contents

```bash
juniper-pack inspect my-pack-1.0.0.zip
juniper-pack inspect my-pack.zip --files  # Show all files
```

### `apply` — Apply a pack to a project

```bash
# Apply all artifacts
juniper-pack apply my-pack.zip --target ./new-project

# Apply only specific types
juniper-pack apply my-pack.zip --types ruleset,hook

# Preview without writing
juniper-pack apply my-pack.zip --dry-run

# Overwrite existing files
juniper-pack apply my-pack.zip --force

# Substitute template variables
juniper-pack apply my-pack.zip --vars "project_name=MyApp,author=Me"
```

### `info` — Show pack metadata

```bash
juniper-pack info
juniper-pack info --format json
```

### `vars` — Manage template variables

```bash
# List variables
juniper-pack vars list

# Set a variable
juniper-pack vars set project_name "My Project"

# Remove a variable
juniper-pack vars unset project_name
```

Variables can be referenced in templates as `{{ variable_name }}` or `{{variable_name}}` and will be substituted during `apply`.

## Artifact Types

| Type | Purpose | Examples |
|------|---------|----------|
| `ruleset` | Audit rules for juniper-audit | `security.yaml`, `style.yaml` |
| `canon` | Standards/specifications | `api-design.canon`, `naming.canon` |
| `snapshot` | Baseline data from audit/inv | `audit-baseline.json` |
| `template` | Code generation templates | `model.py.jinja`, `route.py.jinja` |
| `schema` | Data models, API specs | `user.json`, `openapi.yaml` |
| `hook` | Pre-commit/CI configs | `.pre-commit-config.yaml` |
| `config` | Tool configurations | `.juniper-check.yaml`, `ruff.toml` |

## Pack Manifest

The `pack.json` manifest tracks:

```json
{
  "name": "my-patterns",
  "version": "1.0.0",
  "description": "Standard patterns for FastAPI projects",
  "author": "Your Name",
  "created_at": "2024-01-15T10:30:00",
  "updated_at": "2024-01-15T12:00:00",
  "tags": ["fastapi", "api", "auth"],
  "dependencies": [],
  "variables": {
    "project_name": "MyProject",
    "author": "Team"
  },
  "artifacts": [
    {
      "name": "security-rules",
      "type": "ruleset",
      "source_path": "/path/to/original",
      "relative_path": "ruleset/security.yaml",
      "description": "Security audit rules"
    }
  ]
}
```

## Workflow Examples

### Creating a "FastAPI Starter" Pack

```bash
# Create pack
juniper-pack create fastapi-starter --description "FastAPI project template"

cd fastapi-starter

# Add your proven patterns
juniper-pack add template ./templates/main.py
juniper-pack add template ./templates/routes.py
juniper-pack add template ./templates/models.py
juniper-pack add schema ./schemas/base.json
juniper-pack add hook ./.pre-commit-config.yaml
juniper-pack add config ./pyproject.toml
juniper-pack add ruleset ./rules/api-security.yaml

# Set default variables
juniper-pack vars set project_name "{{project_name}}"
juniper-pack vars set author "{{author}}"

# Build
juniper-pack build --output ./fastapi-starter-1.0.0.zip
```

### Starting a New Project from Pack

```bash
mkdir new-project && cd new-project

# Apply the pack
juniper-pack apply ../fastapi-starter-1.0.0.zip \
  --vars "project_name=CustomerAPI,author=Me"

# You now have all the patterns ready
```

### Updating a Pack

```bash
cd my-pack

# Add new artifacts
juniper-pack add ruleset ./new-rules.yaml

# Bump version (edit pack.json)
# Then rebuild
juniper-pack build
```

## Integration with Other Tools

juniper-pack works with the entire tooling ecosystem:

- **juniper-audit** → Pack your proven rulesets
- **juniper-canon** → Pack your standards specifications
- **juniper-gen** → Pack code generation templates
- **juniper-check** → Pack pre-commit configurations
- **juniper-inv/drift** → Pack baseline snapshots for comparison

## Philosophy

1. **Capture, don't architect** — Pack patterns after they've proven useful, not speculatively
2. **Portable by default** — Everything is files (YAML, JSON, text) with a simple manifest
3. **Variables for customization** — Template substitution for project-specific values
4. **Additive, not destructive** — `apply` won't overwrite without `--force`
5. **Compound your work** — Every project makes your pack library more valuable
