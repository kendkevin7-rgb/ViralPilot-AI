import enum


class PlatformRole(str, enum.Enum):
    SUPER_ADMIN = "SUPER_ADMIN"
    USER = "USER"


class OrgRole(str, enum.Enum):
    OWNER = "OWNER"
    ADMIN = "ADMIN"
    MARKETING_MANAGER = "MARKETING_MANAGER"
    CONTENT_CREATOR = "CONTENT_CREATOR"
    ANALYST = "ANALYST"


ORG_ROLE_RANK: dict[OrgRole, int] = {
    OrgRole.OWNER: 50,
    OrgRole.ADMIN: 40,
    OrgRole.MARKETING_MANAGER: 30,
    OrgRole.CONTENT_CREATOR: 20,
    OrgRole.ANALYST: 10,
}


class PlanTier(str, enum.Enum):
    FREE = "FREE"
    STARTER = "STARTER"
    PROFESSIONAL = "PROFESSIONAL"
    BUSINESS = "BUSINESS"
    AGENCY = "AGENCY"


class SubscriptionStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    TRIALING = "TRIALING"
    PAST_DUE = "PAST_DUE"
    CANCELED = "CANCELED"


class TokenPurpose(str, enum.Enum):
    EMAIL_VERIFICATION = "EMAIL_VERIFICATION"
    PASSWORD_RESET = "PASSWORD_RESET"


class AdPlatform(str, enum.Enum):
    INSTAGRAM = "INSTAGRAM"
    FACEBOOK = "FACEBOOK"
    TIKTOK = "TIKTOK"
    X = "X"
    LINKEDIN = "LINKEDIN"
    WHATSAPP = "WHATSAPP"


class AdObjective(str, enum.Enum):
    AWARENESS = "AWARENESS"
    TRAFFIC = "TRAFFIC"
    ENGAGEMENT = "ENGAGEMENT"
    LEADS = "LEADS"
    SALES = "SALES"
    APP_PROMOTION = "APP_PROMOTION"


class AdStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    GENERATED = "GENERATED"
    APPROVED = "APPROVED"
    ARCHIVED = "ARCHIVED"


class AdAssetKind(str, enum.Enum):
    IMAGE = "IMAGE"
    VIDEO = "VIDEO"


class SocialAccountStatus(str, enum.Enum):
    CONNECTED = "CONNECTED"
    NEEDS_REAUTH = "NEEDS_REAUTH"
    DISCONNECTED = "DISCONNECTED"
    ERROR = "ERROR"


class PublishingStatus(str, enum.Enum):
    SCHEDULED = "SCHEDULED"
    PUBLISHING = "PUBLISHING"
    PUBLISHED = "PUBLISHED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class PublishingAttemptStatus(str, enum.Enum):
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"



class TrendCategory(str, enum.Enum):
    HASHTAG = "HASHTAG"
    TOPIC = "TOPIC"
    PRODUCT = "PRODUCT"
    FORMAT = "FORMAT"


class TrendDirection(str, enum.Enum):
    RISING = "RISING"
    STEADY = "STEADY"
    COOLING = "COOLING"


class MetricKind(str, enum.Enum):
    REACH = "REACH"
    IMPRESSIONS = "IMPRESSIONS"
    VIEWS = "VIEWS"
    LIKES = "LIKES"
    COMMENTS = "COMMENTS"
    SHARES = "SHARES"
    SAVES = "SAVES"
    CLICKS = "CLICKS"
    CONVERSIONS = "CONVERSIONS"


class NotificationType(str, enum.Enum):
    PUBLISH_SUCCESS = "PUBLISH_SUCCESS"
    PUBLISH_FAILED = "PUBLISH_FAILED"
    UPCOMING_POST = "UPCOMING_POST"
    ACCOUNT_DISCONNECTED = "ACCOUNT_DISCONNECTED"
    PERMISSION_EXPIRING = "PERMISSION_EXPIRING"
    TREND_DISCOVERY = "TREND_DISCOVERY"
    PERFORMANCE_MILESTONE = "PERFORMANCE_MILESTONE"
    SUBSCRIPTION_EVENT = "SUBSCRIPTION_EVENT"


class InvoiceStatus(str, enum.Enum):
    OPEN = "OPEN"
    PAID = "PAID"
    VOID = "VOID"


class CampaignStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"


class CampaignObjective(str, enum.Enum):
    AWARENESS = "AWARENESS"
    ENGAGEMENT = "ENGAGEMENT"
    TRAFFIC = "TRAFFIC"
    LEADS = "LEADS"
    SALES = "SALES"
    CONVERSIONS = "CONVERSIONS"


class AssistantRole(str, enum.Enum):
    USER = "USER"
    ASSISTANT = "ASSISTANT"
