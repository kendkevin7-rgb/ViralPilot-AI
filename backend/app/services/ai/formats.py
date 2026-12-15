from dataclasses import dataclass

from app.models.enums import AdPlatform


@dataclass(frozen=True)
class PlatformFormat:
    label: str
    max_headline: int
    max_caption: int
    max_description: int
    max_cta: int
    max_hashtags: int
    supports_script: bool
    style: str


PLATFORM_FORMATS: dict[AdPlatform, PlatformFormat] = {
    AdPlatform.INSTAGRAM: PlatformFormat(
        label="Instagram",
        max_headline=80,
        max_caption=2200,
        max_description=2200,
        max_cta=80,
        max_hashtags=30,
        supports_script=True,
        style="Visual-first caption with a strong hook, line breaks and Reels script.",
    ),
    AdPlatform.FACEBOOK: PlatformFormat(
        label="Facebook",
        max_headline=100,
        max_caption=2000,
        max_description=2000,
        max_cta=100,
        max_hashtags=10,
        supports_script=True,
        style="Conversational post that explains the offer and invites discussion.",
    ),
    AdPlatform.TIKTOK: PlatformFormat(
        label="TikTok",
        max_headline=100,
        max_caption=2200,
        max_description=2200,
        max_cta=80,
        max_hashtags=10,
        supports_script=True,
        style="Native, fast-paced caption plus a short vertical-video script.",
    ),
    AdPlatform.X: PlatformFormat(
        label="X",
        max_headline=70,
        max_caption=280,
        max_description=280,
        max_cta=60,
        max_hashtags=3,
        supports_script=False,
        style="Concise, direct post within 280 characters.",
    ),
    AdPlatform.LINKEDIN: PlatformFormat(
        label="LinkedIn",
        max_headline=120,
        max_caption=3000,
        max_description=3000,
        max_cta=100,
        max_hashtags=5,
        supports_script=True,
        style="Professional insight-led post with a clear business takeaway.",
    ),
    AdPlatform.WHATSAPP: PlatformFormat(
        label="WhatsApp Business",
        max_headline=60,
        max_caption=1024,
        max_description=1024,
        max_cta=60,
        max_hashtags=3,
        supports_script=False,
        style="Permission-based business message that is friendly and concise.",
    ),
}


def clip_text(value: str, limit: int) -> str:
    cleaned = " ".join(value.split())
    if len(cleaned) <= limit:
        return cleaned
    clipped = cleaned[: limit - 1].rsplit(" ", 1)[0].rstrip(" ,.;:-")
    return f"{clipped}…"


def clean_hashtags(values: list[str], limit: int) -> list[str]:
    seen: set[str] = set()
    tags: list[str] = []
    for raw in values:
        candidate = raw.strip().replace(" ", "")
        if not candidate:
            continue
        if not candidate.startswith("#"):
            candidate = f"#{candidate}"
        normalized = candidate.lower()
        if normalized in seen:
            continue
        seen.add(normalized)
        tags.append(candidate)
        if len(tags) >= limit:
            break
    return tags


def format_for(platform: AdPlatform) -> PlatformFormat:
    return PLATFORM_FORMATS[platform]
