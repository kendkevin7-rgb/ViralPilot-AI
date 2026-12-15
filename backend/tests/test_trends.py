from sqlalchemy import select

from app.models import Organization, PlanTier, Subscription
from tests.conftest import auth_headers, register


def _owner(client, email: str = "trends@example.com", org: str = "Trend Studio") -> dict:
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


def _refresh(client, token: str, org_id: str, platforms: list[str] | None = None):
    body = {"platforms": platforms} if platforms else None
    return client.post(
        f"/api/v1/organizations/{org_id}/trends/refresh",
        json=body,
        headers=auth_headers(token),
    )


def test_trend_refresh_scoring_filters_and_plan_gate(client, session_factory):
    owner = _owner(client)
    gate = client.get(
        f"/api/v1/organizations/{owner['org_id']}/trends",
        headers=auth_headers(owner["token"]),
    )
    assert gate.status_code == 402, gate.text
    assert gate.json()["error_type"] == "plan_upgrade_required"
    assert gate.json()["errors"]["feature"] == "trend_intelligence"

    _set_plan(session_factory, owner["org_id"], PlanTier.PROFESSIONAL)

    refreshed = _refresh(client, owner["token"], owner["org_id"], ["INSTAGRAM", "X"])
    assert refreshed.status_code == 200, refreshed.text
    overview = refreshed.json()
    assert overview["provider_mode"] == "mock"
    assert "Synthetic mock trend signals" in overview["data_note"]
    assert len(overview["items"]) >= 6
    assert {item["platform"] for item in overview["items"]} == {"INSTAGRAM", "X"}
    for item in overview["items"]:
        assert item["is_mock"] is True
        assert 0 <= item["score"] <= 100
        assert 0 <= item["confidence"] <= 1
        assert item["direction"] in {"RISING", "STEADY", "COOLING"}
        assert item["search_interest"] is None or 0 <= item["search_interest"] <= 100

    filtered = client.get(
        f"/api/v1/organizations/{owner['org_id']}/trends",
        params={"platform": "X", "category": "HASHTAG"},
        headers=auth_headers(owner["token"]),
    )
    assert filtered.status_code == 200, filtered.text
    assert filtered.json()["items"]
    assert all(
        item["platform"] == "X" and item["category"] == "HASHTAG"
        for item in filtered.json()["items"]
    )

    first = overview["items"][0]
    search = client.get(
        f"/api/v1/organizations/{owner['org_id']}/trends",
        params={"q": first["name"][:6]},
        headers=auth_headers(owner["token"]),
    )
    assert search.status_code == 200
    assert any(item["id"] == first["id"] for item in search.json()["items"])

    detail = client.get(
        f"/api/v1/organizations/{owner['org_id']}/trends/{first['id']}",
        headers=auth_headers(owner["token"]),
    )
    assert detail.status_code == 200, detail.text
    assert detail.json()["observations"]
    assert detail.json()["observations"][-1]["score"] == first["score"]

    second = _refresh(client, owner["token"], owner["org_id"], [first["platform"]])
    assert second.status_code == 200
    detail_again = client.get(
        f"/api/v1/organizations/{owner['org_id']}/trends/{first['id']}",
        headers=auth_headers(owner["token"]),
    )
    assert len(detail_again.json()["observations"]) >= 2


def test_trend_recommendations_and_rbac(client, session_factory):
    owner = _owner(client, email="trend-rbac@example.com", org="Trend RBAC")
    _set_plan(session_factory, owner["org_id"], PlanTier.PROFESSIONAL)
    assert _refresh(client, owner["token"], owner["org_id"]).status_code == 200

    invited = client.post(
        f"/api/v1/organizations/{owner['org_id']}/invitations",
        json={"email": "trend-analyst@example.com", "role": "ANALYST"},
        headers=auth_headers(owner["token"]),
    )
    assert invited.status_code == 201, invited.text
    invite_token = invited.json()["debug_invite_url"].split("token=")[-1]
    analyst_reg = register(
        client, email="trend-analyst@example.com", organization_name="Analyst Trends"
    )
    analyst_headers = auth_headers(analyst_reg.json()["access_token"])
    accepted = client.post(
        "/api/v1/invitations/accept",
        json={"token": invite_token},
        headers=analyst_headers,
    )
    assert accepted.status_code == 200, accepted.text

    read = client.get(
        f"/api/v1/organizations/{owner['org_id']}/trends",
        headers=analyst_headers,
    )
    assert read.status_code == 200
    denied = _refresh(client, analyst_reg.json()["access_token"], owner["org_id"])
    assert denied.status_code == 403

    recommendations = client.get(
        f"/api/v1/organizations/{owner['org_id']}/trends/recommendations",
        headers=analyst_headers,
    )
    assert recommendations.status_code == 200, recommendations.text
    body = recommendations.json()
    assert body["items"]
    assert body["provider_mode"] == "mock"
    assert any(item["reason"] for item in body["items"])
    assert all(item["trend"]["is_mock"] for item in body["items"])


def test_trend_tenant_isolation(client, session_factory):
    owner = _owner(client, email="trend-owner@example.com", org="Trend Owner")
    other = _owner(client, email="trend-other@example.com", org="Trend Other")
    _set_plan(session_factory, owner["org_id"], PlanTier.PROFESSIONAL)
    _set_plan(session_factory, other["org_id"], PlanTier.PROFESSIONAL)
    refreshed = _refresh(client, owner["token"], owner["org_id"], ["LINKEDIN"])
    assert refreshed.status_code == 200
    trend_id = refreshed.json()["items"][0]["id"]

    hidden = client.get(
        f"/api/v1/organizations/{other['org_id']}/trends/{trend_id}",
        headers=auth_headers(other["token"]),
    )
    assert hidden.status_code == 404

    empty = client.get(
        f"/api/v1/organizations/{other['org_id']}/trends",
        headers=auth_headers(other["token"]),
    )
    assert empty.status_code == 200
    assert empty.json()["items"] == []
