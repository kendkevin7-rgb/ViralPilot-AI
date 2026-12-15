from app.services.ai.base import AdBrief, AIProvider, AIProviderError, GeneratedContent
from app.services.ai.formats import PLATFORM_FORMATS, PlatformFormat, clip_text, format_for
from app.services.ai.mock_provider import MockTemplateProvider
from app.services.ai.openai_provider import OpenAICompatibleProvider, build_provider


def effective_provider() -> AIProvider:
    return build_provider()


__all__ = [
    "AIProvider",
    "AIProviderError",
    "AdBrief",
    "GeneratedContent",
    "MockTemplateProvider",
    "OpenAICompatibleProvider",
    "PLATFORM_FORMATS",
    "PlatformFormat",
    "build_provider",
    "clip_text",
    "effective_provider",
    "format_for",
]
