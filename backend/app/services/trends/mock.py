import hashlib
import random

from app.models import AdPlatform, TrendCategory, TrendDirection
from app.services.trends.base import TrendContext, TrendProvider, TrendSignal

HASHTAG_TEMPLATES = [
    "#{city}{industry}",
    "#MadeIn{country}",
    "#ShopLocal",
    "#BehindTheScenes",
    "#SmallBusinessLife",
    "#{industry}Community",
]

TOPIC_TEMPLATES = [
    "{city} small business week",
    "{industry} tips for beginners",
    "Payday shopping guides",
    "Weekend market roundups",
    "Holiday gifting ideas",
    "Support local creators",
]

PRODUCT_TEMPLATES = [
    "{keyword} bestseller bundle",
    "New arrival drop",
    "Gift box collections",
    "Limited edition restock",
    "{industry} starter kits",
]

FORMAT_TEMPLATES = [
    "Short-form how-to videos",
    "Founder behind-the-scenes",
    "Customer testimonial reels",
    "Carousel before-and-after",
    "Live Q&A sessions",
    "Day-in-the-life vlogs",
]


def _seed(*parts: str) -> int:
    digest = hashlib.sha256(":".join(parts).encode("utf-8")).hexdigest()
    return int(digest[:16], 16)


def _slug(value: str) -> str:
    cleaned = "".join(character for character in value if character.isalnum())
    return cleaned[:24] or "Business"


class MockTrendProvider(TrendProvider):
    """Deterministic synthetic trend signals for local development and tests.

    This provider does not call any external service and does not represent real
    market data. The UI labels it as simulation.
    """

    name = "mock-trends"
    is_mock = True

    def fetch(self, context: TrendContext) -> list[TrendSignal]:
        signals: list[TrendSignal] = []
        for platform in context.platforms:
            signals.extend(self._platform_signals(context, platform))
        return signals

    def _platform_signals(
        self, context: TrendContext, platform: AdPlatform
    ) -> list[TrendSignal]:
        randomizer = random.Random(_seed(context.organization_id, platform.value))
        industry = _slug(context.industry or "Retail")
        city = _slug(context.city or "Kigali")
        country = context.country or "RW"
        keyword = _slug(context.keywords[0]) if context.keywords else industry

        def render(template: str) -> str:
            return (
                template.replace("{industry}", industry)
                .replace("{city}", city)
                .replace("{country}", country)
                .replace("{keyword}", keyword)
            )

        picks: list[tuple[TrendCategory, str]] = [
            (TrendCategory.HASHTAG, render(randomizer.choice(HASHTAG_TEMPLATES))),
            (TrendCategory.HASHTAG, render(randomizer.choice(HASHTAG_TEMPLATES[1:]))),
            (TrendCategory.TOPIC, render(randomizer.choice(TOPIC_TEMPLATES))),
            (
                TrendCategory.PRODUCT
                if randomizer.random() < 0.5
                else TrendCategory.FORMAT,
                render(
                    randomizer.choice(
                        PRODUCT_TEMPLATES
                        if randomizer.random() < 0.5
                        else FORMAT_TEMPLATES
                    )
                ),
            ),
        ]

        seen: set[str] = set()
        signals: list[TrendSignal] = []
        for index, (category, name) in enumerate(picks):
            if name in seen:
                continue
            seen.add(name)
            growth = round(randomizer.uniform(-8, 62), 1)
            if growth >= 15:
                direction = TrendDirection.RISING
            elif growth <= -5:
                direction = TrendDirection.COOLING
            else:
                direction = TrendDirection.STEADY
            search_interest = (
                None
                if randomizer.random() < 0.2
                else round(randomizer.uniform(20, 92), 1)
            )
            signals.append(
                TrendSignal(
                    platform=platform,
                    category=category,
                    name=name,
                    growth_rate=growth,
                    engagement_signal=round(randomizer.uniform(30, 94), 1),
                    search_interest=search_interest,
                    consistency=round(randomizer.uniform(38, 96), 1),
                    data_points=randomizer.randint(4, 16),
                    age_days=randomizer.randint(1, 28),
                    direction=direction,
                    source=self.name,
                    is_mock=True,
                )
            )
            if index == 0 and context.keywords:
                signals[-1] = self._with_keyword(
                    signals[-1], keyword, randomizer
                )
        return signals

    @staticmethod
    def _with_keyword(
        signal: TrendSignal, keyword: str, randomizer: random.Random
    ) -> TrendSignal:
        base = f"#{keyword}"
        if randomizer.random() < 0.5:
            base = f"{keyword} product trends"
        return TrendSignal(
            platform=signal.platform,
            category=signal.category,
            name=base,
            growth_rate=signal.growth_rate,
            engagement_signal=signal.engagement_signal,
            search_interest=signal.search_interest,
            consistency=signal.consistency,
            data_points=signal.data_points,
            age_days=signal.age_days,
            direction=signal.direction,
            source=signal.source,
            is_mock=signal.is_mock,
        )


__all__ = ["MockTrendProvider"]
