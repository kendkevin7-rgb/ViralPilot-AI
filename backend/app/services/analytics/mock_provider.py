import hashlib
from datetime import timedelta

from app.core.security import as_utc, utcnow
from app.models import AdPlatform, MetricKind, SocialAccount
from app.services.analytics.base import (
    AccountDaily,
    AnalyticsProvider,
    AudienceSlot,
)

PLATFORM_METRICS: dict[AdPlatform, set[MetricKind]] = {
    AdPlatform.INSTAGRAM: {
        MetricKind.REACH,
        MetricKind.IMPRESSIONS,
        MetricKind.VIEWS,
        MetricKind.LIKES,
        MetricKind.COMMENTS,
        MetricKind.SHARES,
        MetricKind.SAVES,
    },
    AdPlatform.FACEBOOK: {
        MetricKind.REACH,
        MetricKind.IMPRESSIONS,
        MetricKind.VIEWS,
        MetricKind.LIKES,
        MetricKind.COMMENTS,
        MetricKind.SHARES,
        MetricKind.CLICKS,
    },
    AdPlatform.TIKTOK: {
        MetricKind.REACH,
        MetricKind.VIEWS,
        MetricKind.LIKES,
        MetricKind.COMMENTS,
        MetricKind.SHARES,
    },
    AdPlatform.X: {
        MetricKind.IMPRESSIONS,
        MetricKind.LIKES,
        MetricKind.COMMENTS,
        MetricKind.SHARES,
        MetricKind.CLICKS,
    },
    AdPlatform.LINKEDIN: {
        MetricKind.IMPRESSIONS,
        MetricKind.LIKES,
        MetricKind.COMMENTS,
        MetricKind.SHARES,
        MetricKind.CLICKS,
        MetricKind.VIEWS,
    },
    AdPlatform.WHATSAPP: set(),
}

MACRO_METRICS = {
    MetricKind.REACH,
    MetricKind.IMPRESSIONS,
    MetricKind.VIEWS,
    MetricKind.CLICKS,
    MetricKind.CONVERSIONS,
}

AUDIENCE_HOURS = {
    AdPlatform.INSTAGRAM: (7, 12, 18, 20),
    AdPlatform.FACEBOOK: (8, 12, 19, 21),
    AdPlatform.TIKTOK: (12, 17, 20, 22),
    AdPlatform.X: (8, 12, 17, 21),
    AdPlatform.LINKEDIN: (7, 9, 12, 16),
    AdPlatform.WHATSAPP: (9, 12, 17, 19),
}


def _seed(*parts: str) -> int:
    digest = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()
    return int(digest[:12], 16)


def _bounded(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


class MockAnalyticsProvider(AnalyticsProvider):
    """Deterministic synthetic analytics for development and automated tests.

    Every value is labeled as mock in the API and UI. It is never presented as
    real platform performance.
    """

    name = "mock-analytics"
    is_mock = True
    data_note = (
        "Synthetic mock analytics generated locally. Values are deterministic for "
        "development and testing and must not be presented as real platform performance."
    )

    def fetch_account_daily(self, account: SocialAccount, days: int) -> list[AccountDaily]:
        available = PLATFORM_METRICS[account.platform]
        today = utcnow().date()
        base_followers = 800 + _seed(account.external_account_id, "followers") % 24000
        rows: list[AccountDaily] = []
        for offset in range(days):
            day = today - timedelta(days=days - 1 - offset)
            seed = _seed(account.external_account_id, day.isoformat())
            growth = _bounded(seed % 140 - 40, -30, 120)
            followers = base_followers + growth * (offset + 1)
            reach = 400 + (seed >> 8) % 5200
            impressions = reach + (seed >> 14) % 3200
            views = max(reach // 2, (seed >> 20) % 4200)
            likes = max(1, reach // 18 + (seed >> 26) % 60)
            comments = max(0, reach // 260 + (seed >> 5) % 8)
            shares = max(0, reach // 420 + (seed >> 9) % 5)
            saves = max(0, reach // 320 + (seed >> 13) % 7)
            clicks = max(0, reach // 55 + (seed >> 17) % 20)
            values: dict[MetricKind, int | None] = {
                MetricKind.REACH: reach,
                MetricKind.IMPRESSIONS: impressions,
                MetricKind.VIEWS: views,
                MetricKind.LIKES: likes,
                MetricKind.COMMENTS: comments,
                MetricKind.SHARES: shares,
                MetricKind.SAVES: saves,
                MetricKind.CLICKS: clicks,
                MetricKind.CONVERSIONS: max(0, clicks // 22 + (seed >> 23) % 3),
            }
            for metric in MetricKind:
                if metric not in available:
                    values[metric] = None
            rows.append(
                AccountDaily(
                    snapshot_date=day,
                    followers=followers if available else None,
                    audience_gained=growth if available else None,
                    reach=values[MetricKind.REACH],
                    impressions=values[MetricKind.IMPRESSIONS],
                    views=values[MetricKind.VIEWS],
                    likes=values[MetricKind.LIKES],
                    comments=values[MetricKind.COMMENTS],
                    shares=values[MetricKind.SHARES],
                    saves=values[MetricKind.SAVES],
                    clicks=values[MetricKind.CLICKS],
                    conversions=values[MetricKind.CONVERSIONS],
                )
            )
        return rows

    def fetch_post_metrics(self, account: SocialAccount, job, days: int) -> dict[MetricKind, int]:
        available = PLATFORM_METRICS[account.platform]
        seed = _seed(account.external_account_id, job.id)
        age_days = max(1, (utcnow() - as_utc(job.published_at or job.scheduled_for)).days + 1)
        maturity = min(age_days, 14)
        base = (seed % 900) + 120
        raw = {
            MetricKind.REACH: base * 6,
            MetricKind.IMPRESSIONS: base * 8,
            MetricKind.VIEWS: base * 4,
            MetricKind.LIKES: base // 3,
            MetricKind.COMMENTS: base // 28,
            MetricKind.SHARES: base // 40,
            MetricKind.SAVES: base // 22,
            MetricKind.CLICKS: base // 9,
            MetricKind.CONVERSIONS: base // 160,
        }
        return {
            metric: max(value * maturity // 3, 1 if metric in MACRO_METRICS else 0)
            for metric, value in raw.items()
            if metric in available
        }

    def fetch_audience_activity(self, account: SocialAccount) -> list[AudienceSlot]:
        slots: list[AudienceSlot] = []
        peak_hours = AUDIENCE_HOURS[account.platform]
        for day in range(7):
            weekend_penalty = 12 if day >= 5 else 0
            for hour in range(24):
                seed = _seed(account.external_account_id, str(day), str(hour))
                base = 30 + (seed % 20)
                if hour in peak_hours:
                    base += 34
                base -= weekend_penalty if hour < 8 else 0
                slots.append(
                    AudienceSlot(
                        day_of_week=day,
                        hour=hour,
                        score=float(min(100, base)),
                        sample_size=24 + (seed >> 9) % 80,
                    )
                )
        return slots


__all__ = ["MACRO_METRICS", "PLATFORM_METRICS", "MockAnalyticsProvider"]
