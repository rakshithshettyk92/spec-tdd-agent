from __future__ import annotations

from core.models import LLMConfig
from core.providers.base import LLMProvider

_SUPPORTED = ("anthropic", "openai", "gemini", "claude-code")


def get_provider(llm_config: LLMConfig) -> LLMProvider:
    """
    Instantiate and return the correct LLMProvider for the given config.

    Supported providers:
        anthropic   — Anthropic API (requires ANTHROPIC_API_KEY)
        openai      — OpenAI API or any OpenAI-compatible endpoint (Ollama, Groq, etc.)
        gemini      — Google Gemini API (requires GEMINI_API_KEY)
        claude-code — Uses the locally installed `claude` CLI. No API key needed.
                      Requires: npm install -g @anthropic-ai/claude-code && claude login
                      Works with Claude Pro / Max / Team plans.

    Raises:
        SystemExit: On unknown provider name or missing prerequisite.
    """
    provider_name = llm_config.provider.lower().strip()

    if provider_name == "anthropic":
        from core.providers.anthropic_provider import AnthropicProvider
        return AnthropicProvider(llm_config.model)

    if provider_name == "openai":
        from core.providers.openai_provider import OpenAIProvider
        return OpenAIProvider(llm_config.model, llm_config.base_url)

    if provider_name == "gemini":
        from core.providers.gemini_provider import GeminiProvider
        return GeminiProvider(llm_config.model)

    if provider_name == "claude-code":
        from core.providers.claude_code_provider import ClaudeCodeProvider
        return ClaudeCodeProvider(llm_config.model)

    raise SystemExit(
        f"[ERROR] Unknown LLM provider: '{llm_config.provider}'.\n"
        f"Supported providers: {', '.join(_SUPPORTED)}"
    )
