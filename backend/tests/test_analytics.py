from datetime import timedelta
from urllib.parse import urlparse

from sqlalchemy import select

from app.core.security import utcnow
from app.models import Organization, PlanTier, Subscription
from app.services.publishing_service import process_due_jobs
from tests.conftest import auth_headers, register

PROJECT_PAYLOAD = {
    "product_name": "Kigali Gold Coffee",
    "product_description": "Single-origin Arabica roasted weekly in Kigali for offices.",
    "price": "RWF 12,000 / 500g",
    "promotion": "Free delivery in Kigali this week",
    "target_audience": "Coffee lovers and office managers in Kigali",
    "objective": "SALES",
    "tone": "promotional",
}


def _owner(client, email: str = "analytics@example.com", org: str = "Analytics Studio") -> dict:
    response = register(client, email=email, organization_name=org)
    assert response.status_code == 201, response.text
    body = response.json()
    return {"token": body["access_token"], "org_id": body["organizations"][0]["id"]}


def _set_plan(session_factory, org_id: str, plan: PlanTier) -> None:
    with session_factory() as session:
        organization = session.get(Organization, org_id)
        assert organization is not None
        organization.plan = plan
        subscription = session.scalar(
            select(Subscription).where(Subscription.organization_id == org_id)
        )
        if subscription is not None:
            subscription.plan = plan
        session.commit()


def _connect(client, token: str, org_id: str, platform: str = "INSTAGRAM") -> dict:
    started = client.post(
        f"/api/v1/organizations/{org_id}/social-accounts/connect/{platform}",
        headers=auth_headers(token),
    )
    assert started.status_code == 200, started.text
    parsed = urlparse(started.json()["authorize_url"])
    callback = client.get(f"{parsed.path}?{parsed.query}", follow_redirects=False)
    assert callback.status_code == 303, callback.text
    listing = client.get(
        f"/api/v1/organizations/{org_id}/social-accounts",
        headers=auth_headers(token),
    )
    return next(
        account for account in listing.json()["items"] if account["platform"] == platform
    )


def _publish_one(client, session_factory, owner: dict, account: dict) -> str:
    created = client.post(
        f"/api/v1/organizations/{owner['org_id']}/ad-projects",
        json=PROJECT_PAYLOAD,
        headers=auth_headers(owner["token"]),
    )
    assert created.status_code == 201, created.text
    project = created.json()
    generated = client.post(
        f"/api/v1/organizations/{owner['org_id']}/ad-projects/{project['id']}/generate",
        json={"platforms": ["INSTAGRAM"]},
        headers=auth_headers(owner["token"]),
    )
    assert generated.status_code == 200, generated.text
    variant = generated.json()["variants"][0]
    approved = client.post(
        f"/api/v1/organizations/{owner['org_id']}/ad-projects/{project['id']}"
        f"/variants/{variant['id']}/approve",
        headers=auth_headers(owner["token"]),
    )
    assert approved.status_code == 200, approved.text
    scheduled = client.post(
        f"/api/v1/organizations/{owner['org_id']}/publishing-jobs",
        json={
            "variant_id": variant["id"],
            "social_account_ids": [account["id"]],
            "scheduled_for": (utcnow() - timedelta(minutes=5)).isoformat(),
            "timezone": "Africa/Kigali",
        },
        headers=auth_headers(owner["token"]),
    )
    assert scheduled.status_code == 201, scheduled.text
    job_id = scheduled.json()[0]["id"]
    with session_factory() as db:
        summary = process_due_jobs(db)
        assert summary["published"] == 1, summary
    return job_id


def test_analytics_plan_gate_ingest_overview_and_export(client, session_factory):
    owner = _owner(client)
    _connect(client, owner["token"], owner["org_id"])
    blocked = client.get(
        f"/api/v1/organizations/{owner['org_id']}/analytics/overview",
        headers=auth_headers(owner["token"]),
    )
    assert blocked.status_code == 402, blocked.text
    assert blocked.json()["error_type"] == "plan_upgrade_required"
    assert blocked.json()["errors"]["feature"] == "advanced_analytics"

    _set_plan(session_factory, owner["org_id"], PlanTier.PROFESSIONAL)
    empty = client.get(
        f"/api/v1/organizations/{owner['org_id']}/analytics/overview",
        headers=auth_headers(owner["token"]),
    )
    assert empty.status_code == 200, empty.text
    assert empty.json()["has_data"] is False
    assert empty.json()["connected_accounts"] == 1

    ingested = client.post(
        f"/api/v1/organizations/{owner['org_id']}/analytics/ingest",
        headers=auth_headers(owner["token"]),
    )
    assert ingested.status_code == 200, ingested.text
    body = ingested.json()
    assert body["accounts_processed"] == 1
    assert body["snapshots_upserted"] >= 7
    assert body["audience_slots_upserted"] == 7 * 24
    assert body["is_mock"] is True
    assert body["provider_mode"] == "mock"

    overview = client.get(
        f"/api/v1/organizations/{owner['org_id']}/analytics/overview?days=30",
        headers=auth_headers(owner["token"]),
    ).json()
    assert overview["has_data"] is True
    assert overview["is_mock"] is True
    assert overview["totals"]["reach"] is not None
    assert overview["totals"]["saves"] is not None
    assert overview["daily"]
    assert overview["platforms"][0]["platform"] == "INSTAGRAM"
    assert overview["platforms"][0]["engagement_rate"] is not None
    availability = {item["metric"]: item["available"] for item in overview["metric_availability"]}
    assert availability["REACH"] is True
    assert availability["CLICKS"] is False

    audience = client.get(
        f"/api/v1/organizations/{owner['org_id']}/analytics/audience",
        headers=auth_headers(owner["token"]),
    )
    assert audience.status_code == 200, audience.text
    assert len(audience.json()["slots"]) == 7 * 24
    assert audience.json()["peaks"]

    best = client.get(
        f"/api/v1/organizations/{owner['org_id']}/analytics/best-times",
        headers=auth_headers(owner["token"]),
    )
    assert best.status_code == 200, best.text
    assert best.json()["slots"]
    assert best.json()["is_mock"] is True

    denied_export = client.get(
        f"/api/v1/organizations/{owner['org_id']}/analytics/report.csv",
        headers=auth_headers(owner["token"]),
    )
    assert denied_export.status_code == 402
    assert denied_export.json()["errors"]["feature"] == "report_export"

    _set_plan(session_factory, owner["org_id"], PlanTier.BUSINESS)
    exported = client.get(
        f"/api/v1/organizations/{owner['org_id']}/analytics/report.csv",
        headers=auth_headers(owner["token"]),
    )
    assert exported.status_code == 200, exported.text
    assert exported.headers["content-type"].startswith("text/csv")
    assert "ViralPilot AI analytics report" in exported.text


def test_published_post_metrics_and_best_times(client, session_factory):
    owner = _owner(client, email="posts-analytics@example.com")
    _set_plan(session_factory, owner["org_id"], PlanTier.PROFESSIONAL)
    account = _connect(client, owner["token"], owner["org_id"])
    job_id = _publish_one(client, session_factory, owner, account)

    client.post(
        f"/api/v1/organizations/{owner['org_id']}/analytics/ingest",
        headers=auth_headers(owner["token"]),
    )
    posts = client.get(
        f"/api/v1/organizations/{owner['org_id']}/analytics/posts?order=top",
        headers=auth_headers(owner["token"]),
    )
    assert posts.status_code == 200, posts.text
    items = posts.json()["items"]
    assert len(items) == 1
    assert items[0]["job_id"] == job_id
    assert items[0]["engagements"] is not None
    assert items[0]["metrics_available"]

    best = client.get(
        f"/api/v1/organizations/{owner['org_id']}/analytics/best-times",
        headers=auth_headers(owner["token"]),
    ).json()
    assert best["slots"][0]["basis"] == "historical_performance"
    assert best["data_sufficient"] is False
    assert "not a guarantee" in best["disclaimer"].lower()

    whatsapp = _connect(client, owner["token"], owner["org_id"], "WHATSAPP")
    assert whatsapp["platform"] == "WHATSAPP"
    client.post(
        f"/api/v1/organizations/{owner['org_id']}/analytics/ingest",
        headers=auth_headers(owner["token"]),
    )
    overview = client.get(
        f"/api/v1/organizations/{owner['org_id']}/analytics/overview",
        headers=auth_headers(owner["token"]),
    ).json()
    whatsapp_row = next(
        item for item in overview["platforms"] if item["platform"] == "WHATSAPP"
    )
    assert whatsapp_row["totals"]["reach"] is None
    assert whatsapp_row["totals"]["likes"] is None


def test_live_analytics_provider_fails_honestly(client, session_factory, monkeypatch):
    owner = _owner(client, email="live-analytics@example.com")
    _set_plan(session_factory, owner["org_id"], PlanTier.PROFESSIONAL)
    _connect(client, owner["token"], owner["org_id"])

    from app.services.analytics.live_provider import LiveAnalyticsProvider

    monkeypatch.setattr(
        "app.services.analytics_service.build_provider", lambda: LiveAnalyticsProvider()
    )
    response = client.post(
        f"/api/v1/organizations/{owner['org_id']}/analytics/ingest",
        headers=auth_headers(owner["token"]),
    )
    assert response.status_code == 503, response.text
    assert response.json()["error_type"] == "analytics_provider_not_configured"
