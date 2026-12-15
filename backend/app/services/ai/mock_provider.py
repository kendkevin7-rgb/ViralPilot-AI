import re

from app.services.ai.base import AdBrief, AIProvider, GeneratedContent
from app.services.ai.formats import PlatformFormat, clip_text

TONE_OPENERS: dict[str, str] = {
    "professional": "A considered choice for people who expect quality.",
    "conversational": "Let's talk about something worth your attention.",
    "promotional": "Here is an offer worth acting on.",
    "educational": "A quick tip that can change how you choose.",
    "entertaining": "This is the kind of find that makes the group chat react.",
    "storytelling": "It started with a simple idea and a clear purpose.",
}

OBJECTIVE_CTAS: dict[str, str] = {
    "AWARENESS": "Discover the story behind it today.",
    "TRAFFIC": "Visit the link in bio to see more.",
    "ENGAGEMENT": "Tell us what you think in the comments.",
    "LEADS": "Message us to learn more.",
    "SALES": "Shop now while the offer lasts.",
    "APP_PROMOTION": "Download the app and explore it today.",
}

STOPWORDS = {
    "a",
    "an",
    "and",
    "for",
    "in",
    "of",
    "on",
    "the",
    "to",
    "with",
    "your",
    "our",
    "who",
    "that",
    "this",
    "people",
    "business",
}


def _hashtags(brief: AdBrief, fmt: PlatformFormat) -> list[str]:
    source = f"{brief.product_name} {brief.organization_name} {brief.target_audience}"
    words = [word for word in re.findall(r"[A-Za-z0-9]+", source) if word.lower() not in STOPWORDS]
    tags = ["#ViralPilot"]
    for word in words[:2]:
        tags.append(f"#{word.capitalize()}")
    tags.append(f"#{brief.objective.title().replace('_', '')}")
    tags.append(f"#{brief.platform.value.title()}")
    tags.append(f"#{brief.tone.capitalize()}")
    return tags[: fmt.max_hashtags]


def _offer_line(brief: AdBrief) -> str:
    parts: list[str] = []
    if brief.price:
        parts.append(f"Price: {brief.price}.")
    if brief.promotion:
        parts.append(brief.promotion.strip())
    return " ".join(parts)


class MockTemplateProvider(AIProvider):
    """Deterministic copy template used when no external AI provider is configured.

    It applies the same platform constraints as real providers and is clearly labeled in the UI.
    It is not an LLM and must not be described as one.
    """

    name = "mock-template"
    model = "viralpilot-template-v1"
    is_mock = True

    def generate(self, brief: AdBrief, fmt: PlatformFormat) -> GeneratedContent:
        opener = TONE_OPENERS.get(brief.tone, TONE_OPENERS["professional"])
        cta = OBJECTIVE_CTAS.get(brief.objective, OBJECTIVE_CTAS["AWARENESS"])
        desc = brief.product_description.strip()
        short_desc = clip_text(desc, 180)
        offer = _offer_line(brief)
        audience = brief.target_audience.strip()

        headline = clip_text(
            f"{brief.product_name} — {brief.promotion or brief.price or audience}",
            fmt.max_headline,
        )

        caption_parts = [
            opener,
            f"{brief.product_name}: {short_desc}",
        ]
        if offer:
            caption_parts.append(offer)
        caption_parts.append(f"Made for {audience}.")
        caption_parts.append(cta)
        if brief.platform.value in {"INSTAGRAM", "TIKTOK"}:
            caption_parts.append("Save this post for later.")
        caption = fmt.style + "\n\n" + "\n".join(caption_parts)

        description_parts = [
            f"{brief.product_name} is designed for {audience}.",
            desc,
        ]
        if offer:
            description_parts.append(offer)
        description_parts.append(
            f"Objective: {brief.objective.replace('_', ' ').title()}. Tone: {brief.tone}."
        )
        description = "\n\n".join(part for part in description_parts if part)

        script = None
        if fmt.supports_script:
            hook = f"Stop scrolling if you are {audience}."
            scene = clip_text(desc, 220)
            offer_part = offer or "Show the product in real use."
            script = (
                f"Hook (0-3s): {hook}\n"
                f"Scene (3-8s): {scene}\n"
                f"Offer (8-13s): {offer_part}\n"
                f"CTA (13-15s): {cta}"
            )

        return GeneratedContent(
            headline=headline,
            caption=caption,
            description=description,
            cta=cta,
            hashtags=_hashtags(brief, fmt),
            script=script,
        ).normalized(fmt)


__all__ = ["MockTemplateProvider"]
