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

CAMPAIGN_PAYLOAD = {
    "name": "December Coffee Push",
    "objective": "SALES",
    "status": "DRAFT",
    "start_date": "2026-12-01",
    "end_date": "2026-12-31",
    "target_audience": "Coffee lovers and office managers in Kigali",
    "product_summary": "Kigali Gold Coffee 500g",
    "budget_cents": 50000,
    "currency": "usd",
    "notes": "Organic posts only; budget is a planning estimate.",
}


def _owner(client, email: str = "campaign@example.com", org: str = "Campaign Studio") -> dict:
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


def _publish_one(client, session_factory, owner: dict, account: dict) -> str:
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
    job_id = scheduled.json()[0]["id"]
    with session_factory() as db:
        assert process_due_jobs(db)["published"] == 1
    return job_id


def test_campaign_lifecycle_attach_results_and_delete(client, session_factory):
    owner = _owner(client)
    _set_plan(session_factory, owner["org_id"], PlanTier.PROFESSIONAL)
    account = _connect(client, owner["token"], owner["org_id"])
    job_id = _publish_one(client, session_factory, owner, account)
    client.post(
        f"/api/v1/organizations/{owner['org_id']}/analytics/ingest",
        headers=auth_headers(owner["token"]),
    )

    created = client.post(
        f"/api/v1/organizations/{owner['org_id']}/campaigns",
        json=CAMPAIGN_PAYLOAD,
        headers=auth_headers(owner["token"]),
    )
    assert created.status_code == 201, created.text
    campaign = created.json()
    assert campaign["currency"] == "USD"
    assert campaign["post_count"] == 0

    invalid = client.post(
        f"/api/v1/organizations/{owner['org_id']}/campaigns",
        json={**CAMPAIGN_PAYLOAD, "end_date": "2026-11-01"},
        headers=auth_headers(owner["token"]),
    )
    assert invalid.status_code == 422

    attached = client.post(
        f"/api/v1/organizations/{owner['org_id']}/campaigns/{campaign['id']}/posts",
        json={"publishing_job_id": job_id},
        headers=auth_headers(owner["token"]),
    )
    assert attached.status_code == 200, attached.text
    detail = attached.json()
    assert len(detail["posts"]) == 1
    assert detail["posts"][0]["job_id"] == job_id
    assert detail["results"]["published_count"] == 1
    assert detail["results"]["totals"]["engagements"] is not None
    assert detail["results"]["platforms"][0]["platform"] == "INSTAGRAM"
    assert "does not purchase paid advertising" in detail["paid_disclaimer"]

    updated = client.patch(
        f"/api/v1/organizations/{owner['org_id']}/campaigns/{campaign['id']}",
        json={"status": "ACTIVE", "name": "December Coffee Push (live)"},
        headers=auth_headers(owner["token"]),
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["status"] == "ACTIVE"

    filtered = client.get(
        f"/api/v1/organizations/{owner['org_id']}/campaigns?status=ACTIVE&q=December",
        headers=auth_headers(owner["token"]),
    ).json()
    assert len(filtered) == 1

    detached = client.delete(
        f"/api/v1/organizations/{owner['org_id']}/campaigns/{campaign['id']}"
        f"/posts/{job_id}",
        headers=auth_headers(owner["token"]),
    )
    assert detached.status_code == 200, detached.text
    assert detached.json()["posts"] == []

    removed = client.delete(
        f"/api/v1/organizations/{owner['org_id']}/campaigns/{campaign['id']}",
        headers=auth_headers(owner["token"]),
    )
    assert removed.status_code == 200, removed.text
    listing = client.get(
        f"/api/v1/organizations/{owner['org_id']}/campaigns",
        headers=auth_headers(owner["token"]),
    ).json()
    assert listing == []

    missing = client.get(
        f"/api/v1/organizations/{owner['org_id']}/campaigns/{campaign['id']}",
        headers=auth_headers(owner["token"]),
    )
    assert missing.status_code == 404
