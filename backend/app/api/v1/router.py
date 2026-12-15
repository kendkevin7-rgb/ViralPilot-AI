from fastapi import APIRouter

from app.api.v1 import (
    admin,
    ads,
    ai,
    analytics,
    assistant,
    auth,
    billing,
    campaigns,
    dashboard,
    health,
    invitations,
    notifications,
    organizations,
    profiles,
    publishing,
    social,
    trends,
    users,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(organizations.router)
api_router.include_router(invitations.router)
api_router.include_router(profiles.router)
api_router.include_router(dashboard.router)
api_router.include_router(ads.router)
api_router.include_router(ai.router)
api_router.include_router(social.router)
api_router.include_router(social.oauth_router)
api_router.include_router(publishing.router)
api_router.include_router(trends.router)
api_router.include_router(analytics.router)
api_router.include_router(assistant.router)
api_router.include_router(notifications.router)
api_router.include_router(billing.router)
api_router.include_router(billing.webhook_router)
api_router.include_router(campaigns.router)
api_router.include_router(admin.router)
