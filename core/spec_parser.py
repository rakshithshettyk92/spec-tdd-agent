from __future__ import annotations

import re
from pathlib import Path

import yaml

from core.models import EdgeCase, Language, Spec, SpecRequirement, TestScenario


def parse_spec(spec_path: Path) -> Spec:
    """
    Dispatch to _parse_markdown or _parse_yaml based on file extension.
    Returns a validated Spec model.
    """
    spec_path = Path(spec_path).resolve()
    if not spec_path.exists():
        raise FileNotFoundError(f"Spec file not found: {spec_path}")

    suffix = spec_path.suffix.lower()
    if suffix == ".md":
        return _parse_markdown(spec_path)
    elif suffix in (".yaml", ".yml"):
        return _parse_yaml(spec_path)
    else:
        raise ValueError(
            f"Unsupported spec format: '{suffix}'. Use .md or .yaml"
        )


def _parse_markdown(path: Path) -> Spec:
    """
    Parse a Markdown spec file.
    YAML front matter (between --- delimiters) provides metadata.
    Body text provides description and requirements from bullet lists.
    """
    raw_content = path.read_text(encoding="utf-8")
    front_matter: dict = {}
    body = raw_content

    # Extract YAML front matter if present
    fm_match = re.match(r"^---\s*\n(.*?)\n---\s*\n", raw_content, re.DOTALL)
    if fm_match:
        front_matter = yaml.safe_load(fm_match.group(1)) or {}
        body = raw_content[fm_match.end():]

    # Extract title from first # heading or front matter
    title = front_matter.get("title") or _extract_h1(body) or path.stem.replace("-", " ").title()

    # Name: from front matter or slugified title
    name = front_matter.get("name") or slugify(title)

    # Language: from front matter or detected from body text
    lang_str = front_matter.get("language") or detect_language(raw_content)
    language = _parse_language(lang_str)

    # Description: body text stripped of heading and bullet lists
    description = front_matter.get("description") or _extract_description(body)

    # Requirements: from front matter list or bullet items in body
    raw_reqs = front_matter.get("requirements")
    if raw_reqs:
        requirements = _normalize_requirements(raw_reqs)
    else:
        requirements = _extract_requirements_from_markdown(body)

    # Constraints: from front matter list or ## Constraints section
    raw_constraints = front_matter.get("constraints")
    if raw_constraints:
        constraints = [str(c) for c in raw_constraints]
    else:
        constraints = _extract_constraints_from_markdown(body)

    # Test scenarios: from front matter or ## Test Scenarios section
    raw_scenarios = front_matter.get("test_scenarios")
    if raw_scenarios:
        test_scenarios = _normalize_test_scenarios(raw_scenarios)
    else:
        test_scenarios = _extract_test_scenarios_from_markdown(body)

    # Edge cases: from front matter or ## Edge Cases section
    raw_edge = front_matter.get("edge_cases")
    if raw_edge:
        edge_cases = _normalize_edge_cases(raw_edge)
    else:
        edge_cases = _extract_edge_cases_from_markdown(body)

    return Spec(
        name=name,
        title=title,
        language=language,
        description=description,
        requirements=requirements,
        constraints=constraints,
        test_scenarios=test_scenarios,
        edge_cases=edge_cases,
        source_file=path,
        raw_content=raw_content,
    )


def _parse_yaml(path: Path) -> Spec:
    """
    Parse a YAML spec file.
    Expected keys: name, title, language, description, requirements[], constraints[].
    """
    raw_content = path.read_text(encoding="utf-8")
    data = yaml.safe_load(raw_content) or {}

    if not isinstance(data, dict):
        raise ValueError(f"YAML spec must be a mapping (dict), got {type(data).__name__}")

    title = data.get("title") or data.get("name") or path.stem.replace("-", " ").title()
    name = data.get("name") or slugify(title)

    lang_str = data.get("language") or detect_language(raw_content)
    language = _parse_language(lang_str)

    description = data.get("description", "")
    if not description:
        raise ValueError("Spec must include a 'description' field")

    raw_reqs = data.get("requirements", [])
    requirements = _normalize_requirements(raw_reqs)

    constraints = [str(c) for c in data.get("constraints", [])]
    test_scenarios = _normalize_test_scenarios(data.get("test_scenarios", []))
    edge_cases = _normalize_edge_cases(data.get("edge_cases", []))

    return Spec(
        name=name,
        title=title,
        language=language,
        description=str(description).strip(),
        requirements=requirements,
        constraints=constraints,
        test_scenarios=test_scenarios,
        edge_cases=edge_cases,
        source_file=path,
        raw_content=raw_content,
    )


def detect_language(text: str) -> str:
    """
    Scan text for language keywords (case-insensitive).
    Returns the matched language string or 'unknown'.
    """
    text_lower = text.lower()
    # Order matters: more specific tokens before their substrings.
    # E.g. "kotlin" before "java", "typescript" before "javascript",
    #      "nodejs" before "javascript", "c++" before "c#" before "c".
    for lang, tokens in (
        ("typescript",  ["typescript"]),
        ("kotlin",      ["kotlin"]),
        ("nodejs",      ["nodejs", "node.js"]),
        ("javascript",  ["javascript"]),
        ("python",      ["python"]),
        ("go",          ["golang", " go "]),
        ("rust",        ["rust"]),
        ("scala",       ["scala"]),
        ("java",        ["java"]),
        ("swift",       ["swift"]),
        ("dart",        ["dart", "flutter"]),
        ("ruby",        ["ruby"]),
        ("php",         ["php"]),
        ("cpp",         ["c++", "cpp", "c plus plus"]),
        ("csharp",      ["c#", "csharp", "dotnet", ".net", "c sharp"]),
    ):
        if any(t in text_lower for t in tokens):
            return lang
    return "unknown"


def slugify(text: str) -> str:
    """Convert a title string to a lowercase slug."""
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_]+", "-", text)
    text = re.sub(r"-+", "-", text).strip("-")
    return text


def _parse_language(lang_str: str) -> Language:
    """Map a language string to Language enum, defaulting to UNKNOWN."""
    try:
        return Language(lang_str.lower().strip())
    except ValueError:
        return Language.UNKNOWN


def _extract_h1(text: str) -> str:
    """Extract the first # heading from markdown text."""
    match = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
    return match.group(1).strip() if match else ""


def _extract_description(body: str) -> str:
    """
    Extract description: text between the H1 heading and the first ## section.
    Only plain paragraph text is collected; stops at the first section heading.
    """
    lines = []
    past_h1 = False
    for line in body.splitlines():
        stripped = line.strip()
        # Skip the H1 heading, then start collecting
        if stripped.startswith("# ") and not past_h1:
            past_h1 = True
            continue
        # Stop at any ## section heading
        if stripped.startswith("##"):
            break
        # Skip bullet lines
        if stripped.startswith(("-", "*")):
            continue
        lines.append(stripped)

    description = " ".join(line for line in lines if line).strip()
    return description[:1000] if description else "No description provided"


def _extract_requirements_from_markdown(body: str) -> list[SpecRequirement]:
    """
    If a ## Requirements section exists, extract bullets only from that section.
    Otherwise fall back to all bullet items in the body (excluding ## Constraints section).
    """
    # Try to find a ## Requirements section first
    req_match = re.search(
        r"##\s+Requirements\s*\n(.*?)(?=\n##|\Z)", body, re.DOTALL | re.IGNORECASE
    )
    section = req_match.group(1) if req_match else _body_without_constraints(body)

    requirements = []
    for line in section.splitlines():
        stripped = line.strip()
        if stripped.startswith(("- ", "* ")):
            text = stripped[2:].strip()
            if not text:
                continue
            priority = _infer_priority(text)
            requirements.append(SpecRequirement(description=text, priority=priority))
    return requirements


def _body_without_constraints(body: str) -> str:
    """Remove the ## Constraints section from body text."""
    return re.sub(
        r"##\s+Constraints\s*\n.*?(?=\n##|\Z)", "", body, flags=re.DOTALL | re.IGNORECASE
    )


def _extract_constraints_from_markdown(body: str) -> list[str]:
    """
    Find a ## Constraints section and extract its bullet items.
    """
    constraints_match = re.search(
        r"##\s+Constraints\s*\n(.*?)(?=\n##|\Z)", body, re.DOTALL | re.IGNORECASE
    )
    if not constraints_match:
        return []

    section = constraints_match.group(1)
    constraints = []
    for line in section.splitlines():
        stripped = line.strip()
        if stripped.startswith(("- ", "* ")):
            constraints.append(stripped[2:].strip())
    return constraints


def _normalize_requirements(raw: list) -> list[SpecRequirement]:
    """
    Accept requirements as either list of strings or list of dicts
    with 'description' and optional 'priority' keys.
    """
    requirements = []
    for item in raw:
        if isinstance(item, str):
            requirements.append(
                SpecRequirement(description=item, priority=_infer_priority(item))
            )
        elif isinstance(item, dict):
            requirements.append(
                SpecRequirement(
                    description=item.get("description", str(item)),
                    priority=item.get("priority", _infer_priority(item.get("description", ""))),
                )
            )
    return requirements


def _infer_priority(text: str) -> str:
    """Infer priority from MUST/SHOULD/COULD keywords in text."""
    upper = text.upper()
    if "MUST" in upper:
        return "must"
    if "SHOULD" in upper:
        return "should"
    if "COULD" in upper:
        return "could"
    return "must"  # default


def _extract_test_scenarios_from_markdown(body: str) -> list[TestScenario]:
    """
    Find a '## Test Scenarios' section and parse each YAML-style bullet block.

    Each bullet is a mini YAML mapping:
        - name: test_add_two_integers
          input: add(2, 3)
          expected: 5

    Splits on lines that start a new scenario ('- name:').
    Malformed blocks are silently skipped.
    """
    section_match = re.search(
        r"##\s+Test Scenarios\s*\n(.*?)(?=\n##|\Z)", body, re.DOTALL | re.IGNORECASE
    )
    if not section_match:
        return []

    section_text = section_match.group(1)
    # Split on lines that begin a new "- name:" block
    raw_blocks = re.split(r"\n(?=- name:)", section_text.strip())
    scenarios = []
    for block in raw_blocks:
        block = block.strip()
        if not block:
            continue
        try:
            # Each block is a YAML list item ("- name: ... \n  input: ...")
            # yaml.safe_load returns a list with one dict
            parsed = yaml.safe_load(block)
            if isinstance(parsed, list) and parsed:
                data = parsed[0]
            elif isinstance(parsed, dict):
                data = parsed
            else:
                continue
            if isinstance(data, dict) and "name" in data:
                scenarios.append(
                    TestScenario(
                        name=str(data["name"]),
                        input=str(data.get("input", "")),
                        expected=str(data.get("expected", "")),
                    )
                )
        except Exception:
            continue  # Never crash on malformed blocks
    return scenarios


def _normalize_test_scenarios(raw: list) -> list[TestScenario]:
    """
    Accept test_scenarios from a YAML spec as a list of dicts.
    Each dict must have 'name', 'input', 'expected' string fields.
    Silently skips malformed entries.
    """
    scenarios = []
    for item in raw:
        if not isinstance(item, dict) or "name" not in item:
            continue
        try:
            scenarios.append(
                TestScenario(
                    name=str(item["name"]),
                    input=str(item.get("input", "")),
                    expected=str(item.get("expected", "")),
                )
            )
        except Exception:
            continue
    return scenarios


def _extract_edge_cases_from_markdown(body: str) -> list[EdgeCase]:
    """
    Find a '## Edge Cases' section and parse each YAML-style bullet block.
    Same parsing logic as test scenarios. Supports optional 'rationale' field.
    """
    section_match = re.search(
        r"##\s+Edge Cases\s*\n(.*?)(?=\n##|\Z)", body, re.DOTALL | re.IGNORECASE
    )
    if not section_match:
        return []

    section_text = section_match.group(1)
    raw_blocks = re.split(r"\n(?=- name:)", section_text.strip())
    edge_cases = []
    for block in raw_blocks:
        block = block.strip()
        if not block:
            continue
        try:
            parsed = yaml.safe_load(block)
            if isinstance(parsed, list) and parsed:
                data = parsed[0]
            elif isinstance(parsed, dict):
                data = parsed
            else:
                continue
            if isinstance(data, dict) and "name" in data:
                edge_cases.append(
                    EdgeCase(
                        name=str(data["name"]),
                        input=str(data.get("input", "")),
                        expected=str(data.get("expected", "")),
                        rationale=str(data.get("rationale", "")),
                    )
                )
        except Exception:
            continue
    return edge_cases


def _normalize_edge_cases(raw: list) -> list[EdgeCase]:
    """
    Accept edge_cases from a YAML spec as a list of dicts.
    Supports 'name', 'input', 'expected', and optional 'rationale' fields.
    Silently skips malformed entries.
    """
    edge_cases = []
    for item in raw:
        if not isinstance(item, dict) or "name" not in item:
            continue
        try:
            edge_cases.append(
                EdgeCase(
                    name=str(item["name"]),
                    input=str(item.get("input", "")),
                    expected=str(item.get("expected", "")),
                    rationale=str(item.get("rationale", "")),
                )
            )
        except Exception:
            continue
    return edge_cases
