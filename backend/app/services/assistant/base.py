from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


class AssistantProviderError(Exception):
    """Raised when the configured assistant provider cannot answer."""


@dataclass
class AssistantContext:
    organization_name: str
    industry: str | None
    business_description: str | None
    target_audience: str | None
    brand_tone: str | None
    country: str
    timezone: str
    plan: str
    connected_platforms: list[str] = field(default_factory=list)
    trends: list[dict[str, Any]] = field(default_factory=list)
    analytics: dict[str, Any] | None = None
    top_posts: list[dict[str, Any]] = field(default_factory=list)
    weak_posts: list[dict[str, Any]] = field(default_factory=list)
    best_times: dict[str, Any] | None = None
    campaigns: list[dict[str, Any]] = field(default_factory=list)
    published_posts: int = 0
    data_gaps: list[str] = field(default_factory=list)


@dataclass
class AssistantAnswer:
    content: str
    evidence: list[dict[str, str]] = field(default_factory=list)
    data_gaps: list[str] = field(default_factory=list)
    suggested_actions: list[str] = field(default_factory=list)


class AssistantProvider(ABC):
    name: str
    is_mock: bool
    data_note: str

    @abstractmethod
    def answer(self, question: str, context: AssistantContext) -> AssistantAnswer:
        """Return an evidence-based answer grounded only in the supplied context."""


__all__ = [
    "AssistantAnswer",
    "AssistantContext",
    "AssistantProvider",
    "AssistantProviderError",
]
