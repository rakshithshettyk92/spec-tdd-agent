#!/usr/bin/env python3
"""
spec-tdd-agent — Generate, test, and ship code from a spec file.

Usage:
    python agent.py run --spec specs/calculator.md
    python agent.py run --spec specs/calculator.md --dry-run
    python agent.py run --spec specs/calculator.md --no-pr
    python agent.py parse-only --spec specs/calculator.md
    python agent.py check-config
    python agent.py remember "Python: always use type hints on every function"
    python agent.py remember --global "Never use print() for logging, use logging module"
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import click

# Load .env file if python-dotenv is available (optional convenience)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


@click.group()
def cli() -> None:
    """Spec-Driven TDD Agent — generate, test, and ship code from a spec."""


@cli.command()
@click.option(
    "--spec",
    required=True,
    type=click.Path(exists=True),
    help="Path to the spec file (.md or .yaml)",
)
@click.option(
    "--config",
    default="config.yaml",
    show_default=True,
    type=click.Path(),
    help="Path to config.yaml",
)
@click.option(
    "--dry-run",
    is_flag=True,
    default=False,
    help="Generate code but skip tests and PR creation",
)
@click.option(
    "--no-pr",
    is_flag=True,
    default=False,
    help="Run tests but skip PR creation",
)
@click.option(
    "--verbose",
    is_flag=True,
    default=False,
    help="Show full LLM responses and raw test output",
)
def run(spec: str, config: str, dry_run: bool, no_pr: bool, verbose: bool) -> None:
    """Parse spec, generate code + tests, run tests, fix on failure, open PR."""
    from core.config_loader import load_config
    from core.spec_parser import parse_spec
    from core.orchestrator import run as orchestrate

    cfg = load_config(Path(config))
    if verbose:
        cfg.verbose = True

    parsed_spec = parse_spec(Path(spec))

    click.echo(f"[INFO] Spec: {parsed_spec.title}")
    click.echo(f"[INFO] Language: {parsed_spec.language.value}")
    click.echo(f"[INFO] Requirements: {len(parsed_spec.requirements)}")
    if parsed_spec.test_scenarios:
        click.echo(f"[INFO] Test scenarios: {len(parsed_spec.test_scenarios)}")
    click.echo(f"[INFO] Provider: {cfg.llm.provider}/{cfg.llm.model}")
    click.echo(f"[INFO] Output dir: {cfg.output_dir / parsed_spec.name}")

    agent_run = orchestrate(parsed_spec, cfg, dry_run=dry_run, no_pr=no_pr)

    sys.exit(0 if agent_run.success else 1)


@cli.command(name="parse-only")
@click.option(
    "--spec",
    required=True,
    type=click.Path(exists=True),
    help="Path to the spec file (.md or .yaml)",
)
def parse_only(spec: str) -> None:
    """Parse and display spec without generating code. Useful for validating specs."""
    from core.spec_parser import parse_spec

    parsed = parse_spec(Path(spec))

    click.echo(f"\nSpec: {parsed.title}")
    click.echo(f"Name: {parsed.name}")
    click.echo(f"Language: {parsed.language.value}")
    click.echo(f"\nDescription:\n  {parsed.description[:200]}")
    click.echo(f"\nRequirements ({len(parsed.requirements)}):")
    for r in parsed.requirements:
        click.echo(f"  [{r.priority.upper()}] {r.description}")
    if parsed.constraints:
        click.echo(f"\nConstraints ({len(parsed.constraints)}):")
        for c in parsed.constraints:
            click.echo(f"  - {c}")
    if parsed.test_scenarios:
        click.echo(f"\nTest Scenarios ({len(parsed.test_scenarios)}) [executable spec]:")
        for s in parsed.test_scenarios:
            click.echo(f"  {s.name}")
            click.echo(f"    call:     {s.input}")
            click.echo(f"    expects:  {s.expected}")
    if parsed.edge_cases:
        click.echo(f"\nEdge Cases ({len(parsed.edge_cases)}) [+ AI auto-discovers more]:")
        for ec in parsed.edge_cases:
            click.echo(f"  {ec.name}")
            click.echo(f"    call:     {ec.input}")
            click.echo(f"    expects:  {ec.expected}")
            if ec.rationale:
                click.echo(f"    why:      {ec.rationale}")
    click.echo()


@cli.command(name="check-config")
@click.option(
    "--config",
    default="config.yaml",
    show_default=True,
    type=click.Path(),
    help="Path to config.yaml",
)
def check_config(config: str) -> None:
    """Validate config.yaml and check environment variables."""
    from core.config_loader import load_config

    errors = []
    warnings = []

    # Check config.yaml
    try:
        cfg = load_config(Path(config))
        click.echo(f"[PASS] config.yaml loaded: {config}")
        click.echo(f"       Provider: {cfg.llm.provider}")
        click.echo(f"       Model: {cfg.llm.model}")
        click.echo(f"       PR method: {cfg.github.pr_method.value}")
        click.echo(f"       Max iterations: {cfg.max_iterations}")
    except (FileNotFoundError, SystemExit) as e:
        click.echo(f"[FAIL] config.yaml: {e}")
        sys.exit(1)

    # Check API key / CLI for the configured provider
    if cfg.llm.provider.lower() == "claude-code":
        _check_claude_code_cli(errors)
    else:
        _check_provider_key(cfg.llm.provider, errors, cfg.llm.base_url)

    # Check GitHub credentials
    from core.models import PRMethod
    if cfg.github.pr_method == PRMethod.API_TOKEN:
        if cfg.github.token:
            click.echo("[PASS] GitHub token is set")
        else:
            errors.append("GITHUB_TOKEN is required for api_token PR method")
            click.echo("[FAIL] GITHUB_TOKEN is not set (required for api_token method)")
    else:
        if shutil.which("gh"):
            click.echo("[PASS] gh CLI found on PATH")
        else:
            warnings.append("gh CLI not found — required for gh_cli PR method")
            click.echo("[WARN] gh CLI not found on PATH")

    # Check memory
    from core.memory import load_memory_structured
    mem = load_memory_structured()
    total_mem = len(mem.corrections) + len(mem.patterns) + len(mem.project_context)
    if total_mem:
        click.echo(
            f"[INFO] Memory: {len(mem.corrections)} correction(s), "
            f"{len(mem.patterns)} pattern(s), "
            f"{len(mem.project_context)} context item(s)"
        )
    else:
        click.echo("[INFO] Memory: empty (use 'remember' to add corrections, patterns, context)")

    if warnings:
        click.echo(f"\n{len(warnings)} warning(s):")
        for w in warnings:
            click.echo(f"  - {w}")

    if errors:
        click.echo(f"\n{len(errors)} error(s) found. Fix them before running.")
        sys.exit(1)
    else:
        click.echo("\n[PASS] All checks passed.")


@cli.command(name="remember")
@click.argument("correction")
@click.option(
    "--global",
    "use_global",
    is_flag=True,
    default=False,
    help="Save to global memory (~/.spec-tdd-agent/memory.md) instead of local",
)
@click.option(
    "--pattern",
    "as_pattern",
    is_flag=True,
    default=False,
    help="Save as a behavioral pattern (guidance) rather than a hard rule",
)
@click.option(
    "--context",
    "as_context",
    is_flag=True,
    default=False,
    help="Save as project context (grounding fact about this codebase)",
)
def remember(correction: str, use_global: bool, as_pattern: bool, as_context: bool) -> None:
    """
    Save a correction, pattern, or context item to memory.

    Corrections (default) are hard rules — always applied, no exceptions.
    Patterns (--pattern) are behavioral guidance from past runs.
    Context (--context) are grounding facts about the project.

    Examples:

      python agent.py remember "Python: never use numpy, always stdlib only"

      python agent.py remember --global "Always add type hints to every function"

      python agent.py remember --pattern "When spec says validate, test rejection first"

      python agent.py remember --context "This project uses FastAPI — all handlers async"
    """
    from core.memory import save_correction, save_pattern, save_project_context

    global_dir = Path.home() / ".spec-tdd-agent" if use_global else None
    if use_global and global_dir:
        global_dir.mkdir(parents=True, exist_ok=True)

    if as_pattern:
        saved_path = save_pattern(correction, project_root=global_dir)
        category = "pattern"
    elif as_context:
        saved_path = save_project_context(correction, project_root=global_dir)
        category = "project context"
    else:
        saved_path = save_correction(correction, project_root=global_dir)
        category = "correction"

    scope = "global" if use_global else "local"
    click.echo(f"[INFO] Saved {category} to {scope} memory: {saved_path}")
    click.echo(f"[INFO] Entry: {correction}")
    click.echo("[INFO] This will be injected into all future generation prompts.")


@cli.command(name="init")
@click.option(
    "--path",
    default=".",
    show_default=True,
    type=click.Path(),
    help="Project directory to initialise (default: current directory)",
)
def init(path: str) -> None:
    """Create the .spec-tdd/ directory structure in the current (or given) project."""
    from core.project import init_project

    project_path = Path(path).resolve()
    dirs = init_project(project_path)

    click.echo(f"[PASS] Initialised .spec-tdd/ in: {project_path}")
    click.echo(f"       specs/    → {dirs.specs_dir}")
    click.echo(f"       generated/→ {dirs.generated_dir}")
    click.echo(f"       memory.md → {dirs.memory_path}")
    click.echo(f"       config.yaml → {dirs.config_path}")
    click.echo("")
    click.echo("[INFO] Put your spec files (.md or .yaml) in .spec-tdd/specs/")
    click.echo("[INFO] Add .spec-tdd/generated/ to your .gitignore")


@cli.command(name="list-specs")
@click.option(
    "--path",
    default=".",
    show_default=True,
    type=click.Path(),
    help="Project directory to search (default: current directory)",
)
def list_specs(path: str) -> None:
    """List all spec files in the project's .spec-tdd/specs/ directory."""
    from core.project import find_project_root, list_specs as _list_specs

    start = Path(path).resolve()
    root = find_project_root(start)
    if root is None:
        click.echo(
            "[WARN] No .spec-tdd/ directory found. Run 'python agent.py init' first."
        )
        return

    specs = _list_specs(root)
    if not specs:
        click.echo(f"[INFO] No spec files found in {root / '.spec-tdd' / 'specs'}")
        click.echo("[INFO] Add .md or .yaml spec files to that directory.")
        return

    click.echo(f"[INFO] Specs in {root / '.spec-tdd' / 'specs'} ({len(specs)}):")
    for spec_path in specs:
        click.echo(f"  {spec_path.name}")


def _check_claude_code_cli(errors: list) -> None:
    """Verify the claude CLI is installed and reachable on PATH."""
    if shutil.which("claude"):
        click.echo("[PASS] claude CLI found on PATH")
        click.echo("[INFO] Provider: claude-code (uses your Claude Pro/Max plan — no API key needed)")
    else:
        errors.append(
            "claude CLI not found on PATH. "
            "Install: npm install -g @anthropic-ai/claude-code  then: claude login"
        )
        click.echo("[FAIL] claude CLI not found on PATH")
        click.echo("       Install: npm install -g @anthropic-ai/claude-code")
        click.echo("       Login:   claude login")


def _check_provider_key(provider: str, errors: list, base_url: str = "") -> None:
    """Verify the correct API key env var is set for the configured provider.
    When base_url is set for openai, the key is optional (local endpoints)."""
    key_map = {
        "anthropic": "ANTHROPIC_API_KEY",
        "openai": "OPENAI_API_KEY",
        "gemini": "GEMINI_API_KEY",
    }
    env_var = key_map.get(provider.lower())
    if env_var is None:
        errors.append(f"Unknown provider '{provider}' — cannot validate API key")
        click.echo(f"[WARN] Unknown provider: {provider}")
        return

    if provider.lower() == "openai" and base_url:
        # Local or custom endpoint — key is optional
        if os.environ.get(env_var):
            click.echo(f"[PASS] {env_var} is set")
        else:
            click.echo(f"[INFO] {env_var} not set — using local endpoint ({base_url})")
        return

    if os.environ.get(env_var):
        click.echo(f"[PASS] {env_var} is set")
    else:
        errors.append(f"{env_var} is not set")
        click.echo(f"[FAIL] {env_var} is not set")


if __name__ == "__main__":
    cli()
