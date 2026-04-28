from __future__ import annotations

import os
from pathlib import Path

import yaml
from pydantic import ValidationError

from core.models import AgentConfig


def load_config(config_path: Path = Path("config.yaml")) -> AgentConfig:
    """
    Read config.yaml, merge ANTHROPIC_API_KEY and GITHUB_TOKEN env vars,
    return validated AgentConfig.

    Raises FileNotFoundError if config_path does not exist.
    Raises SystemExit with clear message if schema validation fails.
    """
    if not config_path.exists():
        raise FileNotFoundError(
            f"Config file not found: {config_path}\n"
            "Copy config.yaml from the project root and fill in your values."
        )

    with open(config_path) as f:
        raw = yaml.safe_load(f) or {}

    raw = _merge_env_overrides(raw)

    try:
        return AgentConfig(**raw)
    except ValidationError as e:
        # Format pydantic errors into human-readable lines
        lines = ["[ERROR] config.yaml validation failed:"]
        for err in e.errors():
            loc = " -> ".join(str(x) for x in err["loc"])
            lines.append(f"  {loc}: {err['msg']}")
        raise SystemExit("\n".join(lines)) from None


def _merge_env_overrides(raw: dict) -> dict:
    """
    - Backward-compat: if old `claude_model:` key exists without `llm:`, migrate it.
    - Inject GITHUB_TOKEN from environment into the github section.
    API keys (ANTHROPIC_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY) are read directly
    by each provider class from os.environ — no injection needed here.
    """
    # Backward compatibility: old config.yaml used claude_model at top level
    if "claude_model" in raw and "llm" not in raw:
        raw["llm"] = {
            "provider": "anthropic",
            "model": raw.pop("claude_model"),
        }

    github_token = os.environ.get("GITHUB_TOKEN")
    if github_token:
        github_section = raw.setdefault("github", {})
        github_section["token"] = github_token

    return raw
