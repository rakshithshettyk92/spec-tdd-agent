# spec-tdd-agent

A hybrid **Spec-Driven + Test-Driven Development** agent.

Write a spec file describing what you want → AI generates the code and tests → tests run
automatically → failures are fixed by the AI → a GitHub PR is opened when tests pass.
Every correction you give the AI is remembered permanently so it never repeats the same mistake.

---

## Table of Contents

1. [How It Works](#how-it-works)
2. [The 6 Coding Rules](#the-6-coding-rules)
3. [Prerequisites](#prerequisites)
4. [Installation](#installation)
5. [Choosing Your LLM Backend](#choosing-your-llm-backend)
6. [Quick Start](#quick-start)
7. [Writing a Spec](#writing-a-spec)
8. [CLI Commands](#cli-commands)
9. [Memory — Never Repeat Mistakes](#memory--never-repeat-mistakes)
10. [Language Support](#language-support)
11. [GitHub PR Creation](#github-pr-creation)
12. [Using With Claude Code in Your IDE](#using-with-claude-code-in-your-ide)
13. [Per-Project Structure](#per-project-structure)
14. [Configuration Reference](#configuration-reference)
15. [Project Layout](#project-layout)
16. [Adding a New Language](#adding-a-new-language)
17. [Troubleshooting](#troubleshooting)
18. [FAQ](#faq)

---

## How It Works

```
You write a spec file (.md or .yaml)
              ↓
        Agent parses it
   requirements · constraints
   test scenarios · edge cases
              ↓
      AI generates code + tests
  (memory injected: corrections,
   patterns, project context)
              ↓
       Tests run automatically
              ↓
      Pass?           Fail?
        ↓               ↓
   PR opened      AI fixes & retries
   on GitHub      (up to max_iterations)
```

Every `[MUST]` requirement must have at least one test. If it doesn't, it is flagged as a
spec violation before the code even runs. The AI also fills in a **Coverage Check table**
mapping each requirement to the function and test that covers it.

---

## The 6 Coding Rules

These rules are embedded in every single AI prompt. They cannot be skipped.

| # | Rule | Prevents |
|---|------|---------|
| 1 | **Clarify Before You Code** — Scan spec for contradictions, ambiguities, missing info. List all assumptions before writing a line. Never make silent decisions. | Wrong assumptions, hidden confusion, missing tradeoffs |
| 2 | **Minimum Code Always** — Write minimum code that satisfies the spec. Nothing more. Prefer stdlib. No extra helpers or abstractions. | Overcomplication, bloated abstractions |
| 3 | **Precise Edits Only** — Generate only the two required files (implementation + test). No extra config, scripts, or modules. | Orthogonal edits, touching code you shouldn't |
| 4 | **Tests Lead, Code Follows** — Test file first, always. Every `[MUST]` requirement has a test. Tests are the verifiable success criteria. | Untestable requirements, unverifiable outcomes |
| 5 | **Seek the Boundaries** — Always test empty/zero/None, min/max, negatives, type mismatches — beyond what is explicitly listed. | Blind spots at the edges where bugs live |
| 6 | **Spec Is the Only Truth** — Spec is the only source of truth. Every function must map to a requirement. If it cannot be traced, delete it. | Invented behavior, hallucinated features |

---

## Prerequisites

| Requirement | Purpose |
|-------------|---------|
| Python 3.11+ | Runs the agent |
| An LLM backend | Generates code (see [Choosing Your LLM Backend](#choosing-your-llm-backend)) |
| Language test runner | e.g. `pytest`, `node`, `go`, `cargo` — whichever matches your spec language |
| `gh` CLI *(optional)* | Auto-creates GitHub PRs (`gh auth login`) |

---

## Installation

```bash
# 1. Clone the repo
git clone https://github.com/your-org/spec-tdd-agent.git
cd spec-tdd-agent

# 2. Install Python dependencies
pip install -r requirements.txt

# 3. Set up your LLM backend (see next section)

# 4. Verify everything is working
python agent.py check-config
```

---

## Choosing Your LLM Backend

The agent needs an LLM to generate code internally. Pick **one** option.

---

### Option A — Claude Code CLI ✅ Recommended if you have Claude Pro / Max

**No API key needed.** Uses your existing Claude subscription via the `claude` CLI —
the same tool you already use in JetBrains, VS Code, or the terminal.

```bash
# Install Claude Code CLI (one time — skip if already installed)
npm install -g @anthropic-ai/claude-code

# Log in with your Anthropic account (one time)
claude login
```

```yaml
# config.yaml — this is the default, nothing to change
llm:
  provider: "claude-code"
  model: "claude-code"
```

> If you use Claude Code in your IDE, you are already logged in.
> Just confirm with `claude --version` in a terminal.

---

### Option B — Anthropic API Key

Separate from your Claude Pro plan. Get one at `console.anthropic.com`.
Charged per token — a typical spec run costs **less than $0.05** on Sonnet.

```bash
# .env
ANTHROPIC_API_KEY=sk-ant-...
```

```yaml
# config.yaml
llm:
  provider: "anthropic"
  model: "claude-sonnet-4-6"   # or claude-opus-4-6
```

---

### Option C — OpenAI

```bash
# .env
OPENAI_API_KEY=sk-...
```

```yaml
# config.yaml
llm:
  provider: "openai"
  model: "gpt-4o"   # or gpt-4-turbo, o1-mini
```

---

### Option D — Groq (Free Cloud Tier)

Fast inference, free tier available, no credit card required.

```bash
# .env — get free key at groq.com
GROQ_API_KEY=gsk_...
```

```yaml
# config.yaml
llm:
  provider: "openai"
  model: "llama-3.1-8b-instant"   # or mixtral-8x7b-32768
  base_url: "https://api.groq.com/openai/v1"
```

---

### Option E — Google Gemini

```bash
# .env
GEMINI_API_KEY=...
```

```yaml
# config.yaml
llm:
  provider: "gemini"
  model: "gemini-1.5-pro"   # or gemini-2.0-flash
```

---

### Option F — Local Model via Ollama (Completely Free, No Account)

Runs 100% on your machine. No internet after the model is downloaded.

```bash
# Install Ollama from ollama.com, then pull a code model
ollama pull deepseek-coder:6.7b    # ~4 GB, strong at code
# or
ollama pull codellama:13b
```

```yaml
# config.yaml
llm:
  provider: "openai"
  model: "deepseek-coder:6.7b"
  base_url: "http://localhost:11434/v1"
```

---

### Option G — LM Studio (Local GUI)

```yaml
# config.yaml
llm:
  provider: "openai"
  model: "local-model"
  base_url: "http://localhost:1234/v1"
```

---

### Quick Comparison

| Option | Quality | Cost | Internet needed |
|--------|---------|------|-----------------|
| Claude Code CLI (Pro/Max) | Best | Included in plan | Yes |
| Anthropic API | Best | ~$0.05/run | Yes |
| OpenAI | Excellent | ~$0.05/run | Yes |
| Groq | Good | Free tier | Yes |
| Gemini | Good | Free tier available | Yes |
| Ollama (local) | Good | Free | After download |

---

## Quick Start

### Option A — Standalone (run specs from this directory)

```bash
python agent.py run --spec specs/calculator.md
```

### Option B — Inside your own project (recommended)

```bash
# Navigate to your project
cd /path/to/your-project

# Initialise spec-tdd structure
python /path/to/spec-tdd-agent/agent.py init

# Write a spec
nano .spec-tdd/specs/my-feature.md

# Run the full pipeline
python /path/to/spec-tdd-agent/agent.py run --spec .spec-tdd/specs/my-feature.md
```

**What you see:**
```
[INFO] Spec: My Feature
[INFO] Language: python
[INFO] Requirements: 4
[INFO] Provider: claude-code (Pro plan)
[INFO] Generating code (iteration 1)
[INFO] Wrote: my_feature.py, test_my_feature.py
[PASS] All 6 tests passed
[PASS] PR created: https://github.com/you/repo/pull/12
```

---

## Writing a Spec

Two formats are supported: **Markdown** (recommended) and **YAML**.

### Markdown Spec

```markdown
---
name: calculator          # slug — becomes directory name and git branch name
language: python          # see Language Support section for all valid values
---

# Calculator

A basic four-operation calculator that handles integers and floats.

## Requirements
- [MUST] support addition of two numbers
- [MUST] support subtraction of two numbers
- [MUST] support multiplication of two numbers
- [MUST] raise ValueError when dividing by zero
- [SHOULD] return float for division results
- [COULD] support chained operations

## Constraints
- Standard library only — no third-party packages
- All functions must have type hints

## Test Scenarios
# Optional — if omitted, AI generates test cases from requirements
# Name must exactly match the test function the AI will create
- name: test_add_two_integers
  input: add(2, 3)
  expected: "5"

- name: test_subtract_gives_negative
  input: subtract(3, 5)
  expected: "-2"

- name: test_divide_by_zero_raises
  input: divide(10, 0)
  expected: raises ValueError

## Edge Cases
# Optional — AI always auto-discovers more beyond this list
- name: test_divide_float_result
  input: divide(1, 3)
  expected: 0.3333333333333333
  rationale: integer division must not truncate — must return float
```

**Requirement priorities:**

| Priority | Meaning |
|----------|---------|
| `[MUST]` | Required. Must have at least one test. PR blocked if missing. |
| `[SHOULD]` | Expected. Tested but not PR-blocking. |
| `[COULD]` | Nice to have. AI may include it. |

---

### YAML Spec

```yaml
name: calculator
language: python
title: Calculator
description: A basic four-operation calculator.

requirements:
  - description: support addition of two numbers
    priority: must
  - description: raise ValueError when dividing by zero
    priority: must
  - description: return float for division results
    priority: should

constraints:
  - Standard library only
  - All functions must have type hints

test_scenarios:
  - name: test_add_two_integers
    input: "add(2, 3)"
    expected: "5"

edge_cases:
  - name: test_divide_by_zero_raises
    input: "divide(1, 0)"
    expected: "raises ValueError"
    rationale: must guard against zero divisor
```

---

### AI Output Format

Every AI response includes a **Coverage Check** table before the code:

```
## Assumptions:
- Interpreted "raise" as raise ValueError (not return None)

## Coverage Check:
| Requirement              | Covered by     | Test function             |
|--------------------------|----------------|---------------------------|
| [MUST] addition          | add()          | test_add_two_integers     |
| [MUST] divide by zero    | divide() guard | test_divide_by_zero_raises|

## FILE: test_calculator.py
...

## FILE: calculator.py
...
```

If any `[MUST]` row has no test function — it is a spec violation caught before running.

---

## CLI Commands

### `run` — Full pipeline

```bash
python agent.py run --spec .spec-tdd/specs/feature.md

# Flags:
--dry-run         Generate code but skip tests and PR
--no-pr           Run tests but skip PR creation
--verbose         Show full LLM responses and raw test output
--config PATH     Use a specific config.yaml (default: config.yaml)
```

### `parse-only` — Preview spec without generating code

```bash
python agent.py parse-only --spec .spec-tdd/specs/feature.md
# Shows: title, language, requirements, test scenarios, edge cases
# Useful for validating a spec before running the full pipeline
```

### `init` — Set up project structure

```bash
python agent.py init                    # current directory
python agent.py init --path /other/project
```

Creates:
```
.spec-tdd/
├── specs/         ← put your spec files here
├── generated/     ← AI output (add to .gitignore)
├── memory.md      ← project-level corrections (safe to commit)
└── config.yaml    ← project config overrides
```

### `list-specs` — Show all specs in the project

```bash
python agent.py list-specs
python agent.py list-specs --path /other/project
```

### `remember` — Save a correction to memory

```bash
# Correction — hard rule, always applied, no exceptions
python agent.py remember "Python: never use numpy, always stdlib only"
python agent.py remember "Always add type hints to every function"

# Pattern — behavioral guidance learned from past runs (stored with date)
python agent.py remember --pattern "When spec says 'validate', test rejection first"
python agent.py remember --pattern "When parsing input, always test empty string"

# Context — grounding facts about this project
python agent.py remember --context "This project uses FastAPI — all handlers async def"
python agent.py remember --context "Database layer is SQLAlchemy ORM, never raw SQL"

# Global — applies across ALL projects on this machine
python agent.py remember --global "Never use print(), use logging module"
python agent.py remember --global --pattern "Check return types match spec"
python agent.py remember --global --context "Company style: 4 spaces, no tabs"
```

### `check-config` — Validate setup

```bash
python agent.py check-config

# Output example (claude-code provider):
# [PASS] config.yaml loaded
# [PASS] claude CLI found on PATH
# [INFO] Provider: claude-code (uses your Claude Pro/Max plan — no API key needed)
# [PASS] gh CLI found on PATH
# [INFO] Memory: 3 correction(s), 1 pattern(s), 2 context item(s)
# [PASS] All checks passed.
```

---

## Memory — Never Repeat Mistakes

When the AI makes a mistake and you correct it, save that correction.
It is injected into every future prompt automatically — permanently.

```bash
# AI used requests library when you said no third-party packages
python agent.py remember "Python: never import requests, use urllib.request from stdlib"

# Next run — AI sees this before writing a single line:
# === LEARNED CORRECTIONS (HARD RULES) ===
# - Python: never import requests, use urllib.request from stdlib
```

### Memory File Format

Stored in plain Markdown — human-readable, diffable, safe to commit to git:

```markdown
# spec-tdd-agent Memory

## Corrections
<!-- Hard rules — always applied, no exceptions -->
- Python: never import requests, use urllib.request from stdlib
- Always add type hints to every function signature

## Patterns
<!-- Behavioral guidance — applied as strong suggestions -->
- [2026-04-28] When spec says 'validate', test the rejection case first
- [2026-04-29] When parsing user input, always test empty string edge case

## Project Context
<!-- Grounding facts about this project -->
- This project uses FastAPI — all route handlers must be async def
- Database layer uses SQLAlchemy ORM, never raw SQL strings
```

### Memory Scope

| File location | Scope | When to use |
|---------------|-------|-------------|
| `.spec-tdd/memory.md` | This project only | Project-specific rules |
| `./memory.md` | This directory | Standalone usage |
| `~/.spec-tdd-agent/memory.md` | All projects on this machine | Global rules |

Global memory is always loaded first. Project memory is appended on top.
Both are merged per-category before injection.

---

## Language Support

### Web / Scripting

| Language | Spec value | Test framework | Extra file generated | Runner |
|----------|-----------|---------------|---------------------|--------|
| Python | `python` | pytest | — | `pytest` |
| JavaScript | `javascript` | Jest | — | `node` + `npx` |
| TypeScript | `typescript` | Jest | — | `node` + `npx` |
| Node.js | `nodejs` | Jest | `package.json` | `node` + `npx` |
| Ruby | `ruby` | RSpec | `Gemfile` | `ruby` + `bundle` |
| PHP | `php` | PHPUnit | `composer.json` | `php` + `composer` |

### Systems / Compiled

| Language | Spec value | Test framework | Extra file generated | Runner |
|----------|-----------|---------------|---------------------|--------|
| Go | `go` | `testing` | — | `go` |
| Rust | `rust` | built-in `#[cfg(test)]` | — | `cargo` |
| C++ | `cpp` | Google Test | `CMakeLists.txt` | `cmake` + `g++` |
| C# / .NET | `csharp` | xUnit | `.csproj` | `dotnet` |

### JVM

| Language | Spec value | Test framework | Extra file generated | Runner |
|----------|-----------|---------------|---------------------|--------|
| Java | `java` | JUnit 5 | — | `mvn` |
| Kotlin | `kotlin` | JUnit 5 + Gradle | `build.gradle.kts` | `gradle` |
| Scala | `scala` | ScalaTest | `build.sbt` | `sbt` |

### Mobile / Cross-platform

| Language | Spec value | Test framework | Extra file generated | Runner |
|----------|-----------|---------------|---------------------|--------|
| Swift | `swift` | XCTest | `Package.swift` | `swift` |
| Dart / Flutter | `dart` | dart test | `pubspec.yaml` | `dart` |

> The language runner must be installed and on your PATH.
> `python agent.py check-config` reports which runners are found.

---

## GitHub PR Creation

When tests pass, the agent opens a PR automatically.

```yaml
# config.yaml
github:
  repo: "owner/repository-name"   # your GitHub repo
  base_branch: "main"             # PR target branch
  pr_method: "gh_cli"             # gh_cli | api_token
  labels:
    - "tdd-agent"
    - "auto-generated"
```

**Method 1 — `gh` CLI (local development)**

```bash
gh auth login
# set pr_method: "gh_cli" in config.yaml
```

**Method 2 — API token (CI/CD, no gh CLI needed)**

```bash
# .env
GITHUB_TOKEN=ghp_...
# set pr_method: "api_token" in config.yaml
```

Skip PR creation entirely with `--no-pr`:
```bash
python agent.py run --spec feature.md --no-pr
```

---

## Using With Claude Code in Your IDE

This is the most seamless setup if you already use Claude Code in JetBrains,
VS Code, or any other IDE with the Claude Code plugin.

### How the Two Layers Work

```
You type in the IDE chat panel
              ↓
Claude Code (your Pro/Max plan)
  receives your message
              ↓
Claude Code calls an MCP tool
  e.g. run_spec("auth.md")
              ↓
spec-tdd-agent runs in background
  → parses spec
  → calls LLM to generate code      ← uses your Pro plan if provider: "claude-code"
  → runs tests
  → opens PR if tests pass
              ↓
Result returned to IDE chat
```

### Does My Claude Pro / Max Plan Work?

**Yes — completely.** When you set `provider: "claude-code"` in config.yaml, the agent
uses the `claude` CLI you are already logged into. Your Pro/Max subscription covers both
the IDE conversation AND the internal code generation. No API key, no extra billing.

| Setup | IDE conversation | Code generation | Extra cost |
|-------|-----------------|-----------------|------------|
| `provider: "claude-code"` | Pro/Max plan | Pro/Max plan via CLI | **None** |
| `provider: "anthropic"` | Pro/Max plan | Anthropic API | ~$0.05/run |
| Ollama locally | Pro/Max plan | Local model | None |

---

### Step-by-Step IDE Setup

#### Step 1 — Install and log in to Claude Code CLI

```bash
# Install (skip if already installed — check with: claude --version)
npm install -g @anthropic-ai/claude-code

# Log in with your Anthropic account
claude login
```

#### Step 2 — Clone the agent

```bash
git clone https://github.com/your-org/spec-tdd-agent.git ~/tools/spec-tdd-agent
cd ~/tools/spec-tdd-agent
pip install -r requirements.txt
```

#### Step 3 — Verify the setup

```bash
python agent.py check-config
# Should show: [PASS] claude CLI found on PATH
```

#### Step 4 — Register as an MCP server (one-time global setup)

Edit `~/.claude/settings.json` (create if it doesn't exist):

```json
{
  "mcpServers": {
    "spec-tdd-agent": {
      "command": "python",
      "args": ["/home/you/tools/spec-tdd-agent/mcp_server.py"]
    }
  }
}
```

> **Windows:** use forward slashes or escaped backslashes in the path:
> `"C:/Users/you/tools/spec-tdd-agent/mcp_server.py"`

No IDE restart needed. Claude Code picks this up on the next conversation.

#### Step 5 — Open your project and start using it

Open any project in your IDE. Claude Code automatically reads:
- `CLAUDE.md` in the project root → your 6 coding rules are silently active
- `.spec-tdd/memory.md` → all past corrections are silently injected

Then just talk to Claude Code in the chat panel:

```
You:    "set up spec-tdd in this project"
Claude: → creates .spec-tdd/ structure ✓

You:    "build a user signup validator"
Claude: → runs full pipeline, opens PR ✓

You:    "the AI used global state, remember not to do that"
Claude: → saves to memory permanently ✓

You:    "list my specs"
Claude: → shows all specs in .spec-tdd/specs/ ✓

You:    "what rules are loaded for this project?"
Claude: → shows all corrections, patterns, context ✓
```

You never leave the IDE. You never open a terminal.

---

### Available MCP Tools

| Tool | Example phrase | What it does |
|------|---------------|-------------|
| `run_spec` | "run the auth spec" / "build the calculator feature" | Full pipeline: parse → generate → test → fix → PR |
| `list_specs` | "list my specs" / "what specs do I have?" | Show all specs in `.spec-tdd/specs/` |
| `remember` | "remember: never use global state" | Save correction / pattern / context to memory |
| `show_memory` | "what do you remember?" / "show loaded rules" | Display all memory entries for this project |
| `init_project` | "set up spec-tdd here" / "initialise the agent" | Create `.spec-tdd/` directory structure |

---

### Cursor Integration

```bash
# Start the MCP server in SSE mode
python mcp_server.py --port 8000

# Connect Cursor to:
# http://localhost:8000/sse
```

---

## Per-Project Structure

After running `python agent.py init`, your project has:

```
your-project/
├── CLAUDE.md                  ← commit this — rules auto-loaded in any IDE
├── .spec-tdd/
│   ├── specs/                 ← your spec files (.md or .yaml)
│   │   ├── feature-a.md
│   │   └── feature-b.yaml
│   ├── memory.md              ← commit this — corrections survive forever
│   ├── config.yaml            ← commit this — project-specific config
│   └── generated/             ← add to .gitignore — AI output
│       └── feature-a/
│           ├── feature_a.py
│           └── test_feature_a.py
└── src/, tests/, ...          ← your existing codebase
```

**Recommended `.gitignore` additions:**
```
.spec-tdd/generated/
.env
```

**Config priority** (lowest → highest):
```
built-in defaults
    → ~/.spec-tdd-agent/config.yaml   (global)
        → .spec-tdd/config.yaml       (project)
            → CLI flags               (per run)
```

---

## Configuration Reference

```yaml
# config.yaml — full reference

llm:
  # Provider options:
  #   claude-code  No API key. Uses your Claude Pro/Max plan via the claude CLI.
  #                Requires: npm install -g @anthropic-ai/claude-code && claude login
  #   anthropic    Requires ANTHROPIC_API_KEY in .env
  #   openai       Requires OPENAI_API_KEY in .env (or use base_url for local/Groq)
  #   gemini       Requires GEMINI_API_KEY in .env
  provider: "claude-code"

  # Model name for the chosen provider.
  # claude-code: leave as "claude-code" to use plan default, or pin e.g. "claude-sonnet-4-6"
  # anthropic:   claude-sonnet-4-6 | claude-opus-4-6
  # openai:      gpt-4o | gpt-4-turbo | o1-mini
  # gemini:      gemini-1.5-pro | gemini-2.0-flash
  model: "claude-code"

  # Custom endpoint — only applies to provider: "openai"
  # Leave empty ("") for the default OpenAI endpoint.
  # Examples:
  #   Ollama local:  http://localhost:11434/v1
  #   LM Studio:     http://localhost:1234/v1
  #   Groq:          https://api.groq.com/openai/v1
  #   Together AI:   https://api.together.xyz/v1
  base_url: ""

# How many times the AI can attempt to fix failing tests (1-5 recommended)
max_iterations: 3

# Max seconds a single test run is allowed before timeout
timeout_seconds: 60

# Where generated files are written (relative to where you run agent.py)
output_dir: "./generated"

# Print full LLM responses and raw test output
verbose: false

github:
  # Your GitHub repository in "owner/repo" format
  repo: "owner/repository-name"

  # Branch that PRs are opened against
  base_branch: "main"

  # How PRs are created:
  #   gh_cli     — uses the gh CLI tool (requires gh auth login)
  #   api_token  — uses GitHub REST API (requires GITHUB_TOKEN in .env)
  pr_method: "gh_cli"

  # Labels applied to every created PR
  labels:
    - "tdd-agent"
    - "auto-generated"
```

**Environment variables** (set in `.env` at the project root):

```bash
# Only needed when using the corresponding provider
ANTHROPIC_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-...
GEMINI_API_KEY=...
GROQ_API_KEY=gsk_...

# Only needed when pr_method: "api_token"
GITHUB_TOKEN=ghp_...
```

---

## Project Layout

```
spec-tdd-agent/
│
├── agent.py                       # CLI entry point (run, init, remember, etc.)
├── mcp_server.py                  # MCP server — exposes tools to Claude Code / Cursor
├── config.yaml                    # default config (users copy and edit this)
├── .env.example                   # API key template
├── CLAUDE.md                      # portable skill file — 6 rules in plain markdown
├── requirements.txt
│
├── specs/                         # example spec files
│   └── calculator.md
│
├── core/
│   ├── models.py                  # all Pydantic data models
│   ├── config_loader.py           # load config.yaml + env var overrides
│   ├── spec_parser.py             # .md / .yaml → Spec model
│   ├── code_generator.py          # call LLM provider, parse response
│   ├── test_runner.py             # run tests for any language, parse results
│   ├── pr_creator.py              # open GitHub PR via gh CLI or API token
│   ├── orchestrator.py            # main loop: generate → test → fix → PR
│   ├── memory.py                  # load/save corrections, patterns, context
│   ├── project.py                 # per-project .spec-tdd/ directory management
│   └── providers/
│       ├── base.py                # LLMProvider abstract base class
│       ├── claude_code_provider.py  # uses claude CLI — no API key, Pro/Max plan
│       ├── anthropic_provider.py  # Anthropic SDK (ANTHROPIC_API_KEY)
│       ├── openai_provider.py     # OpenAI SDK + any OpenAI-compatible endpoint
│       ├── gemini_provider.py     # Google Generative AI SDK
│       └── factory.py            # instantiates the right provider from config
│
├── prompts/
│   ├── system_prompt.py           # 6 rules + memory injection + coverage check format
│   └── fix_prompt.py              # fix-iteration prompts with failure context
│
├── .claude-plugin/
│   ├── plugin.json                # Claude Code plugin registration
│   └── marketplace.json           # marketplace listing metadata
│
└── .cursor/
    └── rules/
        └── spec-tdd-rules.mdc     # Cursor rule file — 6 rules auto-applied
```

---

## Adding a New Language

Need a language not in the table above? It requires editing **4 files**.
Everything else (spec parsing, memory, fix loop, PR creation) works automatically.

> The plugin directory is wherever you cloned spec-tdd-agent.

---

### Step 1 — `core/models.py` — Register the enum value

```python
class Language(str, Enum):
    ...
    SWIFT = "swift"    # ← add your language (lowercase, no spaces)
```

The value (`"swift"`) is what users write in their spec files under `language:`.

---

### Step 2 — `core/spec_parser.py` — Add auto-detection keywords

```python
for lang, tokens in (
    ...
    ("swift", ["swift"]),    # ← add detection tokens
):
```

Multiple aliases are fine: `("csharp", ["c#", "csharp", ".net", "dotnet"])`.
Put more specific tokens before shorter ones to avoid false matches.

---

### Step 3 — `core/test_runner.py` — Configure the runner (4 sub-steps)

**3a. Add run command:**
```python
RUNNER_CONFIG = {
    ...
    Language.SWIFT: {
        "cmd": "swift test",
        "binary": "swift",       # binary checked with `which`
    },
}
```

**3b. Set working directory** if the runner must run from the project folder:
```python
_cwd_languages = (
    Language.GO, Language.RUST, Language.JAVA, Language.KOTLIN,
    Language.SWIFT,    # ← add if needed
)
```

**3c. Parse test counts:**
```python
if language == Language.SWIFT:
    # "Executed 5 tests, with 0 failures"
    total  = _re_int(r"Executed (\d+) tests?", stdout)
    failed = _re_int(r"with (\d+) failures?", stdout)
    passed = total - failed
    return max(passed, 0), failed, total
```

**3d. Extract failure summary** (fed to AI when fixing):
```python
elif language == Language.SWIFT:
    relevant = [l for l in combined.splitlines()
                if re.search(r"error:|FAILED|XCTAssert|\.swift:\d+", l)]
    summary = "\n".join(relevant)
```

---

### Step 4 — `prompts/system_prompt.py` — Tell AI how to name files

Add a line in the `=== PLACEMENT NOTES ===` section:
```
  swift  → XCTest  | FeatureTests.swift  +  Feature.swift  +  Package.swift
```

If your language needs an extra build file, add it to `build_initial_user_message`:
```python
Language.SWIFT: ("Package.swift", "Swift Package Manager manifest"),
```

---

### Verify

```bash
python agent.py parse-only --spec my-swift-spec.md   # Language: swift
python agent.py check-config                          # [PASS] swift found on PATH
python agent.py run --spec my-swift-spec.md --no-pr  # [PASS] All X tests passed
```

---

### Full Example — Adding Ruby / RSpec

**`core/models.py`:** `RUBY = "ruby"`

**`core/spec_parser.py`:** `("ruby", ["ruby"]),`

**`core/test_runner.py`:**
```python
# RUNNER_CONFIG
Language.RUBY: {
    "cmd": "bundle exec rspec {test_file} --format documentation --no-color",
    "binary": "ruby",
},

# _parse_test_counts
if language == Language.RUBY:
    total  = _re_int(r"(\d+) examples?", stdout)
    failed = _re_int(r"(\d+) failures?", stdout)
    return max(total - failed, 0), failed, total

# _extract_failure_summary
elif language == Language.RUBY:
    relevant = [l for l in combined.splitlines()
                if re.search(r"Failure|Error|expected|\.rb:\d+", l)]
    summary = "\n".join(relevant)
```

**`prompts/system_prompt.py`:**
```
  ruby  → RSpec  | feature_spec.rb  +  feature.rb  +  Gemfile
```

---

## Troubleshooting

### `[FAIL] claude CLI not found on PATH`
```bash
npm install -g @anthropic-ai/claude-code
claude login
```

### `[FAIL] ANTHROPIC_API_KEY is not set`
Either switch to `provider: "claude-code"` in config.yaml, or add the key to `.env`.

### `[WARN] pytest not found on PATH`
Install the test runner for your language:
```bash
pip install pytest          # Python
npm install -g jest         # JavaScript / TypeScript / Node.js
brew install golang         # Go
curl https://sh.rustup.rs | sh  # Rust
```

### `Language: unknown` when parsing spec
The language was not detected. Either add `language: yourvalue` to the spec front matter,
or add a detection keyword in `core/spec_parser.py`.

### Tests pass locally but agent says they fail
Increase `timeout_seconds` in config.yaml. First run may be slow (dependency installs).

### Agent keeps repeating the same mistake
```bash
python agent.py remember "your correction here"
# Verify it was saved:
cat .spec-tdd/memory.md
```

### MCP tools not appearing in Claude Code
Check `~/.claude/settings.json` has the correct absolute path to `mcp_server.py`.
Run `python mcp_server.py` manually in a terminal to confirm it starts without errors.

### PR creation fails with `gh_cli` method
```bash
gh auth login
gh auth status   # should show: Logged in to github.com
```

---

## FAQ

**Do I need a paid Claude plan?**
No. You can use Ollama (free, local) or Groq (free cloud tier) with no account required.
A paid plan (Pro/Max) or API key gives you better model quality.

**Does Claude Pro / Claude.ai work directly?**
Claude.ai (the website) does not provide API access. However, if you have Claude Code
CLI installed and logged in with your Pro/Max account, set `provider: "claude-code"` and
no API key is needed — the agent uses your subscription automatically.

**Can I use this without GitHub?**
Yes. Use `--no-pr` to skip PR creation entirely. Generated files are written to
`.spec-tdd/generated/` and you can do whatever you want with them.

**Is the generated code added to my codebase automatically?**
No. Code is written to `.spec-tdd/generated/feature-name/`. Review it, then copy or
move it to your codebase manually. If you use `--no-pr`, nothing touches your git repo.

**Can multiple people on a team share corrections?**
Yes. Commit `.spec-tdd/memory.md` to your repository. Everyone who clones it gets the
same corrections injected automatically. Use `--global` only for personal preferences
that should not be shared.

**What happens if tests fail after max_iterations?**
The agent stops, writes a `run_log.json` with full details to `.spec-tdd/generated/`,
and exits with a non-zero status code. No PR is created. Add a correction with
`agent.py remember` and run again.

**Can I run this in CI/CD?**
Yes. Use `provider: "anthropic"` or `provider: "openai"` with the API key set as a
CI secret. Set `pr_method: "api_token"` and add `GITHUB_TOKEN` as a secret. The agent
exits 0 on success and 1 on failure — standard for CI integration.

**Can I add my own LLM provider?**
Yes. Create `core/providers/myprovider.py` implementing the `LLMProvider` base class
(one method: `complete(system, user) -> str`), then add a branch in
`core/providers/factory.py`. No other files need to change.
