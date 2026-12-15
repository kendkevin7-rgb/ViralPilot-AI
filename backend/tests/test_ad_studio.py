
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


def _owner(client, email: str = "studio@example.com", org: str = "Ad Studio") -> dict:
    response = register(client, email=email, organization_name=org)
    assert response.status_code == 201, response.text
    body = response.json()
    return {"token": body["access_token"], "org_id": body["organizations"][0]["id"]}


def _create_project(client, token: str, org_id: str, **overrides) -> dict:
    response = client.post(
        f"/api/v1/organizations/{org_id}/ad-projects",
        json={**PROJECT_PAYLOAD, **overrides},
        headers=auth_headers(token),
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_generation_lifecycle_editing_approval_and_usage(client):
    owner = _owner(client)
    headers = auth_headers(owner["token"])
    project = _create_project(client, owner["token"], owner["org_id"])
    base = f"/api/v1/organizations/{owner['org_id']}/ad-projects/{project['id']}"

    assert project["status"] == "DRAFT"
    assert project["variants"] == []
    assert project["usage"]["used"] == 0
    assert project["usage"]["limit"] == 30
    assert project["usage"]["provider"] == "mock-template"

    generated = client.post(
        f"{base}/generate",
        json={"platforms": ["INSTAGRAM", "TIKTOK"]},
        headers=headers,
    )
    assert generated.status_code == 200, generated.text
    data = generated.json()
    assert data["status"] == "GENERATED"
    assert data["usage"]["used"] == 2
    assert data["usage"]["remaining"] == 28
    assert len(data["variants"]) == 2

    by_platform = {variant["platform"]: variant for variant in data["variants"]}
    instagram = by_platform["INSTAGRAM"]
    tiktok = by_platform["TIKTOK"]
    assert instagram["provider"] == "mock-template"
    assert instagram["format"]["label"] == "Instagram"
    assert len(instagram["caption"]) <= instagram["format"]["max_caption"]
    assert instagram["hashtags"]
    assert all(tag.startswith("#") for tag in instagram["hashtags"])
    assert tiktok["script"]
    assert "Kigali Gold Coffee" in instagram["caption"]
    assert "Free delivery in Kigali this week" in instagram["caption"]

    regenerated = client.post(
        f"{base}/generate", json={"platforms": ["INSTAGRAM"]}, headers=headers
    )
    assert regenerated.status_code == 200
    refreshed = regenerated.json()
    refreshed_by_platform = {variant["platform"]: variant for variant in refreshed["variants"]}
    assert refreshed_by_platform["INSTAGRAM"]["generation"] == 2
    assert refreshed_by_platform["TIKTOK"]["generation"] == 1
    assert refreshed["usage"]["used"] == 3

    edited = client.patch(
        f"{base}/variants/{refreshed_by_platform['INSTAGRAM']['id']}",
        json={
            "caption": "Edited caption for the weekend promotion.",
            "hashtags": ["Coffee", "#Kigali"],
        },
        headers=headers,
    )
    assert edited.status_code == 200, edited.text
    edited_variant = next(
        variant for variant in edited.json()["variants"] if variant["platform"] == "INSTAGRAM"
    )
    assert edited_variant["is_edited"] is True
    assert edited_variant["is_approved"] is False
    assert edited_variant["hashtags"] == ["#Coffee", "#Kigali"]
    assert edited.json()["status"] == "GENERATED"

    too_long = client.patch(
        f"{base}/variants/{edited_variant['id']}",
        json={"caption": "x" * 2300},
        headers=headers,
    )
    assert too_long.status_code == 422
    assert too_long.json()["error_type"] == "content_too_long"

    for variant in edited.json()["variants"]:
        approved = client.post(
            f"{base}/variants/{variant['id']}/approve", headers=headers
        )
        assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "APPROVED"
    assert all(variant["is_approved"] for variant in approved.json()["variants"])

    unapproved = client.post(
        f"{base}/variants/{edited_variant['id']}/unapprove", headers=headers
    )
    assert unapproved.status_code == 200
    assert unapproved.json()["status"] == "GENERATED"

    usage = client.get(
        f"/api/v1/organizations/{owner['org_id']}/ai/usage", headers=headers
    )
    assert usage.status_code == 200
    assert usage.json()["used"] == 3
    assert usage.json()["remaining"] == 27

    provider = client.get(
        f"/api/v1/organizations/{owner['org_id']}/ai/provider", headers=headers
    )
    assert provider.status_code == 200
    assert provider.json()["is_mock"] is True
    assert provider.json()["configured"] is False

    listed = client.get(
        f"/api/v1/organizations/{owner['org_id']}/ad-projects", headers=headers
    )
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert listed.json()[0]["variant_count"] == 2
    assert set(listed.json()[0]["platforms"]) == {"INSTAGRAM", "TIKTOK"}

    deleted = client.delete(base, headers=headers)
    assert deleted.status_code == 200
    assert client.get(
        f"/api/v1/organizations/{owner['org_id']}/ad-projects", headers=headers
    ).json() == []


def test_platform_limits_are_applied(client):
    owner = _owner(client, email="limits@example.com")
    project = _create_project(client, owner["token"], owner["org_id"])
    base = f"/api/v1/organizations/{owner['org_id']}/ad-projects/{project['id']}"
    response = client.post(
        f"{base}/generate",
        json={"platforms": ["X", "WHATSAPP", "LINKEDIN"]},
        headers=auth_headers(owner["token"]),
    )
    assert response.status_code == 200, response.text
    variants = {variant["platform"]: variant for variant in response.json()["variants"]}
    assert len(variants["X"]["caption"]) <= 280
    assert variants["X"]["script"] is None
    assert len(variants["X"]["hashtags"]) <= 3
    assert len(variants["WHATSAPP"]["caption"]) <= 1024
    assert variants["LINKEDIN"]["format"]["supports_script"] is True


def test_asset_upload_download_and_validation(client):
    owner = _owner(client, email="assets@example.com")
    project = _create_project(client, owner["token"], owner["org_id"])
    base = f"/api/v1/organizations/{owner['org_id']}/ad-projects/{project['id']}"
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64

    uploaded = client.post(
        f"{base}/assets",
        files={"file": ("product.png", png, "image/png")},
        headers=auth_headers(owner["token"]),
    )
    assert uploaded.status_code == 201, uploaded.text
    asset = uploaded.json()
    assert asset["kind"] == "IMAGE"
    assert asset["filename"] == "product.png"
    assert asset["size_bytes"] == len(png)

    downloaded = client.get(
        f"{base}/assets/{asset['id']}/file", headers=auth_headers(owner["token"])
    )
    assert downloaded.status_code == 200
    assert downloaded.headers["content-type"].startswith("image/png")
    assert downloaded.content == png

    unsupported = client.post(
        f"{base}/assets",
        files={"file": ("notes.txt", b"hello", "text/plain")},
        headers=auth_headers(owner["token"]),
    )
    assert unsupported.status_code == 415

    other = _owner(client, email="other-assets@example.com", org="Other Studio")
    foreign = client.get(
        f"{base}/assets/{asset['id']}/file", headers=auth_headers(other["token"])
    )
    assert foreign.status_code == 404

    deleted = client.delete(f"{base}/assets/{asset['id']}", headers=auth_headers(owner["token"]))
    assert deleted.status_code == 200
    missing = client.get(
        f"{base}/assets/{asset['id']}/file", headers=auth_headers(owner["token"])
    )
    assert missing.status_code == 404


def test_quota_enforced_and_events_not_created_on_rejection(client, session_factory):
    from app.models import AIUsageEvent

    owner = _owner(client, email="quota@example.com")
    project = _create_project(client, owner["token"], owner["org_id"])
    with session_factory() as db:
        for _ in range(30):
            db.add(
                AIUsageEvent(
                    organization_id=owner["org_id"],
                    platform="INSTAGRAM",
                    provider="mock-template",
                )
            )
        db.commit()

    response = client.post(
        f"/api/v1/organizations/{owner['org_id']}/ad-projects/{project['id']}/generate",
        json={"platforms": ["INSTAGRAM"]},
        headers=auth_headers(owner["token"]),
    )
    assert response.status_code == 402
    assert response.json()["error_type"] == "plan_limit_reached"

    usage = client.get(
        f"/api/v1/organizations/{owner['org_id']}/ai/usage",
        headers=auth_headers(owner["token"]),
    )
    assert usage.json()["used"] == 30
    assert usage.json()["remaining"] == 0


def test_role_permissions_and_tenant_isolation(client):
    owner = _owner(client, email="rbac-owner@example.com", org="RBAC Studio")
    other = _owner(client, email="rbac-other@example.com", org="Other RBAC Studio")
    project = _create_project(client, owner["token"], owner["org_id"])

    headers = auth_headers(owner["token"])
    invited = client.post(
        f"/api/v1/organizations/{owner['org_id']}/invitations",
        json={"email": "creator@example.com", "role": "CONTENT_CREATOR"},
        headers=headers,
    )
    assert invited.status_code == 201, invited.text
    invite_url = invited.json()["debug_invite_url"]
    token = invite_url.split("token=")[-1]

    creator_reg = register(
        client, email="creator@example.com", organization_name="Creator Owning Org"
    )
    creator_headers = auth_headers(creator_reg.json()["access_token"])
    accepted = client.post(
        "/api/v1/invitations/accept", json={"token": token}, headers=creator_headers
    )
    assert accepted.status_code == 200, accepted.text

    creator_project = client.post(
        f"/api/v1/organizations/{owner['org_id']}/ad-projects",
        json=PROJECT_PAYLOAD,
        headers=creator_headers,
    )
    assert creator_project.status_code == 201
    creator_base = (
        f"/api/v1/organizations/{owner['org_id']}/ad-projects/{creator_project.json()['id']}"
    )
    generated = client.post(
        f"{creator_base}/generate", json={"platforms": ["FACEBOOK"]}, headers=creator_headers
    )
    assert generated.status_code == 200
    variant_id = generated.json()["variants"][0]["id"]
    assert client.post(
        f"{creator_base}/variants/{variant_id}/approve", headers=creator_headers
    ).status_code == 403
    assert client.delete(creator_base, headers=creator_headers).status_code == 403

    analyst_reg = register(
        client, email="analyst-ads@example.com", organization_name="Analyst Owning Org"
    )
    analyst_headers = auth_headers(analyst_reg.json()["access_token"])
    analyst_invite = client.post(
        f"/api/v1/organizations/{owner['org_id']}/invitations",
        json={"email": "analyst-ads@example.com", "role": "ANALYST"},
        headers=headers,
    )
    assert analyst_invite.status_code == 201, analyst_invite.text
    analyst_token = analyst_invite.json()["debug_invite_url"].split("token=")[-1]
    assert client.post(
        "/api/v1/invitations/accept",
        json={"token": analyst_token},
        headers=analyst_headers,
    ).status_code == 200

    base = f"/api/v1/organizations/{owner['org_id']}/ad-projects"
    assert client.get(base, headers=analyst_headers).status_code == 200
    assert (
        client.post(base, json=PROJECT_PAYLOAD, headers=analyst_headers).status_code == 403
    )

    assert (
        client.get(
            f"/api/v1/organizations/{owner['org_id']}/ad-projects/{project['id']}",
            headers=auth_headers(other["token"]),
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/organizations/{owner['org_id']}/ad-projects/{project['id']}/generate",
            json={"platforms": ["X"]},
            headers=auth_headers(other["token"]),
        ).status_code
        == 404
    )

    owner_view = client.get(
        f"/api/v1/organizations/{owner['org_id']}/ad-projects/{creator_project.json()['id']}",
        headers=headers,
    )
    assert owner_view.status_code == 200
    assert owner_view.json()["variants"][0]["is_approved"] is False
