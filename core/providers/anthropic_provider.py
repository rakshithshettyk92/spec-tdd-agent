from __future__ import annotations

import os

from core.providers.base import LLMProvider


class AnthropicProvider(LLMProvider):
    """Wraps the anthropic SDK. Reads ANTHROPIC_API_KEY from environment."""

    def __init__(self, model: str) -> None:
        import anthropic  # local import keeps SDK optional until instantiation

        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise SystemExit(
                "[ERROR] ANTHROPIC_API_KEY environment variable is not set.\n"
                "Set it in your shell or in a .env file."
            )
        self._model = model
        self._client = anthropic.Anthropic(api_key=api_key)

    def complete(self, system: str, user: str) -> str:
        try:
            message = self._client.messages.create(
                model=self._model,
                max_tokens=8096,
                system=system,
                messages=[{"role": "user", "content": user}],
            )
            return message.content[0].text
        except Exception as e:
            raise RuntimeError(f"[Anthropic] API call failed: {e}") from e
