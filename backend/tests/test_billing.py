from urllib.parse import urlparse

from sqlalchemy import select

from app.models import Invoice, Organization, PlanTier, Subscription
from tests.conftest import auth_headers, register


def _owner(client, email: str = "billing@example.com", org: str = "Billing Studio") -> dict:
    response = register(client, email=email, organization_name=org)
    assert response.status_code == 201, response.text
    body = response.json()
    return {"token": body["access_token"], "org_id": body["organizations"][0]["id"]}


def _connect(client, token: str, org_id: str, platform: str) -> dict:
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


def _checkout(client, token: str, org_id: str, plan: str):
    return client.post(
        f"/api/v1/organizations/{org_id}/billing/checkout",
        json={"plan": plan},
        headers=auth_headers(token),
    )


def test_billing_overview_and_mock_checkout(client, session_factory):
    owner = _owner(client)
    overview = client.get(
        f"/api/v1/organizations/{owner['org_id']}/billing",
        headers=auth_headers(owner["token"]),
    )
    assert overview.status_code == 200, overview.text
    body = overview.json()
    assert body["plan"] == "FREE"
    assert body["is_mock"] is True
    assert "Mock billing" in body["payment_note"]
    assert len(body["plans"]) == 5
    assert body["can_manage"] is True
    assert body["usage"]["business_profiles"]["limit"] == 1
    assert body["invoices"] == []

    upgraded = _checkout(client, owner["token"], owner["org_id"], "PROFESSIONAL")
    assert upgraded.status_code == 200, upgraded.text
    result = upgraded.json()
    assert result["activated"] is True
    assert result["is_mock"] is True
    assert result["amount_cents"] == 4900
    assert result["invoice"]["status"] == "PAID"
    assert result["invoice"]["plan"] == "PROFESSIONAL"

    overview = client.get(
        f"/api/v1/organizations/{owner['org_id']}/billing",
        headers=auth_headers(owner["token"]),
    ).json()
    assert overview["plan"] == "PROFESSIONAL"
    assert overview["plan_label"] == "Professional"
    assert overview["subscription_status"] == "ACTIVE"
    assert len(overview["invoices"]) == 1
    assert overview["invoice_count"] == 1

    notifications = client.get(
        f"/api/v1/organizations/{owner['org_id']}/notifications",
        headers=auth_headers(owner["token"]),
    ).json()
    assert any(item["type"] == "SUBSCRIPTION_EVENT" for item in notifications["items"])

    with session_factory() as db:
        organization = db.get(Organization, owner["org_id"])
        assert organization is not None
        assert organization.plan == PlanTier.PROFESSIONAL
        subscription = db.scalar(
            select(Subscription).where(Subscription.organization_id == owner["org_id"])
        )
        assert subscription is not None
        assert subscription.plan == PlanTier.PROFESSIONAL
        assert db.query(Invoice).count() == 1

    unchanged = _checkout(client, owner["token"], owner["org_id"], "PROFESSIONAL")
    assert unchanged.status_code == 409
    assert unchanged.json()["error_type"] == "plan_unchanged"


def test_downgrade_respects_usage_limits(client, session_factory):
    owner = _owner(client, email="downgrade@example.com")
    assert _checkout(client, owner["token"], owner["org_id"], "PROFESSIONAL").status_code == 200
    _connect(client, owner["token"], owner["org_id"], "INSTAGRAM")
    _connect(client, owner["token"], owner["org_id"], "X")

    blocked = _checkout(client, owner["token"], owner["org_id"], "FREE")
    assert blocked.status_code == 409, blocked.text
    body = blocked.json()
    assert body["error_type"] == "plan_limit_exceeded"
    assert body["errors"]["exceeded"]["social_accounts"] == {"used": 2, "limit": 1}

    downgraded = _checkout(client, owner["token"], owner["org_id"], "STARTER")
    assert downgraded.status_code == 200, downgraded.text
    assert downgraded.json()["amount_cents"] == 1900
    with session_factory() as db:
        organization = db.get(Organization, owner["org_id"])
        assert organization is not None
        assert organization.plan == PlanTier.STARTER


def test_billing_webhook_idempotency_and_secret(client, session_factory):
    owner = _owner(client, email="webhook@example.com")
    upgraded = _checkout(client, owner["token"], owner["org_id"], "BUSINESS")
    assert upgraded.status_code == 200, upgraded.text
    invoice_id = upgraded.json()["invoice"]["id"]
    with session_factory() as db:
        invoice = db.get(Invoice, invoice_id)
        assert invoice is not None
        external_ref = invoice.external_ref
    assert external_ref

    payload = {
        "event_id": "evt-mock-1",
        "type": "checkout.completed",
        "organization_id": owner["org_id"],
        "plan": "BUSINESS",
        "external_ref": external_ref,
    }
    first = client.post(
        "/api/v1/billing/webhook",
        json=payload,
        headers={"X-Mock-Billing-Secret": "dev-mock-billing-secret"},
    )
    assert first.status_code == 200, first.text
    assert first.json()["handled"] is True

    replay = client.post(
        "/api/v1/billing/webhook",
        json=payload,
        headers={"X-Mock-Billing-Secret": "dev-mock-billing-secret"},
    )
    assert replay.status_code == 200, replay.text
    assert replay.json()["handled"] is False

    bad_secret = client.post(
        "/api/v1/billing/webhook",
        json={**payload, "event_id": "evt-mock-2"},
        headers={"X-Mock-Billing-Secret": "wrong"},
    )
    assert bad_secret.status_code == 400
    assert bad_secret.json()["error_type"] == "invalid_billing_webhook"


def test_live_billing_provider_fails_honestly(client, monkeypatch):
    owner = _owner(client, email="live-billing@example.com")
    from app.services.billing.live_provider import LiveBillingProvider

    monkeypatch.setattr(
        "app.services.billing_service.build_provider", lambda: LiveBillingProvider()
    )
    response = _checkout(client, owner["token"], owner["org_id"], "PROFESSIONAL")
    assert response.status_code == 503, response.text
    assert response.json()["error_type"] == "billing_provider_not_configured"
