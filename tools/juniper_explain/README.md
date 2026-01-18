# juniper-explain

**Answer "why did the system do this?" - trace-based explanations.**

> "Why does UserModel exist?" "What was decided about authentication?" "How was the memory leak fixed?"

juniper-explain assembles evidence from multiple sources to answer questions about your codebase. It doesn't use AI - it uses structured queries and rule-based reasoning to connect evidence into coherent explanations.

## Philosophy

- **Evidence over opinion** - Answers come from documented artifacts
- **Trace, don't guess** - Follow the evidence chain
- **Multiple sources** - Notes, audit findings, inventory, drift data
- **Gaps are visible** - Know what's missing, not just what's found

## Quick Start

```bash
# Install
pip install -e tools/juniper_explain

# Ask why something exists
juniper-explain why "UserModel exists"

# Ask what was decided
juniper-explain what "about authentication"

# Ask how something was resolved
juniper-explain how "the memory leak"

# Search all sources
juniper-explain search "authentication,login"

# Check available data sources
juniper-explain sources
```

## Commands

### Query Commands

```bash
# Why does something exist or why is something allowed?
juniper-explain why "the permission check is disabled"
juniper-explain why "UserModel has no validation"

# What was decided about something?
juniper-explain what "about the API design"
juniper-explain what "about error handling"

# How was something resolved?
juniper-explain how "the database deadlock"
juniper-explain how "the authentication bug"

# Free-form question
juniper-explain ask "When was the caching layer introduced?"

# Get all info about a subject
juniper-explain about UserModel
```

### Search & Discovery

```bash
# Search all sources
juniper-explain search "authentication,login,user"

# Search specific source
juniper-explain search "cache" --source notes
juniper-explain search "validation" --source audit
juniper-explain search "Model" --source inventory

# Limit results
juniper-explain search "api" --limit 10
```

### Data Sources

```bash
# Check what sources are available
juniper-explain sources

# Output example:
# juniper-notes
#   Path: ~/.juniper/notes.db
#   Status: Available
#   Artifacts: 47
#
# juniper-audit (via drift)
#   Path: ~/.juniper/drift
#   Snapshots: 12
#
# juniper-inv (via drift)
#   Snapshots: 8
```

## Evidence Sources

juniper-explain searches multiple data sources:

| Source | What It Contains | Evidence Types |
|--------|------------------|----------------|
| **juniper-notes** | Notes, decisions, debt, logs | decision, note, debt, log |
| **juniper-audit** | Audit snapshots via drift | finding |
| **juniper-inventory** | Inventory snapshots via drift | model, endpoint, dependency |

Future sources planned:
- **juniper-canon** - Standards and invariants
- **git history** - Commits and blame data

## Query Types

The tool understands different question types:

| Query Type | Trigger Words | Example |
|------------|---------------|---------|
| WHY_EXISTS | "why", "exist", "have" | "Why does UserModel exist?" |
| WHY_ALLOWED | "why", "allowed", "no", "not" | "Why is there no validation?" |
| WHY_CHANGED | "why", "change", "different" | "Why did the API change?" |
| WHAT_DECIDED | "what", "decide", "decision" | "What was decided about auth?" |
| HOW_RESOLVED | "how", "fix", "resolve" | "How was the bug fixed?" |
| WHO_KNOWS | "who", "know", "context" | "Who knows about this?" |
| WHEN_INTRODUCED | "when", "introduc", "add" | "When was caching added?" |

## Output Format

### Text Output (default)

```
╭─────────────────── Question ───────────────────╮
│ Why does UserModel exist?                      │
╰────────────────────────────────────────────────╯

╭─────────────────── Answer ─────────────────────╮
│ 'UserModel' exists in the codebase. An        │
│ architectural decision explains this: ADR-003  │
│ User Management Design.                        │
│                                                │
│ Confidence: 85% | Evidence: 4 items            │
│ Sources: notes, inventory                      │
╰────────────────────────────────────────────────╯

Evidence:
┌─────────┬──────────┬────────────────────────┬────────────┐
│ Source  │ Type     │ Evidence               │ Confidence │
├─────────┼──────────┼────────────────────────┼────────────┤
│ notes   │ decision │ ADR-003 User Managem…  │ 90%        │
│ notes   │ note     │ UserModel field expl…  │ 75%        │
│ inv     │ model    │ Model: UserModel       │ 80%        │
│ audit   │ finding  │ VULN-001 Missing val…  │ 60%        │
└─────────┴──────────┴────────────────────────┴────────────┘

Gaps in Evidence:
  - No resolution log found for this subject

Suggestions:
  > Document the decision with: juniper-notes decision add 'ADR: UserModel'
```

### JSON Output

```bash
juniper-explain why "UserModel" --format json
```

```json
{
  "query": {
    "text": "Why UserModel?",
    "query_type": "why_exists",
    "subject": "UserModel"
  },
  "summary": "'UserModel' exists in the codebase...",
  "confidence": 0.85,
  "evidence_count": 4,
  "sources_used": ["notes", "inventory"],
  "steps": [...],
  "gaps": ["No resolution log found"],
  "suggestions": [...]
}
```

## Configuration

### Custom Paths

```bash
# Specify notes database location
juniper-explain why "something" --notes-db /path/to/notes.db

# Specify drift storage location
juniper-explain why "something" --drift-dir /path/to/drift
```

### Default Paths

- Notes: `~/.juniper/notes.db`
- Drift: `~/.juniper/drift/`

## How It Works

### 1. Parse Query

The query is parsed to determine:
- Query type (why/what/how)
- Subject (what we're asking about)
- Search terms (keywords to find)

### 2. Collect Evidence

Evidence is gathered from all available sources:
- Search notes database for matching artifacts
- Search audit snapshots for related findings
- Search inventory for models, endpoints, dependencies

### 3. Build Reasoning Chain

Evidence is assembled into reasoning steps:
- Each piece of evidence gets an interpretation
- Confidence is calculated based on relevance and recency
- Related steps are linked together

### 4. Generate Explanation

A summary is produced based on:
- Query type (different summaries for why/what/how)
- Available evidence categories
- Confidence levels

### 5. Identify Gaps

Missing information is highlighted:
- Which sources had no results
- What type of documentation is missing
- Suggestions for what to add

## Integration

### With juniper-notes

juniper-explain reads directly from the notes database:

```bash
# Add a decision
juniper-notes decision add "Use SQLite for storage" \
  --context "Needed portable, zero-config database"

# Later, explain it
juniper-explain why "SQLite is used"
# -> Shows the decision as evidence
```

### With juniper-drift

juniper-explain reads snapshots stored by drift:

```bash
# Import audit snapshot
juniper-drift import audit.json --type audit

# Later, search findings
juniper-explain search "validation" --source audit
```

### With juniper-inv

Inventory data comes through drift snapshots:

```bash
# Import inventory
juniper-drift import inventory.json --type inventory

# Query about models
juniper-explain about UserModel
```

## Reasoning Chain

The reasoning chain shows how evidence connects:

```
Evidence Chain:
1. [notes:decision] ADR-003 User Management
   -> "An architectural decision was made about this"
   -> Confidence: 90%

2. [inventory:model] Model: UserModel
   -> "Model 'UserModel' exists in the codebase"
   -> Confidence: 80%
   -> Connects to: ADR-003 (same file reference)

3. [audit:finding] VULN-001 Missing validation
   -> "Audit finding [VULN-001] with severity medium"
   -> Confidence: 60%
```

## Best Practices

### Document Decisions

Use juniper-notes to capture architectural decisions:

```bash
juniper-notes decision add "Chose REST over GraphQL" \
  --context "Team experience, tooling support" \
  --consequences "Need versioning strategy"
```

### Record Resolutions

When you fix a bug, capture how:

```bash
juniper-notes log add "Fixed memory leak in cache" \
  --diagnosis "LRU cache not evicting expired entries" \
  --resolution "Added TTL check in get() method" \
  --time-spent 4
```

### Track Debt

Mark known compromises:

```bash
juniper-notes debt add "No input validation on internal API" \
  --severity medium \
  --acceptance "Add before external exposure"
```

### Import Snapshots Regularly

Keep drift storage updated:

```bash
# In CI/CD
juniper-audit scan ./src --format json | juniper-drift import - --type audit
juniper-inv collect ./src --format json | juniper-drift import - --type inventory
```

## Limitations

- **No AI/LLM** - Explanations are rule-based, not generated
- **Evidence required** - Can only explain what's documented
- **Keyword matching** - Search is keyword-based, not semantic
- **No git integration yet** - Commit history not searched

## Future Plans

- Canon collector (search invariants and standards)
- Git collector (search commit messages and blame)
- Cross-referencing between sources
- Timeline view of evidence
- Confidence tuning based on source reliability

---

*Part of the Juniperware tooling suite.*
