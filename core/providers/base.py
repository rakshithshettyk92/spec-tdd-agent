from __future__ import annotations

from abc import ABC, abstractmethod


class LLMProvider(ABC):
    """
    Abstract base for all LLM provider implementations.

    Each concrete provider handles its own API client construction,
    key validation, and error translation.

    Callers only interact with complete(system, user) -> str.
    """

    @abstractmethod
    def complete(self, system: str, user: str) -> str:
        """
        Send a system + user message pair and return the text response.

        Args:
            system: System prompt string.
            user:   User message string.

        Returns:
            The model's text reply as a plain string.

        Raises:
            RuntimeError: On any API error (auth, rate limit, etc.).
                          Each provider normalises its SDK exception into RuntimeError
                          with a message that includes the provider name.
        """
