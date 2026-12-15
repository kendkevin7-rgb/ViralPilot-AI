from dataclasses import dataclass
from typing import Literal

from app.core.errors import AppError
from app.models.enums import PlanTier

PlanFeature = Literal[
    "trend_intelligence",
    "advanced_analytics",
    "report_export",
    "ai_assistant",
]


@dataclass(frozen=True)
class PlanLimits:
    business_profiles: int
    team_members: int
    social_accounts: int
    ai_generations_per_month: int
    trend_intelligence: bool
    advanced_analytics: bool
    report_export: bool
    ai_assistant: bool


PLAN_LIMITS: dict[PlanTier, PlanLimits] = {
    PlanTier.FREE: PlanLimits(1, 3, 1, 30, False, False, False, False),
    PlanTier.STARTER: PlanLimits(2, 5, 3, 150, False, False, False, False),
    PlanTier.PROFESSIONAL: PlanLimits(5, 10, 8, 500, True, True, False, True),
    PlanTier.BUSINESS: PlanLimits(10, 25, 20, 2000, True, True, True, True),
    PlanTier.AGENCY: PlanLimits(50, 100, 50, 10000, True, True, True, True),
}

PLAN_LABELS: dict[PlanTier, str] = {
    PlanTier.FREE: "Free",
    PlanTier.STARTER: "Starter",
    PlanTier.PROFESSIONAL: "Professional",
    PlanTier.BUSINESS: "Business",
    PlanTier.AGENCY: "Agency",
}

PLAN_PRICES_USD_CENTS: dict[PlanTier, int] = {
    PlanTier.FREE: 0,
    PlanTier.STARTER: 1900,
    PlanTier.PROFESSIONAL: 4900,
    PlanTier.BUSINESS: 9900,
    PlanTier.AGENCY: 24900,
}

FEATURE_LABELS: dict[PlanFeature, str] = {
    "trend_intelligence": "Trend intelligence",
    "advanced_analytics": "Advanced analytics",
    "report_export": "Report exports",
    "ai_assistant": "AI marketing assistant",
}


def limits_for(plan: PlanTier) -> PlanLimits:
    return PLAN_LIMITS[plan]


def has_feature(plan: PlanTier, feature: PlanFeature) -> bool:
    return bool(getattr(PLAN_LIMITS[plan], feature))


def minimum_plan_for(feature: PlanFeature) -> PlanTier:
    for plan in (
        PlanTier.FREE,
        PlanTier.STARTER,
        PlanTier.PROFESSIONAL,
        PlanTier.BUSINESS,
        PlanTier.AGENCY,
    ):
        if has_feature(plan, feature):
            return plan
    return PlanTier.AGENCY


def require_feature(plan: PlanTier, feature: PlanFeature) -> None:
    if has_feature(plan, feature):
        return
    required = minimum_plan_for(feature)
    raise AppError(
        402,
        "plan_upgrade_required",
        f"{FEATURE_LABELS[feature]} requires the {PLAN_LABELS[required]} plan or higher.",
        details={
            "feature": feature,
            "current_plan": plan.value,
            "minimum_plan": required.value,
        },
    )


__all__ = [
    "FEATURE_LABELS",
    "PLAN_LABELS",
    "PLAN_LIMITS",
    "PLAN_PRICES_USD_CENTS",
    "PlanFeature",
    "PlanLimits",
    "has_feature",
    "limits_for",
    "minimum_plan_for",
    "require_feature",
]
