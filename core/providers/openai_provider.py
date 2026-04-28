from __future__ import annotations

import os

from core.providers.base import LLMProvider


class OpenAIProvider(LLMProvider):
    """
    Wraps the openai SDK.

    When base_url is set (e.g. Ollama, LM Studio, Groq), the API key becomes
    optional — a dummy value is used for local endpoints that don't need auth.
    When base_url is empty, OPENAI_API_KEY is required as normal.
    """

    def __init__(self, model: str, base_url: str = "") -> None:
        import openai  # local import keeps SDK optional until instantiation

        api_key = os.environ.get("OPENAI_API_KEY")

        if base_url:
            # Custom endpoint (Ollama, LM Studio, Groq, etc.)
            # Local endpoints don't need a real key — use a placeholder.
            api_key = api_key or "local"
        else:
            if not api_key:
                raise SystemExit(
                    "[ERROR] OPENAI_API_KEY environment variable is not set.\n"
                    "Set it in your shell or in a .env file."
                )

        self._model = model
        self._client = openai.OpenAI(
            api_key=api_key,
            base_url=base_url if base_url else None,
        )

    def complete(self, system: str, user: str) -> str:
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                max_tokens=8096,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            )
            return response.choices[0].message.content
        except Exception as e:
            raise RuntimeError(f"[OpenAI] API call failed: {e}") from e
