from tests.conftest import (
    DEFAULT_PASSWORD,
    auth_headers,
    register,
    token_from_outbox,
)


def test_register_creates_user_organization_and_owner_membership(client):
    response = register(client)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["user"]["email"] == "owner@example.com"
    assert body["user"]["email_verified"] is False
    assert len(body["organizations"]) == 1
    organization = body["organizations"][0]
    assert organization["role"] == "OWNER"
    assert organization["plan"] == "FREE"
    assert organization["name"] == "Acme Studio"


def test_duplicate_email_rejected(client):
    assert register(client).status_code == 201
    duplicate = register(client, organization_name="Second Org")
    assert duplicate.status_code == 409
    assert duplicate.json()["error_type"] == "email_taken"


def test_weak_password_rejected(client):
    response = register(client, password="short")
    assert response.status_code == 422
    assert response.json()["error_type"] == "validation_error"


def test_login_and_me(client):
    register(client)
    wrong = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@example.com", "password": "WrongPassword123"},
    )
    assert wrong.status_code == 401
    assert wrong.json()["error_type"] == "invalid_credentials"

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@example.com", "password": DEFAULT_PASSWORD},
    )
    assert login.status_code == 200, login.text
    tokens = login.json()

    me = client.get("/api/v1/auth/me", headers=auth_headers(tokens["access_token"]))
    assert me.status_code == 200
    body = me.json()
    assert body["user"]["email"] == "owner@example.com"
    assert body["organizations"][0]["role"] == "OWNER"


def test_unauthenticated_access_rejected(client):
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.json()["error_type"] == "not_authenticated"


def test_refresh_rotation_and_logout(client):
    tokens = register(client).json()
    refreshed = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert refreshed.status_code == 200, refreshed.text
    new_tokens = refreshed.json()
    assert new_tokens["refresh_token"] != tokens["refresh_token"]

    reused = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert reused.status_code == 401
    assert reused.json()["error_type"] == "token_reuse_detected"

    logout = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": new_tokens["refresh_token"]},
        headers=auth_headers(new_tokens["access_token"]),
    )
    assert logout.status_code == 200


def test_email_verification_flow(client):
    register(client)
    token = token_from_outbox("Verify your ViralPilot AI email")
    response = client.post("/api/v1/auth/verify-email", json={"token": token})
    assert response.status_code == 200, response.text

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@example.com", "password": DEFAULT_PASSWORD},
    )
    me = client.get(
        "/api/v1/auth/me", headers=auth_headers(login.json()["access_token"])
    )
    assert me.json()["user"]["email_verified"] is True


def test_password_reset_flow(client):
    register(client)
    forgot = client.post(
        "/api/v1/auth/forgot-password", json={"email": "owner@example.com"}
    )
    assert forgot.status_code == 200

    token = token_from_outbox("Reset your ViralPilot AI password")
    new_password = "BrandNewPassword99!"
    reset = client.post(
        "/api/v1/auth/reset-password",
        json={"token": token, "new_password": new_password},
    )
    assert reset.status_code == 200, reset.text

    old_login = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@example.com", "password": DEFAULT_PASSWORD},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@example.com", "password": new_password},
    )
    assert new_login.status_code == 200


def test_change_password_revokes_sessions(client):
    tokens = register(client).json()
    changed = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": DEFAULT_PASSWORD, "new_password": "AnotherPassword77!"},
        headers=auth_headers(tokens["access_token"]),
    )
    assert changed.status_code == 200, changed.text

    refresh = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert refresh.status_code == 401


def test_invalid_refresh_token_rejected(client):
    response = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": "x" * 60}
    )
    assert response.status_code == 401
    assert response.json()["error_type"] == "invalid_refresh_token"
