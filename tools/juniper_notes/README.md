# juniper-notes

**Structured artifact system for institutional memory.**

> "Future you will forget this. Write it down in a way machines can query."

juniper-notes captures the human knowledge that codebases need but rarely have: why decisions were made, what shortcuts were taken, how problems were solved, and what the team was thinking.

## Philosophy

- **Notes** are not documentation - they're rationale
- **Debt** is not a TODO list - it's a governed backlog with risk and expiration
- **Logs** are not commit messages - they're resolution patterns for future debugging
- **Decisions** are not meeting notes - they're searchable architectural records

All artifacts are:
- SQLite-backed (portable, zero dependencies, queryable)
- Cross-referenced to commits, files, tickets, canon sections
- Audit-trailed (who changed what, when)
- Pipeline-ready (CLI + direct DB access)

## Quick Start

```bash
# Install
pip install -e tools/juniper_notes

# Initialize database (defaults to ~/.juniper/notes.db)
juniper-notes init

# Add a note
juniper-notes note add "Why we use SQLite" \
  --body "Chose SQLite over Postgres for portability. Single file, zero config, fast enough for our scale." \
  --author "ewolt" \
  --tags "architecture,database"

# Add technical debt
juniper-notes debt add "Hardcoded API timeout" \
  --body "Using 30s timeout everywhere. Should be configurable per-endpoint." \
  --severity high \
  --criteria "Add TIMEOUT env var, update all fetch calls" \
  --expires 2024-06-01 \
  --tags "api,config"

# Add a resolution log
juniper-notes log add "Fixed memory leak in worker" \
  --body "Workers were holding references to completed jobs" \
  --diagnosis "Found via memory profiler - Job objects never GC'd" \
  --attempts "1. Added del statements - didn't work. 2. Weakrefs - partial fix." \
  --resolution "Job queue was caching results. Set max_size=1000." \
  --time 180 \
  --link "commit:abc123" \
  --tags "memory,workers"

# Add an architectural decision
juniper-notes decision add "ADR-001: Use Typer for CLIs" \
  --body "All CLI tools will use Typer with Rich for output formatting." \
  --context "Need consistent CLI experience across 10+ tools. Team familiar with Click." \
  --alternatives "1. Click (more verbose). 2. argparse (too basic). 3. Fire (too magic)." \
  --consequences "Depends on Typer/Rich. Type hints required. Fast to build new CLIs." \
  --tags "cli,tooling"
```

## Commands

### Artifact Management

```bash
# List all artifacts
juniper-notes list
juniper-notes list --type debt --status active

# Search by text
juniper-notes search "memory leak"
juniper-notes search "API" --type log --tags "production"

# Show details
juniper-notes show 42

# View change history
juniper-notes history 42

# Change status
juniper-notes resolve 42 --author "ewolt"
juniper-notes archive 42

# Manage tags
juniper-notes tag 42 --add "reviewed"
juniper-notes tag 42 --remove "wip"
juniper-notes tags  # list all tags

# Add links
juniper-notes link 42 "commit:abc123:Fixed in this commit"
juniper-notes link 42 "file:src/worker.py:45"
juniper-notes link 42 "ticket:JIRA-1234"

# Statistics
juniper-notes stats
```

### Notes

```bash
juniper-notes note add "Title" --body "Content" [options]
juniper-notes note list [--limit N]
```

### Debt

```bash
juniper-notes debt add "Title" \
  --body "Description" \
  --severity critical|high|medium|low \
  --criteria "How to know it's fixed" \
  --expires 2024-12-31

juniper-notes debt list
juniper-notes debt list --severity critical
juniper-notes debt list --expired

juniper-notes debt pay 42  # Mark as resolved
```

### Logs

```bash
juniper-notes log add "Title" \
  --body "Summary" \
  --diagnosis "What was wrong" \
  --attempts "What was tried" \
  --resolution "What worked" \
  --time 60  # minutes

juniper-notes log list
```

### Decisions

```bash
juniper-notes decision add "ADR-NNN: Title" \
  --body "The decision" \
  --context "Background" \
  --alternatives "What else was considered" \
  --consequences "What this means"

juniper-notes decision list
juniper-notes decision supersede 42 --by 43  # Mark as replaced
```

## Link Types

Cross-reference artifacts to external entities:

| Type | Example | Use For |
|------|---------|---------|
| `commit` | `commit:abc123` | Git commits |
| `file` | `file:src/foo.py:42` | Files (with line numbers) |
| `ticket` | `ticket:JIRA-1234` | Issue trackers |
| `canon` | `canon:SEC-001` | juniper-canon sections |
| `url` | `url:https://...` | External links |
| `artifact` | `artifact:42` | Other artifacts |

## Database

Default location: `~/.juniper/notes.db`

Override with `--db /path/to/notes.db` on any command.

### Schema

```
notes.db
├── artifacts    # Core entity (notes, debt, logs, decisions)
├── links        # Cross-references to external entities
├── tags         # Categorization labels
└── history      # Audit trail of all changes
```

### Direct Access

```python
from juniper_notes.database import get_session, ArtifactRepository
from juniper_notes.models import ArtifactType, DebtSeverity

with get_session() as session:
    repo = ArtifactRepository(session)

    # Query
    critical_debt = repo.get_debt_by_severity(DebtSeverity.CRITICAL)
    expired = repo.get_expired_debt()

    # Create
    repo.create_note(
        title="Why X",
        body="Because Y",
        tags=["architecture"],
    )

    # Search
    results = repo.search("memory", artifact_type=ArtifactType.LOG)
```

## Export

```bash
# Export all artifacts to JSON
juniper-notes export artifacts.json

# Export specific type
juniper-notes export decisions.json --type decision
```

## Integration Points

juniper-notes is designed to integrate with other Juniperware tools:

- **juniper-audit**: Link debt items to rule violations
- **juniper-canon**: Reference canon sections in decisions
- **juniper-drift**: Track debt age and resolution patterns over time
- **juniper-check**: Gate commits on unresolved critical debt

## Why Not Just Use...

| Alternative | Why juniper-notes |
|-------------|-------------------|
| TODO comments | Not queryable, no metadata, no history |
| GitHub Issues | External to codebase, no structured fields |
| Confluence/Wiki | Drift from code, search is terrible |
| ADR markdown files | No linking, no querying, no status tracking |
| Spreadsheets | No version control, no integration |

juniper-notes gives you:
- **Structured data** with typed fields per artifact type
- **Queryable** via CLI and direct SQL
- **Linked** to code, commits, tickets, and other artifacts
- **Audited** with full change history
- **Portable** single SQLite file

---

*Part of the Juniperware tooling suite.*
