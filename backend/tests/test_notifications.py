from datetime import timedelta
from urllib.parse import urlparse

from app.core.email import outbox
from app.core.security import utcnow
from app.models import PublishingJob
from app.services.notification_service import notify_upcoming
from app.services.publishing_service import process_due_jobs
from app.services.social.base import SocialProviderError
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


def _owner(client, email: str = "notifications@example.com") -> dict:
    response = register(client, email=email, organization_name="Notify Studio")
    assert response.status_code == 201, response.text
    body = response.json()
    return {"token": body["access_token"], "org_id": body["organizations"][0]["id"]}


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


def _schedule_variant(
    client, token: str, org_id: str, account_id: str, *, minutes: int
) -> str:
    created = client.post(
        f"/api/v1/organizations/{org_id}/ad-projects",
        json=PROJECT_PAYLOAD,
        headers=auth_headers(token),
    ).json()
    generated = client.post(
        f"/api/v1/organizations/{org_id}/ad-projects/{created['id']}/generate",
        json={"platforms": ["INSTAGRAM"]},
        headers=auth_headers(token),
    ).json()
    variant = generated["variants"][0]
    client.post(
        f"/api/v1/organizations/{org_id}/ad-projects/{created['id']}"
        f"/variants/{variant['id']}/approve",
        headers=auth_headers(token),
    )
    scheduled = client.post(
        f"/api/v1/organizations/{org_id}/publishing-jobs",
        json={
            "variant_id": variant["id"],
            "social_account_ids": [account_id],
            "scheduled_for": (utcnow() + timedelta(minutes=minutes)).isoformat(),
            "timezone": "Africa/Kigali",
        },
        headers=auth_headers(token),
    )
    assert scheduled.status_code == 201, scheduled.text
    return scheduled.json()[0]["id"]


def _notifications(client, token: str, org_id: str) -> dict:
    response = client.get(
        f"/api/v1/organizations/{org_id}/notifications",
        headers=auth_headers(token),
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_publish_account_and_upcoming_notifications(client, session_factory):
    owner = _owner(client)
    account = _connect(client, owner["token"], owner["org_id"])
    assert _notifications(client, owner["token"], owner["org_id"])["items"] == []

    client.delete(
        f"/api/v1/organizations/{owner['org_id']}/social-accounts/{account['id']}",
        headers=auth_headers(owner["token"]),
    )
    listing = _notifications(client, owner["token"], owner["org_id"])
    assert any(item["type"] == "ACCOUNT_DISCONNECTED" for item in listing["items"])
    assert listing["unread_count"] == 1

    account = _connect(client, owner["token"], owner["org_id"])
    job_id = _schedule_variant(
        client, owner["token"], owner["org_id"], account["id"], minutes=30
    )
    with session_factory() as db:
        assert notify_upcoming(db) == 1
        db.commit()
        assert notify_upcoming(db) == 0
    listing = _notifications(client, owner["token"], owner["org_id"])
    upcoming = [item for item in listing["items"] if item["type"] == "UPCOMING_POST"]
    assert len(upcoming) == 1
    assert upcoming[0]["resource_id"] == job_id

    with session_factory() as db:
        job = db.get(PublishingJob, job_id)
        assert job is not None
        job.scheduled_for = utcnow() - timedelta(minutes=5)
        db.commit()
        assert process_due_jobs(db)["published"] == 1
    listing = _notifications(client, owner["token"], owner["org_id"])
    published = [item for item in listing["items"] if item["type"] == "PUBLISH_SUCCESS"]
    assert len(published) == 1
    assert published[0]["resource_id"] == job_id

    first = listing["items"][0]["id"]
    marked = client.post(
        f"/api/v1/organizations/{owner['org_id']}/notifications/{first}/read",
        headers=auth_headers(owner["token"]),
    )
    assert marked.status_code == 200, marked.text
    assert marked.json()["read_at"] is not None
    after = _notifications(client, owner["token"], owner["org_id"])
    assert after["unread_count"] == listing["unread_count"] - 1

    mark_all = client.post(
        f"/api/v1/organizations/{owner['org_id']}/notifications/read-all",
        headers=auth_headers(owner["token"]),
    )
    assert mark_all.status_code == 200, mark_all.text
    assert _notifications(client, owner["token"], owner["org_id"])["unread_count"] == 0


class AlwaysFailingProvider:
    name = "always-failing"

    def publish(self, account, access_token, content):
        raise SocialProviderError("Simulated platform outage for tests.")


def test_failed_publishing_notification_emails_managers(client, session_factory):
    owner = _owner(client, email="failure@example.com")
    account = _connect(client, owner["token"], owner["org_id"])
    job_id = _schedule_variant(
        client, owner["token"], owner["org_id"], account["id"], minutes=-5
    )
    with session_factory() as db:
        job = db.get(PublishingJob, job_id)
        assert job is not None
        job.max_attempts = 1
        db.commit()
        summary = process_due_jobs(db, provider_factory=lambda _platform: AlwaysFailingProvider())
        assert summary["failed"] == 1
    listing = _notifications(client, owner["token"], owner["org_id"])
    failures = [item for item in listing["items"] if item["type"] == "PUBLISH_FAILED"]
    assert len(failures) == 1
    assert failures[0]["resource_id"] == job_id
    assert any(
        "Publishing failed" in message.subject
        for message in outbox.messages
        if message.to == "failure@example.com"
    )


def test_notification_tenant_isolation(client, session_factory):
    first = _owner(client, email="tenant-a@example.com")
    second = _owner(client, email="tenant-b@example.com")
    account = _connect(client, first["token"], first["org_id"])
    client.delete(
        f"/api/v1/organizations/{first['org_id']}/social-accounts/{account['id']}",
        headers=auth_headers(first["token"]),
    )
    listing = _notifications(client, second["token"], second["org_id"])
    assert listing["items"] == []
    first_listing = _notifications(client, first["token"], first["org_id"])
    notification_id = first_listing["items"][0]["id"]
    stolen = client.post(
        f"/api/v1/organizations/{second['org_id']}/notifications/{notification_id}/read",
        headers=auth_headers(second["token"]),
    )
    assert stolen.status_code == 404
