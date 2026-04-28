from __future__ import annotations

import datetime
from pathlib import Path

from core.models import MemoryData

_GLOBAL_MEMORY_DIR = Path.home() / ".spec-tdd-agent"
_GLOBAL_MEMORY_FILE = _GLOBAL_MEMORY_DIR / "memory.md"
_LOCAL_MEMORY_FILE = Path("memory.md")

_MEMORY_TEMPLATE = """\
# spec-tdd-agent Memory

## Corrections
<!-- Hard rules — always applied, no exceptions -->

## Patterns
<!-- Learned from past runs — behavioral guidance -->

## Project Context
<!-- Project-specific facts injected as grounding context -->
"""


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def load_corrections(project_root: Path | None = None) -> list[str]:
    """
    Load corrections from global and project memory.
    Kept for backward compatibility — prefer load_memory_structured().
    """
    return load_memory_structured(project_root).corrections


def save_correction(text: str, project_root: Path | None = None) -> Path:
    """Append a correction to the ## Corrections section of memory.md."""
    local_path = _resolve_local_path(project_root)
    _ensure_memory_file(local_path)
    _append_to_section(local_path, "Corrections", text)
    return local_path


def save_pattern(text: str, project_root: Path | None = None) -> Path:
    """Append a behavioral pattern (with today's date) to ## Patterns."""
    local_path = _resolve_local_path(project_root)
    _ensure_memory_file(local_path)
    dated = f"[{datetime.date.today()}] {text.strip()}"
    _append_to_section(local_path, "Patterns", dated)
    return local_path


def save_project_context(text: str, project_root: Path | None = None) -> Path:
    """Append a grounding fact to ## Project Context."""
    local_path = _resolve_local_path(project_root)
    _ensure_memory_file(local_path)
    _append_to_section(local_path, "Project Context", text)
    return local_path


def load_memory_structured(project_root: Path | None = None) -> MemoryData:
    """
    Load all three memory categories from global + project memory files.
    Global entries come first; project entries are appended.
    Never raises — missing files silently return empty lists.
    """
    global_data = _load_structured_from_file(_GLOBAL_MEMORY_FILE)
    local_path = _resolve_local_path(project_root)
    local_data = _load_structured_from_file(local_path)

    return MemoryData(
        corrections=global_data.corrections + local_data.corrections,
        patterns=global_data.patterns + local_data.patterns,
        project_context=global_data.project_context + local_data.project_context,
    )


def format_corrections_block(corrections: list[str]) -> str:
    """
    Format a flat corrections list for prompt injection.
    Kept for backward compatibility.
    """
    if not corrections:
        return ""
    lines = [
        "=== LEARNED CORRECTIONS (HARD RULES) ===",
        "",
        "You MUST respect every correction below without exception:",
        "",
    ]
    for c in corrections:
        lines.append(f"- {c}")
    lines.append("")
    return "\n".join(lines)


def format_memory_block(memory: MemoryData) -> str:
    """
    Format all three memory categories into a prompt injection block.
    Omits any section that is empty. Returns "" when all sections are empty.
    """
    parts: list[str] = []

    if memory.corrections:
        lines = [
            "=== LEARNED CORRECTIONS (HARD RULES) ===",
            "",
            "You MUST respect every correction below without exception:",
            "",
        ]
        for c in memory.corrections:
            lines.append(f"- {c}")
        parts.append("\n".join(lines))

    if memory.patterns:
        lines = [
            "=== BEHAVIORAL PATTERNS ===",
            "",
            "These patterns were learned from past runs — apply them as guidance:",
            "",
        ]
        for p in memory.patterns:
            lines.append(f"- {p}")
        parts.append("\n".join(lines))

    if memory.project_context:
        lines = [
            "=== PROJECT CONTEXT (GROUNDING) ===",
            "",
            "These facts describe the project. Use them to ground your implementation:",
            "",
        ]
        for ctx in memory.project_context:
            lines.append(f"- {ctx}")
        parts.append("\n".join(lines))

    if not parts:
        return ""
    return "\n\n".join(parts) + "\n\n"


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _resolve_local_path(project_root: Path | None) -> Path:
    return (project_root / "memory.md") if project_root else _LOCAL_MEMORY_FILE


def _ensure_memory_file(path: Path) -> None:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_MEMORY_TEMPLATE, encoding="utf-8")


def _append_to_section(path: Path, section_name: str, text: str) -> None:
    """Append a bullet item to the named ## section. Creates the section if missing."""
    current = path.read_text(encoding="utf-8")
    bullet = f"- {text.strip()}\n"
    heading = f"## {section_name}"

    if heading in current:
        # Find the section and append before the next ## heading (or EOF)
        lines = current.splitlines(keepends=True)
        insert_at = len(lines)
        in_section = False
        for i, line in enumerate(lines):
            if line.strip().startswith(heading):
                in_section = True
                continue
            if in_section and line.strip().startswith("##"):
                insert_at = i
                break
        # Remove trailing blank lines before insertion point, then add bullet
        while insert_at > 0 and lines[insert_at - 1].strip() == "":
            insert_at -= 1
        lines.insert(insert_at, bullet)
        path.write_text("".join(lines), encoding="utf-8")
    else:
        # Section doesn't exist — append it
        path.write_text(
            current.rstrip() + f"\n\n{heading}\n\n{bullet}",
            encoding="utf-8",
        )


def _load_structured_from_file(path: Path) -> MemoryData:
    """Parse a memory.md file into MemoryData. Never raises."""
    try:
        if not path.exists():
            return MemoryData()
        content = path.read_text(encoding="utf-8")
        return MemoryData(
            corrections=_parse_section(content, "Corrections"),
            patterns=_parse_section(content, "Patterns"),
            project_context=_parse_section(content, "Project Context"),
        )
    except Exception:
        return MemoryData()


def _parse_section(content: str, section_name: str) -> list[str]:
    """
    Extract bullet items from a named ## section.
    Returns [] if section is absent or has no bullets.
    """
    heading = f"## {section_name}"
    lines = content.splitlines()
    items: list[str] = []
    in_section = False

    for line in lines:
        stripped = line.strip()
        if stripped.startswith(heading):
            in_section = True
            continue
        if in_section and stripped.startswith("##"):
            break
        if in_section and stripped.startswith("- "):
            items.append(stripped[2:].strip())

    return [item for item in items if item]
