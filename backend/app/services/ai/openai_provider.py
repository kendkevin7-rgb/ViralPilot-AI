import json
import logging

import httpx

from app.core.config import get_settings
from app.services.ai.base import AdBrief, AIProvider, AIProviderError, GeneratedContent
from app.services.ai.formats import PlatformFormat

logger = logging.getLogger("viralpilot.ai")

SYSTEM_PROMPT = (
    "You are a senior social media copywriter. Write advertising copy for one platform. "
    "Return ONLY a JSON object with keys: headline (string), caption (string), "
    "description (string), cta (string), hashtags (array of strings beginning with #), "
    "script (string or null). Respect the platform character limits and style. "
    "Do not invent prices, discounts, guarantees, awards or statistics. "
    "Only use facts supplied by the user. Do not claim guaranteed virality."
)


def _extract_json(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
        cleaned = cleaned.strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise AIProviderError("The AI provider returned a response that was not valid JSON.")
    try:
        payload = json.loads(cleaned[start : end + 1])
    except json.JSONDecodeError as exc:
        raise AIProviderError("The AI provider returned malformed content.") from exc
    if not isinstance(payload, dict):
        raise AIProviderError("The AI provider returned an unexpected payload.")
    return payload


def _as_text(payload: dict, key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value.strip():
        raise AIProviderError(f"The AI provider omitted required field '{key}'.")
    return value.strip()


def _as_hashtags(payload: dict) -> list[str]:
    value = payload.get("hashtags")
    if isinstance(value, str):
        return value.split()
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return value
    raise AIProviderError("The AI provider returned invalid hashtags.")


class OpenAICompatibleProvider(AIProvider):
    is_mock = False

    def __init__(self, api_base: str, api_key: str, model: str, timeout_seconds: int) -> None:
        self.api_base = api_base.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.name = "openai-compatible"

    def generate(self, brief: AdBrief, fmt: PlatformFormat) -> GeneratedContent:
        user_prompt = (
            f"Platform: {brief.platform.value} ({fmt.label}). Style guidance: {fmt.style}\n"
            f"Maximum headline length: {fmt.max_headline} characters.\n"
            f"Maximum caption length: {fmt.max_caption} characters.\n"
            f"Maximum description length: {fmt.max_description} characters.\n"
            f"Maximum CTA length: {fmt.max_cta} characters.\n"
            f"Maximum hashtags: {fmt.max_hashtags}.\n"
            f"Video script required: {'yes' if fmt.supports_script else 'no'}.\n\n"
            f"Business: {brief.organization_name}\n"
            f"Product: {brief.product_name}\n"
            f"Product description: {brief.product_description}\n"
            f"Price: {brief.price or 'not provided'}\n"
            f"Promotion: {brief.promotion or 'none'}\n"
            f"Target audience: {brief.target_audience}\n"
            f"Objective: {brief.objective}\n"
            f"Tone: {brief.tone}\n"
        )
        try:
            response = httpx.post(
                f"{self.api_base}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "temperature": 0.7,
                    "max_tokens": 2500,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                },
                timeout=self.timeout_seconds,
            )
        except httpx.HTTPError as exc:
            logger.warning("AI provider request failed: %s", exc.__class__.__name__)
            raise AIProviderError(
                "The AI provider could not be reached. Please try again shortly."
            ) from exc

        if response.status_code >= 400:
            logger.warning("AI provider returned HTTP %s", response.status_code)
            raise AIProviderError(
                "The AI provider rejected the generation request. Check the provider configuration."
            )

        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            logger.warning("AI provider returned an unreadable response")
            raise AIProviderError(
                "The AI provider returned an unreadable response. Please try again."
            ) from exc

        if not isinstance(content, str):
            raise AIProviderError("The AI provider returned an empty response.")

        payload = _extract_json(content)
        script_value = payload.get("script")
        if script_value is not None and not isinstance(script_value, str):
            script_value = None

        generated = GeneratedContent(
            headline=_as_text(payload, "headline"),
            caption=_as_text(payload, "caption"),
            description=_as_text(payload, "description"),
            cta=_as_text(payload, "cta"),
            hashtags=_as_hashtags(payload),
            script=(
                script_value.strip()
                if isinstance(script_value, str) and script_value.strip()
                else None
            ),
        )
        return generated.normalized(fmt)


def build_provider() -> AIProvider:
    settings = get_settings()
    if settings.ai_provider == "openai_compatible" and settings.ai_api_key.strip():
        return OpenAICompatibleProvider(
            api_base=settings.ai_api_base,
            api_key=settings.ai_api_key,
            model=settings.ai_model,
            timeout_seconds=settings.ai_timeout_seconds,
        )
    from app.services.ai.mock_provider import MockTemplateProvider

    return MockTemplateProvider()


__all__ = ["OpenAICompatibleProvider", "build_provider"]
