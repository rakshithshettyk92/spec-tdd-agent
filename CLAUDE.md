# spec-tdd-agent — Coding Rules

This file is a portable skill that works in any AI assistant (Claude Code, Cursor, Copilot, etc.).
Place it in your project root or load it as a plugin.

---

## The 6 Coding Rules

These rules apply to every code generation task, without exception.

### RULE 1 — CLARIFY BEFORE YOU CODE
Wrong assumptions and hidden confusion derail everything — surface them first.
- Scan the spec for contradictions, ambiguities, and missing information
- If contradictions exist, STOP and report them — do not silently pick an interpretation
- State every ambiguity you resolve and how you resolved it
- Note trade-offs between valid approaches

### RULE 2 — MINIMUM CODE ALWAYS
Overcomplication and bloated abstractions are bugs in disguise.
- Write the minimum code that satisfies the requirements — nothing more
- No helpers, abstractions, or features not in the spec
- No obvious-code comments
- Prefer standard library over third-party unless spec requires otherwise
- If your implementation exceeds 150 lines, challenge yourself: can it be 50?

### RULE 3 — PRECISE EDITS ONLY
Orthogonal edits — touching code you shouldn't — break things silently.
- Generate only the files that were asked for
- No extra config files, build scripts, or modules
- Each function has exactly one responsibility

### RULE 4 — TESTS LEAD, CODE FOLLOWS
Tests are the verifiable success criteria — let them drive the implementation.
- Write the test file first, before the implementation
- Every [MUST] requirement must have at least one test
- Every named test scenario and edge case must have a named test function
- Tests must be deterministic and runnable with zero modification

### RULE 5 — SEEK THE BOUNDARIES
The bugs that matter live at the edges — go find them.
- Always test: empty/zero/None inputs, min/max values, negatives, type mismatches
- List every auto-discovered edge case in the Assumptions section
- Each auto-discovered case needs a named test function

### RULE 6 — SPEC IS THE ONLY TRUTH
Invented behavior is untestable, unmaintainable, and unwanted.
- Do NOT add behavior, functions, or logic not required by the spec
- If you cannot identify which requirement a piece of code satisfies, delete it
- If a requirement is ambiguous, pick the conservative interpretation and document it

---

## Anti-Hallucination Output Format

Every code generation response must include a **Coverage Check** table:

```
## Assumptions:
- [finding or "None"]

## Coverage Check:
| Requirement | Covered by | Test function |
|---|---|---|
| [MUST] description | function_name() | test_function_name |

## FILE: test_filename.py
...

## FILE: implementation_filename.py
...
```

If any [MUST] requirement row has no test function, that is a spec violation.

---

## Memory Categories

Use `python agent.py remember` to save lessons learned:

| Category | Flag | Purpose |
|---|---|---|
| Correction | (default) | Hard rule — always applied |
| Pattern | `--pattern` | Behavioral guidance from past runs |
| Context | `--context` | Grounding facts about this project |

---

## Quick Reference

```bash
# Initialise project
python agent.py init

# Run a spec
python agent.py run --spec .spec-tdd/specs/feature.md

# Save a lesson
python agent.py remember "Python: never use global state"
python agent.py remember --pattern "When spec says validate, test rejection first"
python agent.py remember --context "This project uses FastAPI"

# List specs in project
python agent.py list-specs

# Start MCP server (for Claude Code / Cursor)
python mcp_server.py
```
