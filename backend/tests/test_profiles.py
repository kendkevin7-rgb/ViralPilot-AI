from tests.conftest import auth_headers, register


def _setup(client) -> tuple[str, str]:
    body = register(client).json()
    return body["access_token"], body["organizations"][0]["id"]


def test_business_profile_lifecycle_and_primary_rules(client):
    token, org_id = _setup(client)
    headers = auth_headers(token)

    created = client.post(
        f"/api/v1/organizations/{org_id}/business-profiles",
        json={
            "name": "Acme Coffee",
            "industry": "Food & Beverage",
            "description": "Specialty coffee roasted in Kigali.",
            "country": "rw",
            "city": "Kigali",
            "target_audience": "Coffee lovers",
            "brand_tone": "conversational",
        },
        headers=headers,
    )
    assert created.status_code == 201, created.text
    first = created.json()
    assert first["is_primary"] is True
    assert first["country"] == "RW"

    # FREE plan allows one profile only
    second_attempt = client.post(
        f"/api/v1/organizations/{org_id}/business-profiles",
        json={"name": "Acme Bakery", "industry": "Food & Beverage"},
        headers=headers,
    )
    assert second_attempt.status_code == 402
    assert second_attempt.json()["error_type"] == "plan_limit_reached"

    updated = client.patch(
        f"/api/v1/organizations/{org_id}/business-profiles/{first['id']}",
        json={"city": "Musanze", "brand_tone": "professional"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["city"] == "Musanze"
    assert updated.json()["brand_tone"] == "professional"

    dashboard = client.get(
        f"/api/v1/organizations/{org_id}/dashboard", headers=headers
    )
    assert dashboard.status_code == 200
    summary = dashboard.json()
    assert summary["business_profile_count"] == 1
    assert summary["setup"]["primary_profile_set"] is True
    assert summary["limits"]["business_profiles"] == 1

    deleted = client.delete(
        f"/api/v1/organizations/{org_id}/business-profiles/{first['id']}", headers=headers
    )
    assert deleted.status_code == 200

    empty = client.get(f"/api/v1/organizations/{org_id}/dashboard", headers=headers)
    assert empty.json()["business_profile_count"] == 0
    assert empty.json()["primary_profile"] is None


def test_profile_validation(client):
    token, org_id = _setup(client)
    response = client.post(
        f"/api/v1/organizations/{org_id}/business-profiles",
        json={"name": "X", "industry": "Y", "country": "RWA", "brand_tone": "loud"},
        headers=auth_headers(token),
    )
    assert response.status_code == 422
    fields = {error["field"] for error in response.json()["errors"]}
    assert "name" in fields
    assert "industry" in fields
    assert "country" in fields
    assert "brand_tone" in fields


def test_profile_requires_membership(client):
    first = register(client).json()
    second = register(client, email="intruder@example.com", organization_name="Other").json()
    org_id = first["organizations"][0]["id"]
    response = client.get(
        f"/api/v1/organizations/{org_id}/business-profiles",
        headers=auth_headers(second["access_token"]),
    )
    assert response.status_code == 404
