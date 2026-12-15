from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from app.models.enums import AdPlatform
from app.services.ai.formats import PlatformFormat, clean_hashtags, clip_text


class AIProviderError(Exception):
    """Raised when a provider cannot return a usable generation."""


@dataclass(frozen=True)
class AdBrief:
    organization_name: str
    product_name: str
    product_description: str
    price: str | None
    promotion: str | None
    target_audience: str
    objective: str
    tone: str
    platform: AdPlatform


@dataclass
class GeneratedContent:
    headline: str
    caption: str
    description: str
    cta: str
    hashtags: list[str] = field(default_factory=list)
    script: str | None = None

    def normalized(self, fmt: PlatformFormat) -> "GeneratedContent":
        return GeneratedContent(
            headline=clip_text(self.headline, fmt.max_headline),
            caption=clip_text(self.caption, fmt.max_caption),
            description=clip_text(self.description, fmt.max_description),
            cta=clip_text(self.cta, fmt.max_cta),
            hashtags=clean_hashtags(self.hashtags, fmt.max_hashtags),
            script=clip_text(self.script, fmt.max_caption) if self.script else None,
        )


class AIProvider(ABC):
    name: str
    model: str
    is_mock: bool

    @abstractmethod
    def generate(self, brief: AdBrief, fmt: PlatformFormat) -> GeneratedContent:
        """Return a platform-normalized draft. Never publish or approve it."""


__all__ = [
    "AIProvider",
    "AIProviderError",
    "AdBrief",
    "GeneratedContent",
]
