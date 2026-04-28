from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

_SPEC_TDD_DIR = ".spec-tdd"

_MEMORY_TEMPLATE = """\
# spec-tdd-agent Memory

## Corrections
<!-- Hard rules — always applied, no exceptions -->

## Patterns
<!-- Learned from past runs — behavioral guidance -->

## Project Context
<!-- Project-specific facts injected as grounding context -->
"""

_CONFIG_TEMPLATE = """\
# .spec-tdd/config.yaml — project-level overrides
# Values here override ~/.spec-tdd-agent/config.yaml (global defaults).
# Leave empty to inherit everything from global config.

# llm:
#   provider: "anthropic"
#   model: "claude-sonnet-4-6"

# max_iterations: 3
# timeout_seconds: 60
"""


@dataclass
class ProjectDirs:
    root: Path
    specs_dir: Path
    memory_path: Path
    config_path: Path
    generated_dir: Path


def find_project_root(start: Path) -> Path | None:
    """
    Walk up the directory tree from `start` looking for a `.spec-tdd/` directory.
    Returns the directory that contains `.spec-tdd/`, or None if not found.
    """
    current = start.resolve()
    while True:
        if (current / _SPEC_TDD_DIR).is_dir():
            return current
        parent = current.parent
        if parent == current:
            return None
        current = parent


def get_project_dirs(project_root: Path) -> ProjectDirs:
    """Return all well-known paths under a project's .spec-tdd/ directory."""
    base = project_root / _SPEC_TDD_DIR
    return ProjectDirs(
        root=project_root,
        specs_dir=base / "specs",
        memory_path=base / "memory.md",
        config_path=base / "config.yaml",
        generated_dir=base / "generated",
    )


def init_project(path: Path) -> ProjectDirs:
    """
    Create the .spec-tdd/ directory structure inside `path`.
    Creates: specs/, generated/, memory.md template, config.yaml template.
    Idempotent — safe to call on an already-initialised project.
    """
    dirs = get_project_dirs(path)
    dirs.specs_dir.mkdir(parents=True, exist_ok=True)
    dirs.generated_dir.mkdir(parents=True, exist_ok=True)

    if not dirs.memory_path.exists():
        dirs.memory_path.write_text(_MEMORY_TEMPLATE, encoding="utf-8")

    if not dirs.config_path.exists():
        dirs.config_path.write_text(_CONFIG_TEMPLATE, encoding="utf-8")

    return dirs


def list_specs(project_root: Path) -> list[Path]:
    """
    Return all .md and .yaml spec files under .spec-tdd/specs/.
    Returns empty list if the directory does not exist.
    """
    specs_dir = project_root / _SPEC_TDD_DIR / "specs"
    if not specs_dir.is_dir():
        return []
    return sorted(
        p for p in specs_dir.iterdir()
        if p.suffix in (".md", ".yaml", ".yml") and p.is_file()
    )
