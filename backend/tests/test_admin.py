from app.core.security import hash_password
from app.models import PlatformRole, User
from tests.conftest import DEFAULT_PASSWORD, auth_headers, register


def _create_superadmin(session_factory, email: str = "admin@viralpilot.ai") -> None:
    with session_factory() as db:
        db.add(
            User(
                email=email,
                full_name="Platform Admin",
                password_hash=hash_password(DEFAULT_PASSWORD),
                platform_role=PlatformRole.SUPER_ADMIN,
                email_verified=True,
            )
        )
        db.commit()


def _login(client, email: str, password: str = DEFAULT_PASSWORD) -> str:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def test_normal_user_cannot_access_admin_api(client):
    tokens = register(client).json()
    response = client.get(
        "/api/v1/admin/stats", headers=auth_headers(tokens["access_token"])
    )
    assert response.status_code == 403


def test_superadmin_can_view_platform_stats(client, session_factory):
    register(client)
    _create_superadmin(session_factory)
    token = _login(client, "admin@viralpilot.ai")

    stats = client.get("/api/v1/admin/stats", headers=auth_headers(token))
    assert stats.status_code == 200, stats.text
    body = stats.json()
    assert body["total_users"] == 2
    assert body["total_organizations"] == 1
    assert body["total_business_profiles"] == 0

    organizations = client.get("/api/v1/admin/organizations", headers=auth_headers(token))
    assert organizations.status_code == 200
    assert organizations.json()["items"][0]["name"] == "Acme Studio"

    users = client.get("/api/v1/admin/users", headers=auth_headers(token))
    assert users.status_code == 200
    assert users.json()["total"] == 2


def test_superadmin_can_disable_user_but_not_self(client, session_factory):
    register(client)
    _create_superadmin(session_factory)
    admin_token = _login(client, "admin@viralpilot.ai")

    users = client.get("/api/v1/admin/users", headers=auth_headers(admin_token)).json()
    owner = next(u for u in users["items"] if u["email"] == "owner@example.com")
    admin = next(u for u in users["items"] if u["email"] == "admin@viralpilot.ai")

    disabled = client.patch(
        f"/api/v1/admin/users/{owner['id']}/status",
        json={"is_active": False},
        headers=auth_headers(admin_token),
    )
    assert disabled.status_code == 200
    assert disabled.json()["is_active"] is False

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@example.com", "password": DEFAULT_PASSWORD},
    )
    assert login.status_code == 403

    self_disable = client.patch(
        f"/api/v1/admin/users/{admin['id']}/status",
        json={"is_active": False},
        headers=auth_headers(admin_token),
    )
    assert self_disable.status_code == 400


def test_audit_log_records_are_visible_to_admins(client):
    registered = register(client).json()
    token = registered["access_token"]
    org_id = registered["organizations"][0]["id"]
    response = client.get(
        f"/api/v1/organizations/{org_id}/audit-logs", headers=auth_headers(token)
    )
    assert response.status_code == 200, response.text
    actions = {item["action"] for item in response.json()["items"]}
    assert "auth.registered" in actions
    assert "organization.created" in actions
