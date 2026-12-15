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


def _owner(client, email: str = "assistant@example.com", org: str = "Assistant Studio") -> dict:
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


def _connect(client, token: str, org_id: str) -> dict:
    started = client.post(
        f"/api/v1/organizations/{org_id}/social-accounts/connect/INSTAGRAM",
        headers=auth_headers(token),
    )
    parsed = urlparse(started.json()["authorize_url"])
    client.get(f"{parsed.path}?{parsed.query}", follow_redirects=False)
    listing = client.get(
        f"/api/v1/organizations/{org_id}/social-accounts",
        headers=auth_headers(token),
    )
    return listing.json()["items"][0]


def _publish_one(client, session_factory, owner: dict, account: dict) -> None:
    created = client.post(
        f"/api/v1/organizations/{owner['org_id']}/ad-projects",
        json=PROJECT_PAYLOAD,
        headers=auth_headers(owner["token"]),
    ).json()
    generated = client.post(
        f"/api/v1/organizations/{owner['org_id']}/ad-projects/{created['id']}/generate",
        json={"platforms": ["INSTAGRAM"]},
        headers=auth_headers(owner["token"]),
    ).json()
    variant = generated["variants"][0]
    client.post(
        f"/api/v1/organizations/{owner['org_id']}/ad-projects/{created['id']}"
        f"/variants/{variant['id']}/approve",
        headers=auth_headers(owner["token"]),
    )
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
    with session_factory() as db:
        assert process_due_jobs(db)["published"] == 1


def test_assistant_plan_gate_and_grounded_answer(client, session_factory):
    owner = _owner(client)
    blocked = client.get(
        f"/api/v1/organizations/{owner['org_id']}/assistant",
        headers=auth_headers(owner["token"]),
    )
    assert blocked.status_code == 402
    assert blocked.json()["errors"]["feature"] == "ai_assistant"

    _set_plan(session_factory, owner["org_id"], PlanTier.PROFESSIONAL)
    history = client.get(
        f"/api/v1/organizations/{owner['org_id']}/assistant",
        headers=auth_headers(owner["token"]),
    )
    assert history.status_code == 200, history.text
    assert history.json()["items"] == []
    assert history.json()["provider_mode"] == "mock"
    assert history.json()["is_mock"] is True

    context = client.get(
        f"/api/v1/organizations/{owner['org_id']}/assistant/context",
        headers=auth_headers(owner["token"]),
    ).json()
    assert context["business_profile_complete"] is False
    assert context["trend_count"] == 0
    assert context["analytics_available"] is False
    assert context["data_gaps"]

    asked = client.post(
        f"/api/v1/organizations/{owner['org_id']}/assistant/messages",
        json={"question": "What is the best time to publish?"},
        headers=auth_headers(owner["token"]),
    )
    assert asked.status_code == 200, asked.text
    reply = asked.json()
    assert reply["is_mock"] is True
    assert reply["provider"] == "mock-evidence"
    assert reply["answer"]
    assert reply["data_gaps"]
    assert "not a guarantee" in reply["answer"].lower() or "evidence" in reply["answer"].lower()

    history = client.get(
        f"/api/v1/organizations/{owner['org_id']}/assistant",
        headers=auth_headers(owner["token"]),
    ).json()
    assert [item["role"] for item in history["items"]] == ["USER", "ASSISTANT"]
    assert history["items"][0]["content"] == "What is the best time to publish?"
    assert history["items"][1]["id"] == reply["id"]

    suggestions = client.get(
        f"/api/v1/organizations/{owner['org_id']}/assistant/suggestions",
        headers=auth_headers(owner["token"]),
    )
    assert suggestions.status_code == 200
    assert len(suggestions.json()["items"]) >= 5

    cleared = client.delete(
        f"/api/v1/organizations/{owner['org_id']}/assistant/messages",
        headers=auth_headers(owner["token"]),
    )
    assert cleared.status_code == 200, cleared.text
    history = client.get(
        f"/api/v1/organizations/{owner['org_id']}/assistant",
        headers=auth_headers(owner["token"]),
    ).json()
    assert history["items"] == []


def test_assistant_uses_trends_analytics_and_posts(client, session_factory):
    owner = _owner(client, email="assistant-data@example.com")
    _set_plan(session_factory, owner["org_id"], PlanTier.PROFESSIONAL)
    refreshed = client.post(
        f"/api/v1/organizations/{owner['org_id']}/trends/refresh",
        json={"platforms": ["INSTAGRAM"]},
        headers=auth_headers(owner["token"]),
    )
    assert refreshed.status_code == 200, refreshed.text
    account = _connect(client, owner["token"], owner["org_id"])
    _publish_one(client, session_factory, owner, account)
    ingested = client.post(
        f"/api/v1/organizations/{owner['org_id']}/analytics/ingest",
        headers=auth_headers(owner["token"]),
    )
    assert ingested.status_code == 200, ingested.text

    context = client.get(
        f"/api/v1/organizations/{owner['org_id']}/assistant/context",
        headers=auth_headers(owner["token"]),
    ).json()
    assert context["trend_count"] > 0
    assert context["analytics_available"] is True
    assert context["best_times_available"] is True
    assert context["published_posts"] == 1

    trends = client.post(
        f"/api/v1/organizations/{owner['org_id']}/assistant/messages",
        json={"question": "Which trends are relevant to my business this week?"},
        headers=auth_headers(owner["token"]),
    )
    assert trends.status_code == 200, trends.text
    body = trends.json()
    assert any(item["label"].startswith("Trend:") for item in body["evidence"])
    assert "trend" in body["answer"].lower()
    assert body["suggested_actions"]

    hashtags = client.post(
        f"/api/v1/organizations/{owner['org_id']}/assistant/messages",
        json={"question": "Which hashtags should I use?"},
        headers=auth_headers(owner["token"]),
    )
    assert hashtags.status_code == 200, hashtags.text
    assert "hashtag" in hashtags.json()["answer"].lower()

    platform = client.post(
        f"/api/v1/organizations/{owner['org_id']}/assistant/messages",
        json={"question": "Which social network generates the most engagement?"},
        headers=auth_headers(owner["token"]),
    )
    assert platform.status_code == 200, platform.text
    assert any("performance" in item["label"].lower() for item in platform.json()["evidence"])

    invalid = client.post(
        f"/api/v1/organizations/{owner['org_id']}/assistant/messages",
        json={"question": ""},
        headers=auth_headers(owner["token"]),
    )
    assert invalid.status_code == 422
