# Juniperware Tooling Roadmap

> "Does this tool reduce future thinking load?" — If yes, build it.

## Philosophy

These tools are **observers, not actors**. They:
- Observe
- Compare
- Classify
- Explain
- Record

No cleverness. No magic. Just structured cognition over systems.

---

## Completed Tools

| Tool | Purpose | Status |
|------|---------|--------|
| **juniper-hello** | Example CLI demonstrating patterns | Done |
| **juniper-audit** | Repository scanner, rule violations, code quality | Done |
| **juniper-migrate** | AST-based code migration with backup/rollback | Done |
| **juniper-canon** | Standards DSL for requirements/specifications | Done |
| **juniper-inv** | Deep inventory/structural census of codebases | Done |
| **juniper-deps** | Dependency auditing (outdated, vulnerabilities, licenses) | Done |
| **juniper-gen** | Code generation from templates (models, APIs, tests, CLIs) | Done |
| **juniper-check** | Pre-commit/CI hooks tied to audit rules | Done |
| **juniper-map** | Codebase visualization (Mermaid, DOT, ASCII) | Done |
| **juniper-doc** | Auto-generate documentation from code | Done |
| **juniper-drift** | Detect architectural entropy over time | Done |
| **juniper-notes** | Structured artifact system for institutional memory | Done |
| **juniper-explain** | Answer "why did the system do this?" | Done |
| **juniper-pack** | Bundle reusable patterns for rapid scaffolding | Done |

---

## Planned - High Value

### juniper-self
**Purpose:** Audit the tooling itself.

What it does:
- Run juniper-audit on juniperware
- Track rule coverage, invariant gaps
- Enforce "no special cases"
- Dogfooding as policy

Why it matters:
- Keeps the system honest
- Tools must pass their own standards

---

## Planned - Medium Value

### juniper-contract
**Purpose:** Enforce tool-to-tool contracts.

What it does:
- Define expected inputs/outputs between tools
- Validate compatibility before execution
- Fail early on semantic drift

Why it matters:
- Prevents "it runs but means something else now"

---

### juniper-timeline
**Purpose:** Reconstruct what happened across tools.

What it does:
- Consume structured logs
- Group by correlation ID
- Produce execution timelines

Why it matters:
- Debugging complex workflows
- Audit trails

---

### juniper-review
**Purpose:** Intentional slowdown checkpoints.

What it does:
- Create review gates ("human must sign off")
- Record what was reviewed, waived, and why
- Governance without bureaucracy

Why it matters:
- Some decisions need human eyes
- Makes review queryable

---

## Deferred - Build Toward, Not Now

### juniper-surface
**Purpose:** Expose only what's allowed.

What it does:
- Enumerate public APIs, CLI commands, endpoints
- Flag accidental exposure
- Attack surface for architecture

Why deferred:
- Valuable but not urgent
- Build after core tools mature

---

### juniper-hypothesis
**Purpose:** Formalize experimentation.

What it does:
- Define hypotheses ("if we enforce X, Y should drop")
- Track before/after metrics
- Store results as artifacts

Why deferred:
- Cool but adds complexity now
- Build after drift/explain exist

---

## Not Building (Vague or Low Value)

| Suggestion | Why Not |
|------------|---------|
| Generic "AI reasoning" | We want determinism, not magic |
| juniper-surface (now) | Premature - need stable APIs first |
| Overly abstract "meta-tools" | Cleverness without memory |

---

## Build Order

### Phase 1: Core Generators ✅
1. ✅ juniper-inv
2. ✅ juniper-deps
3. ✅ juniper-gen
4. ✅ juniper-check

### Phase 2: Visualization & Docs ✅
5. ✅ juniper-map
6. ✅ juniper-doc

### Phase 2.5: Institutional Memory ✅
7. ✅ juniper-notes

### Phase 3: Time & Memory ✅
8. ✅ juniper-drift
9. ✅ juniper-explain

### Phase 3.5: Packaging ✅
10. ✅ juniper-pack

### Phase 4: Governance & Meta
11. juniper-self
12. juniper-contract
13. juniper-review
14. juniper-timeline

---

## The Big Picture

```
                    ┌─────────────┐
                    │ juniper-canon │  ← Define standards
                    └──────┬──────┘
                           │
           ┌───────────────┼───────────────┐
           ▼               ▼               ▼
    ┌─────────────┐ ┌─────────────┐ ┌─────────────┐
    │ juniper-gen │ │juniper-audit│ │ juniper-inv │
    └──────┬──────┘ └──────┬──────┘ └──────┬──────┘
           │               │               │
           └───────────────┼───────────────┘
                           ▼
                    ┌─────────────┐
                    │juniper-check│  ← Enforce in CI
                    └──────┬──────┘
                           │
           ┌───────────────┼───────────────┐
           ▼               ▼               ▼
    ┌─────────────┐ ┌─────────────┐ ┌─────────────┐
    │juniper-drift│ │juniper-deps │ │ juniper-map │
    └─────────────┘ └─────────────┘ └─────────────┘
                           │
                           ▼
                    ┌─────────────┐
                    │juniper-notes│  ← Capture intent
                    └──────┬──────┘
                           │
                           ▼
                  ┌───────────────┐
                  │juniper-explain│  ← Answer "why?"
                  └───────────────┘
                           │
                           ▼
                    ┌───────────┐
                    │  Synara   │  ← Future: reasoning layer
                    └───────────┘
```

---

## What's Your Big One?

You mentioned one more tool you're excited about. Add it here and we'll prioritize it.

---

*Last updated: 2026-01-08* (Phase 3.5 complete - juniper-pack added)
