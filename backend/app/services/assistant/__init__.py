from app.core.config import get_settings
from app.services.assistant.base import (
    AssistantAnswer,
    AssistantContext,
    AssistantProvider,
    AssistantProviderError,
)
from app.services.assistant.mock_provider import MockAssistantProvider
from app.services.assistant.openai_provider import OpenAIAssistantProvider


def build_provider() -> AssistantProvider:
    settings = get_settings()
    if settings.ai_provider == "openai_compatible" and settings.ai_api_key.strip():
        return OpenAIAssistantProvider(
            api_base=settings.ai_api_base,
            api_key=settings.ai_api_key,
            model=settings.ai_model,
            timeout_seconds=settings.ai_timeout_seconds,
        )
    return MockAssistantProvider()


__all__ = [
    "AssistantAnswer",
    "AssistantContext",
    "AssistantProvider",
    "AssistantProviderError",
    "MockAssistantProvider",
    "OpenAIAssistantProvider",
    "build_provider",
]
