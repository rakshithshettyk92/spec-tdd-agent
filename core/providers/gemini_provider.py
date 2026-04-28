from __future__ import annotations

import os

from core.providers.base import LLMProvider


class GeminiProvider(LLMProvider):
    """
    Wraps google-generativeai SDK. Reads GEMINI_API_KEY from environment.

    Gemini binds system_instruction at GenerativeModel construction time,
    so a fresh model instance is created per complete() call. This ensures
    the system prompt (which changes between fix iterations) is respected.
    """

    def __init__(self, model: str) -> None:
        import google.generativeai as genai  # local import keeps SDK optional

        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise SystemExit(
                "[ERROR] GEMINI_API_KEY environment variable is not set.\n"
                "Set it in your shell or in a .env file."
            )
        genai.configure(api_key=api_key)
        self._model_id = model
        self._genai = genai

    def complete(self, system: str, user: str) -> str:
        try:
            model = self._genai.GenerativeModel(
                model_name=self._model_id,
                system_instruction=system,
            )
            response = model.generate_content(user)
            return response.text
        except Exception as e:
            raise RuntimeError(f"[Gemini] API call failed: {e}") from e
