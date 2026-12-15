from urllib.parse import parse_qs, urlparse

from tests.conftest import auth_headers, register


def _owner(client, email: str = "owner@example.com", org: str = "Acme Studio") -> dict:
    response = register(client, email=email, organization_name=org)
    assert response.status_code == 201, response.text
    body = response.json()
    return {
        "token": body["access_token"],
        "refresh": body["refresh_token"],
        "org_id": body["organizations"][0]["id"],
    }


def _invite(client, owner_token: str, org_id: str, email: str, role: str) -> dict:
    response = client.post(
        f"/api/v1/organizations/{org_id}/invitations",
        json={"email": email, "role": role},
        headers=auth_headers(owner_token),
    )
    assert response.status_code == 201, response.text
    return response.json()


def _invite_token(invitation: dict) -> str:
    url = invitation["debug_invite_url"]
    query = parse_qs(urlparse(url).query)
    return query["token"][0]


def _accept_as_new_user(client, invitation: dict, email: str) -> dict:
    token = _invite_token(invitation)
    registered = register(client, email=email, organization_name=f"{email} Org")
    assert registered.status_code == 201, registered.text
    access = registered.json()["access_token"]
    accepted = client.post(
        "/api/v1/invitations/accept",
        json={"token": token},
        headers=auth_headers(access),
    )
    assert accepted.status_code == 200, accepted.text
    return {
        "token": access,
        "org_id": accepted.json()["organization_id"],
        "role": accepted.json()["role"],
    }


def test_analyst_can_read_but_not_write(client):
    owner = _owner(client)
    invitation = _invite(
        client, owner["token"], owner["org_id"], "analyst@example.com", "ANALYST"
    )
    analyst = _accept_as_new_user(client, invitation, "analyst@example.com")
    assert analyst["role"] == "ANALYST"

    read = client.get(
        f"/api/v1/organizations/{owner['org_id']}/business-profiles",
        headers=auth_headers(analyst["token"]),
    )
    assert read.status_code == 200

    create_profile = client.post(
        f"/api/v1/organizations/{owner['org_id']}/business-profiles",
        json={"name": "Analyst Brand", "industry": "Retail"},
        headers=auth_headers(analyst["token"]),
    )
    assert create_profile.status_code == 403

    update_org = client.patch(
        f"/api/v1/organizations/{owner['org_id']}",
        json={"name": "Hijacked"},
        headers=auth_headers(analyst["token"]),
    )
    assert update_org.status_code == 403

    invite = client.post(
        f"/api/v1/organizations/{owner['org_id']}/invitations",
        json={"email": "friend@example.com", "role": "ANALYST"},
        headers=auth_headers(analyst["token"]),
    )
    assert invite.status_code == 403

    members = client.get(
        f"/api/v1/organizations/{owner['org_id']}/members",
        headers=auth_headers(analyst["token"]),
    )
    assert members.status_code == 200
    assert len(members.json()) == 2


def test_tenant_isolation_between_organizations(client):
    owner_a = _owner(client, email="a@example.com", org="Alpha Co")
    owner_b = _owner(client, email="b@example.com", org="Beta Co")

    foreign_view = client.get(
        f"/api/v1/organizations/{owner_a['org_id']}/business-profiles",
        headers=auth_headers(owner_b["token"]),
    )
    assert foreign_view.status_code == 404

    foreign_members = client.get(
        f"/api/v1/organizations/{owner_a['org_id']}/members",
        headers=auth_headers(owner_b["token"]),
    )
    assert foreign_members.status_code == 404


def test_cannot_remove_last_owner(client):
    owner = _owner(client)
    members = client.get(
        f"/api/v1/organizations/{owner['org_id']}/members",
        headers=auth_headers(owner["token"]),
    ).json()
    owner_membership = members[0]
    response = client.delete(
        f"/api/v1/organizations/{owner['org_id']}/members/{owner_membership['id']}",
        headers=auth_headers(owner["token"]),
    )
    assert response.status_code == 409
    assert response.json()["error_type"] == "last_owner"


def test_admin_can_manage_below_own_rank_and_role_update(client):
    owner = _owner(client)
    invitation = _invite(
        client, owner["token"], owner["org_id"], "manager@example.com", "MARKETING_MANAGER"
    )
    manager = _accept_as_new_user(client, invitation, "manager@example.com")

    members = client.get(
        f"/api/v1/organizations/{owner['org_id']}/members",
        headers=auth_headers(owner["token"]),
    ).json()
    manager_membership = next(m for m in members if m["email"] == "manager@example.com")

    promote = client.patch(
        f"/api/v1/organizations/{owner['org_id']}/members/{manager_membership['id']}",
        json={"role": "ADMIN"},
        headers=auth_headers(owner["token"]),
    )
    assert promote.status_code == 200, promote.text
    assert promote.json()["role"] == "ADMIN"

    demote_self = client.patch(
        f"/api/v1/organizations/{owner['org_id']}/members/{manager_membership['id']}",
        json={"role": "ANALYST"},
        headers=auth_headers(manager["token"]),
    )
    assert demote_self.status_code == 400
    assert demote_self.json()["error_type"] == "cannot_change_own_role"


def test_free_plan_team_limit_enforced(client):
    owner = _owner(client)
    _invite(client, owner["token"], owner["org_id"], "two@example.com", "ANALYST")
    _invite(client, owner["token"], owner["org_id"], "three@example.com", "ANALYST")
    fourth = client.post(
        f"/api/v1/organizations/{owner['org_id']}/invitations",
        json={"email": "four@example.com", "role": "ANALYST"},
        headers=auth_headers(owner["token"]),
    )
    assert fourth.status_code == 402
    assert fourth.json()["error_type"] == "plan_limit_reached"


def test_invitation_email_must_match(client):
    owner = _owner(client)
    invitation = _invite(
        client, owner["token"], owner["org_id"], "invited@example.com", "ANALYST"
    )
    wrong_user = register(client, email="other@example.com", organization_name="Other Org")
    assert wrong_user.status_code == 201
    token = _invite_token(invitation)
    response = client.post(
        "/api/v1/invitations/accept",
        json={"token": token},
        headers=auth_headers(wrong_user.json()["access_token"]),
    )
    assert response.status_code == 403
    assert response.json()["error_type"] == "invitation_email_mismatch"


def test_member_role_cannot_be_set_to_owner(client):
    owner = _owner(client)
    invitation = _invite(
        client, owner["token"], owner["org_id"], "person@example.com", "ANALYST"
    )
    _accept_as_new_user(client, invitation, "person@example.com")
    members = client.get(
        f"/api/v1/organizations/{owner['org_id']}/members",
        headers=auth_headers(owner["token"]),
    ).json()
    target = next(m for m in members if m["email"] == "person@example.com")
    response = client.patch(
        f"/api/v1/organizations/{owner['org_id']}/members/{target['id']}",
        json={"role": "OWNER"},
        headers=auth_headers(owner["token"]),
    )
    assert response.status_code in (400, 403)
    assert response.json()["error_type"] in ("invalid_role", "owner_protected")
