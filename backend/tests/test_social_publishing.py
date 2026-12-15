from datetime import timedelta
from urllib.parse import urlparse

from app.core.crypto import decrypt_secret
from app.core.security import utcnow
from app.services.publishing_service import process_due_jobs
from app.services.social.base import PublishError, PublishResult
from tests.conftest import auth_headers, register

PROJECT_PAYLOAD = {
    "product_name": "Kigali Gold Coffee",
    "product_description": (
        "Single-origin Arabica roasted weekly in Kigali for offices and home brewers."
    ),
    "price": "RWF 12,000 / 500g",
    "promotion": "Free delivery in Kigali this week",
    "target_audience": "Coffee lovers and office managers in Kigali",
    "objective": "SALES",
    "tone": "promotional",
}


def _owner(client, email: str = "social@example.com", org: str = "Social Studio") -> dict:
    response = register(client, email=email, organization_name=org)
    assert response.status_code == 201, response.text
    body = response.json()
    return {"token": body["access_token"], "org_id": body["organizations"][0]["id"]}


def _connect(client, token: str, org_id: str, platform: str = "INSTAGRAM") -> dict:
    started = client.post(
        f"/api/v1/organizations/{org_id}/social-accounts/connect/{platform}",
        headers=auth_headers(token),
    )
    assert started.status_code == 200, started.text
    body = started.json()
    assert body["is_mock"] is True
    assert body["provider_mode"] == "mock"
    parsed = urlparse(body["authorize_url"])
    assert parsed.path == "/api/v1/social-oauth/callback"
    callback = client.get(
        f"{parsed.path}?{parsed.query}", follow_redirects=False
    )
    assert callback.status_code == 303, callback.text
    assert f"connected={platform}" in callback.headers["location"]
    listing = client.get(
        f"/api/v1/organizations/{org_id}/social-accounts",
        headers=auth_headers(token),
    )
    assert listing.status_code == 200, listing.text
    accounts = listing.json()["items"]
    return next(account for account in accounts if account["platform"] == platform)


def _approved_variant(
    client, token: str, org_id: str, platforms: tuple[str, ...] = ("INSTAGRAM",)
) -> dict:
    created = client.post(
        f"/api/v1/organizations/{org_id}/ad-projects",
        json=PROJECT_PAYLOAD,
        headers=auth_headers(token),
    )
    assert created.status_code == 201, created.text
    project = created.json()
    generated = client.post(
        f"/api/v1/organizations/{org_id}/ad-projects/{project['id']}/generate",
        json={"platforms": list(platforms)},
        headers=auth_headers(token),
    )
    assert generated.status_code == 200, generated.text
    variants = generated.json()["variants"]
    for variant in variants:
        approved = client.post(
            f"/api/v1/organizations/{org_id}/ad-projects/{project['id']}"
            f"/variants/{variant['id']}/approve",
            headers=auth_headers(token),
        )
        assert approved.status_code == 200, approved.text
    return {"project_id": project["id"], "variants": {v["platform"]: v for v in variants}}


def _schedule(
    client,
    token: str,
    org_id: str,
    *,
    variant_id: str,
    account_ids: list[str],
    scheduled_for: str | None = None,
    timezone: str = "Africa/Kigali",
    idempotency_key: str | None = None,
):
    payload = {
        "variant_id": variant_id,
        "social_account_ids": account_ids,
        "scheduled_for": scheduled_for
        or (utcnow() + timedelta(days=1)).isoformat(),
        "timezone": timezone,
    }
    if idempotency_key:
        payload["idempotency_key"] = idempotency_key
    return client.post(
        f"/api/v1/organizations/{org_id}/publishing-jobs",
        json=payload,
        headers=auth_headers(token),
    )


def test_mock_oauth_connect_encrypts_tokens_and_health_check(client, session_factory):
    from app.models import OAuthCredential

    owner = _owner(client)
    account = _connect(client, owner["token"], owner["org_id"])

    listing = client.get(
        f"/api/v1/organizations/{owner['org_id']}/social-accounts",
        headers=auth_headers(owner["token"]),
    ).json()
    assert listing["used"] == 1
    assert listing["limit"] == 1
    assert listing["remaining"] == 0
    assert account["status"] == "CONNECTED"
    assert account["is_mock"] is True
    assert account["account_name"].endswith("demo account")

    with session_factory() as db:
        credential = db.query(OAuthCredential).one()
        assert credential.encrypted_access_token != ""
        assert not credential.encrypted_access_token.startswith("mock-access-")
        plaintext = decrypt_secret(credential.encrypted_access_token)
        assert plaintext.startswith("mock-access-")
        assert credential.encrypted_refresh_token is not None
        assert credential.scopes == ["mock.read", "mock.publish"]

    checked = client.post(
        f"/api/v1/organizations/{owner['org_id']}/social-accounts/{account['id']}/check",
        headers=auth_headers(owner["token"]),
    )
    assert checked.status_code == 200, checked.text
    assert checked.json()["last_health_check_at"] is not None
    assert checked.json()["status"] == "CONNECTED"

    disconnected = client.delete(
        f"/api/v1/organizations/{owner['org_id']}/social-accounts/{account['id']}",
        headers=auth_headers(owner["token"]),
    )
    assert disconnected.status_code == 200, disconnected.text
    with session_factory() as db:
        assert db.query(OAuthCredential).count() == 0
    listing = client.get(
        f"/api/v1/organizations/{owner['org_id']}/social-accounts",
        headers=auth_headers(owner["token"]),
    ).json()
    assert listing["used"] == 0
    assert listing["items"][0]["status"] == "DISCONNECTED"

    reconnected = _connect(client, owner["token"], owner["org_id"])
    assert reconnected["status"] == "CONNECTED"
    assert reconnected["id"] == account["id"]


def test_social_account_plan_quota(client):
    owner = _owner(client, email="quota-social@example.com")
    _connect(client, owner["token"], owner["org_id"], "INSTAGRAM")

    blocked = client.post(
        f"/api/v1/organizations/{owner['org_id']}/social-accounts/connect/TIKTOK",
        headers=auth_headers(owner["token"]),
    )
    assert blocked.status_code == 402
    assert blocked.json()["error_type"] == "plan_limit_reached"

    accounts = client.get(
        f"/api/v1/organizations/{owner['org_id']}/social-accounts",
        headers=auth_headers(owner["token"]),
    ).json()["items"]
    instagram = next(item for item in accounts if item["platform"] == "INSTAGRAM")
    client.delete(
        f"/api/v1/organizations/{owner['org_id']}/social-accounts/{instagram['id']}",
        headers=auth_headers(owner["token"]),
    )
    _connect(client, owner["token"], owner["org_id"], "TIKTOK")


def test_scheduling_validation_calendar_and_cancellation(client):
    owner = _owner(client, email="calendar@example.com")
    account = _connect(client, owner["token"], owner["org_id"])
    content = _approved_variant(
        client, owner["token"], owner["org_id"], platforms=("INSTAGRAM", "X")
    )
    instagram_variant = content["variants"]["INSTAGRAM"]
    x_variant = content["variants"]["X"]

    not_approved = client.post(
        f"/api/v1/organizations/{owner['org_id']}/ad-projects",
        json=PROJECT_PAYLOAD,
        headers=auth_headers(owner["token"]),
    ).json()
    client.post(
        f"/api/v1/organizations/{owner['org_id']}/ad-projects/{not_approved['id']}/generate",
        json={"platforms": ["INSTAGRAM"]},
        headers=auth_headers(owner["token"]),
    )
    draft_detail = client.get(
        f"/api/v1/organizations/{owner['org_id']}/ad-projects/{not_approved['id']}",
        headers=auth_headers(owner["token"]),
    ).json()
    draft_variant = draft_detail["variants"][0]

    rejected = _schedule(
        client,
        owner["token"],
        owner["org_id"],
        variant_id=draft_variant["id"],
        account_ids=[account["id"]],
    )
    assert rejected.status_code == 409
    assert rejected.json()["error_type"] == "variant_not_approved"

    mismatch = _schedule(
        client,
        owner["token"],
        owner["org_id"],
        variant_id=x_variant["id"],
        account_ids=[account["id"]],
    )
    assert mismatch.status_code == 422
    assert mismatch.json()["error_type"] == "platform_mismatch"

    naive = _schedule(
        client,
        owner["token"],
        owner["org_id"],
        variant_id=instagram_variant["id"],
        account_ids=[account["id"]],
        scheduled_for="2027-01-05T09:00:00",
    )
    assert naive.status_code == 422

    scheduled_for = "2027-01-05T09:00:00+02:00"
    first = _schedule(
        client,
        owner["token"],
        owner["org_id"],
        variant_id=instagram_variant["id"],
        account_ids=[account["id"]],
        scheduled_for=scheduled_for,
        idempotency_key="calendar-smoke-1",
    )
    assert first.status_code == 201, first.text
    job = first.json()[0]
    assert job["status"] == "SCHEDULED"
    assert job["platform"] == "INSTAGRAM"
    assert job["account"]["id"] == account["id"]
    assert job["timezone"] == "Africa/Kigali"

    duplicate = _schedule(
        client,
        owner["token"],
        owner["org_id"],
        variant_id=instagram_variant["id"],
        account_ids=[account["id"]],
        scheduled_for=scheduled_for,
        idempotency_key="calendar-smoke-1",
    )
    assert duplicate.status_code == 201, duplicate.text
    assert duplicate.json()[0]["id"] == job["id"]

    listing = client.get(
        f"/api/v1/organizations/{owner['org_id']}/publishing-jobs",
        headers=auth_headers(owner["token"]),
    )
    assert listing.status_code == 200, listing.text
    assert len(listing.json()) == 1

    windowed = client.get(
        f"/api/v1/organizations/{owner['org_id']}/publishing-jobs",
        params={"start": "2027-01-01T00:00:00+00:00", "end": "2027-02-01T00:00:00+00:00"},
        headers=auth_headers(owner["token"]),
    )
    assert windowed.status_code == 200
    assert len(windowed.json()) == 1

    options = client.get(
        f"/api/v1/organizations/{owner['org_id']}/publishing-jobs/options",
        headers=auth_headers(owner["token"]),
    )
    assert options.status_code == 200, options.text
    option_data = options.json()
    assert any(item["variant_id"] == instagram_variant["id"] for item in option_data["variants"])
    assert any(item["id"] == account["id"] for item in option_data["accounts"])
    assert option_data["provider_mode"] == "mock"

    cancelled = client.post(
        f"/api/v1/organizations/{owner['org_id']}/publishing-jobs/{job['id']}/cancel",
        headers=auth_headers(owner["token"]),
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "CANCELLED"
    twice = client.post(
        f"/api/v1/organizations/{owner['org_id']}/publishing-jobs/{job['id']}/cancel",
        headers=auth_headers(owner["token"]),
    )
    assert twice.status_code == 409
    retry_cancelled = client.post(
        f"/api/v1/organizations/{owner['org_id']}/publishing-jobs/{job['id']}/retry",
        headers=auth_headers(owner["token"]),
    )
    assert retry_cancelled.status_code == 409


class FlakyProvider:
    name = "flaky"
    is_mock = True

    def __init__(self) -> None:
        self.calls = 0

    def publish(self, *, account, access_token, content) -> PublishResult:
        self.calls += 1
        if self.calls == 1:
            raise PublishError("Simulated provider outage.")
        return PublishResult(external_post_id="provider_post_123", http_status=201)


class AlwaysFailProvider:
    name = "always-fail"
    is_mock = True

    def publish(self, *, account, access_token, content) -> PublishResult:
        raise PublishError("Simulated permanent outage.")


class SuccessProvider:
    name = "success"
    is_mock = True

    def publish(self, *, account, access_token, content) -> PublishResult:
        return PublishResult(external_post_id="manual_retry_post", http_status=200)


def _job_from_db(session_factory, job_id: str):
    from app.models import PublishingJob

    with session_factory() as db:
        job = db.get(PublishingJob, job_id)
        assert job is not None
        return job


def test_worker_publishes_retries_and_marks_failures(client, session_factory):
    owner = _owner(client, email="worker@example.com")
    account = _connect(client, owner["token"], owner["org_id"])
    content = _approved_variant(client, owner["token"], owner["org_id"])
    variant = content["variants"]["INSTAGRAM"]

    scheduled = _schedule(
        client,
        owner["token"],
        owner["org_id"],
        variant_id=variant["id"],
        account_ids=[account["id"]],
        scheduled_for=(utcnow() - timedelta(minutes=5)).isoformat(),
    )
    assert scheduled.status_code == 201, scheduled.text
    job_id = scheduled.json()[0]["id"]

    flaky = FlakyProvider()
    with session_factory() as db:
        summary = process_due_jobs(db, provider_factory=lambda _platform: flaky)
    assert summary == {
        "processed": 1,
        "published": 0,
        "failed": 0,
        "retrying": 1,
        "skipped": 0,
    }
    job = _job_from_db(session_factory, job_id)
    assert job.status.value == "SCHEDULED"
    assert job.attempt_count == 1
    assert job.next_retry_at is not None
    assert "Simulated provider outage" in (job.last_error or "")

    with session_factory() as db:
        job = db.get(type(job), job_id)
        job.next_retry_at = utcnow() - timedelta(seconds=1)
        db.commit()

    with session_factory() as db:
        summary = process_due_jobs(db, provider_factory=lambda _platform: flaky)
    assert summary["published"] == 1
    detail = client.get(
        f"/api/v1/organizations/{owner['org_id']}/publishing-jobs/{job_id}",
        headers=auth_headers(owner["token"]),
    )
    assert detail.status_code == 200, detail.text
    data = detail.json()
    assert data["status"] == "PUBLISHED"
    assert data["external_post_id"] == "provider_post_123"
    assert data["attempt_count"] == 2
    assert [attempt["status"] for attempt in data["attempts"]] == ["FAILED", "SUCCESS"]

    failed_schedule = _schedule(
        client,
        owner["token"],
        owner["org_id"],
        variant_id=variant["id"],
        account_ids=[account["id"]],
        scheduled_for=(utcnow() - timedelta(minutes=5)).isoformat(),
    )
    failed_job_id = failed_schedule.json()[0]["id"]
    from app.models import PublishingJob

    with session_factory() as db:
        failed_job = db.get(PublishingJob, failed_job_id)
        assert failed_job is not None
        failed_job.max_attempts = 1
        db.commit()
    with session_factory() as db:
        summary = process_due_jobs(
            db, provider_factory=lambda _platform: AlwaysFailProvider()
        )
    assert summary["failed"] == 1
    failed_detail = client.get(
        f"/api/v1/organizations/{owner['org_id']}/publishing-jobs/{failed_job_id}",
        headers=auth_headers(owner["token"]),
    ).json()
    assert failed_detail["status"] == "FAILED"
    assert failed_detail["last_error"]

    manual_retry = client.post(
        f"/api/v1/organizations/{owner['org_id']}/publishing-jobs/{failed_job_id}/retry",
        headers=auth_headers(owner["token"]),
    )
    assert manual_retry.status_code == 200, manual_retry.text
    assert manual_retry.json()["status"] == "SCHEDULED"
    assert manual_retry.json()["attempt_count"] == 1

    with session_factory() as db:
        summary = process_due_jobs(
            db, provider_factory=lambda _platform: SuccessProvider()
        )
    assert summary["published"] == 1
    final = client.get(
        f"/api/v1/organizations/{owner['org_id']}/publishing-jobs/{failed_job_id}",
        headers=auth_headers(owner["token"]),
    ).json()
    assert final["status"] == "PUBLISHED"


def test_publishing_role_and_tenant_isolation(client):
    owner = _owner(client, email="publish-owner@example.com", org="Publish RBAC")
    other = _owner(client, email="publish-other@example.com", org="Other Publish")
    account = _connect(client, owner["token"], owner["org_id"])
    content = _approved_variant(client, owner["token"], owner["org_id"])
    variant = content["variants"]["INSTAGRAM"]

    invited = client.post(
        f"/api/v1/organizations/{owner['org_id']}/invitations",
        json={"email": "publish-analyst@example.com", "role": "ANALYST"},
        headers=auth_headers(owner["token"]),
    )
    assert invited.status_code == 201, invited.text
    invite_token = invited.json()["debug_invite_url"].split("token=")[-1]
    analyst_reg = register(
        client, email="publish-analyst@example.com", organization_name="Analyst Own Org"
    )
    analyst_headers = auth_headers(analyst_reg.json()["access_token"])
    assert client.post(
        "/api/v1/invitations/accept",
        json={"token": invite_token},
        headers=analyst_headers,
    ).status_code == 200

    assert client.get(
        f"/api/v1/organizations/{owner['org_id']}/publishing-jobs",
        headers=analyst_headers,
    ).status_code == 200
    assert client.post(
        f"/api/v1/organizations/{owner['org_id']}/social-accounts/connect/FACEBOOK",
        headers=analyst_headers,
    ).status_code == 403
    assert _schedule(
        client,
        analyst_reg.json()["access_token"],
        owner["org_id"],
        variant_id=variant["id"],
        account_ids=[account["id"]],
    ).status_code == 403
    assert client.delete(
        f"/api/v1/organizations/{owner['org_id']}/social-accounts/{account['id']}",
        headers=analyst_headers,
    ).status_code == 403

    created = _schedule(
        client,
        owner["token"],
        owner["org_id"],
        variant_id=variant["id"],
        account_ids=[account["id"]],
    )
    assert created.status_code == 201, created.text
    job_id = created.json()[0]["id"]
    foreign = client.get(
        f"/api/v1/organizations/{owner['org_id']}/publishing-jobs/{job_id}",
        headers=auth_headers(other["token"]),
    )
    assert foreign.status_code == 404
    foreign_accounts = client.get(
        f"/api/v1/organizations/{other['org_id']}/social-accounts",
        headers=auth_headers(owner["token"]),
    )
    assert foreign_accounts.status_code == 404


def test_bulk_scheduling_and_token_refresh(client, session_factory):
    from sqlalchemy import select

    from app.models import OAuthCredential, SocialAccount

    owner = _owner(client, email="bulk@example.com", org="Bulk Studio")
    account = _connect(client, owner["token"], owner["org_id"])
    content = _approved_variant(client, owner["token"], owner["org_id"])
    variant = content["variants"]["INSTAGRAM"]
    base = f"/api/v1/organizations/{owner['org_id']}/publishing-jobs"
    times = [
        "2027-02-01T08:00:00+02:00",
        "2027-02-02T08:00:00+02:00",
        "2027-02-03T08:00:00+02:00",
        "2027-02-02T08:00:00+02:00",
    ]
    payload = {
        "variant_id": variant["id"],
        "social_account_ids": [account["id"]],
        "scheduled_times": times,
        "timezone": "Africa/Kigali",
        "idempotency_key": "bulk-week-one",
    }
    created = client.post(
        f"{base}/bulk", json=payload, headers=auth_headers(owner["token"])
    )
    assert created.status_code == 201, created.text
    jobs = created.json()
    assert len(jobs) == 3
    assert len({job["id"] for job in jobs}) == 3
    assert [job["scheduled_for"] for job in jobs] == sorted(
        job["scheduled_for"] for job in jobs
    )
    assert all(job["status"] == "SCHEDULED" for job in jobs)

    repeated = client.post(
        f"{base}/bulk", json=payload, headers=auth_headers(owner["token"])
    )
    assert repeated.status_code == 201, repeated.text
    assert [job["id"] for job in repeated.json()] == [job["id"] for job in jobs]

    naive = client.post(
        f"{base}/bulk",
        json={**payload, "scheduled_times": ["2027-02-01T08:00:00"]},
        headers=auth_headers(owner["token"]),
    )
    assert naive.status_code == 422

    refreshed = client.post(
        f"/api/v1/organizations/{owner['org_id']}/social-accounts/"
        f"{account['id']}/refresh",
        headers=auth_headers(owner["token"]),
    )
    assert refreshed.status_code == 200, refreshed.text
    assert refreshed.json()["status"] == "CONNECTED"

    with session_factory() as db:
        stored = db.scalar(
            select(SocialAccount)
            .where(SocialAccount.id == account["id"])
            .join(OAuthCredential, OAuthCredential.social_account_id == SocialAccount.id)
        )
        credential = db.scalar(
            select(OAuthCredential).where(
                OAuthCredential.social_account_id == account["id"]
            )
        )
        assert stored is not None
        assert credential is not None
        assert credential.last_refreshed_at is not None
        assert credential.encrypted_refresh_token is not None
