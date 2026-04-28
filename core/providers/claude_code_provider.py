from __future__ import annotations

import shutil
import subprocess

from core.providers.base import LLMProvider

# Max seconds to wait for the claude CLI to respond
_DEFAULT_TIMEOUT = 180


class ClaudeCodeProvider(LLMProvider):
    """
    Uses the locally-installed `claude` CLI as the LLM backend.

    This means NO separate API key is required — the agent piggybacks on the
    Claude Code session you already have authenticated (Claude Pro / Max / Team).

    Requirements:
        - Claude Code CLI installed:  npm install -g @anthropic-ai/claude-code
        - Logged in:                  claude login
        - (Optional) model override via config: model: "claude-sonnet-4-5" etc.

    How it works:
        Calls `claude --print "<prompt>"` as a subprocess.
        The CLI uses your active OAuth session — same model, same plan, no API key.
    """

    def __init__(self, model: str) -> None:
        if not shutil.which("claude"):
            raise SystemExit(
                "[ERROR] Claude Code CLI not found on PATH.\n"
                "Install it:  npm install -g @anthropic-ai/claude-code\n"
                "Then login:  claude login"
            )
        self._model = model

    def complete(self, system: str, user: str) -> str:
        """
        Send system + user content to the claude CLI and return the response text.

        The CLI does not accept separate --system / --user flags, so we combine
        them with a clear separator that Claude reliably understands.
        """
        # Build a single prompt that preserves the system / user distinction
        combined = (
            f"[SYSTEM INSTRUCTIONS — follow these exactly]\n"
            f"{system}\n\n"
            f"[USER REQUEST]\n"
            f"{user}"
        )

        cmd = ["claude", "--print", combined]

        # Append model flag only when explicitly overridden in config
        # (omitting lets Claude Code use the plan's default model)
        if self._model and self._model != "claude-code":
            cmd += ["--model", self._model]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=_DEFAULT_TIMEOUT,
            )
        except subprocess.TimeoutExpired:
            raise RuntimeError(
                f"[ClaudeCode] claude CLI timed out after {_DEFAULT_TIMEOUT}s.\n"
                "Try increasing timeout_seconds in config.yaml."
            )
        except FileNotFoundError:
            raise RuntimeError(
                "[ClaudeCode] claude CLI not found. "
                "Run: npm install -g @anthropic-ai/claude-code"
            )

        if result.returncode != 0:
            err = result.stderr.strip() or result.stdout.strip()
            raise RuntimeError(
                f"[ClaudeCode] claude CLI exited with code {result.returncode}.\n"
                f"Details: {err[:500]}"
            )

        response = result.stdout.strip()
        if not response:
            raise RuntimeError(
                "[ClaudeCode] claude CLI returned an empty response. "
                "Check that you are logged in: claude login"
            )

        return response
