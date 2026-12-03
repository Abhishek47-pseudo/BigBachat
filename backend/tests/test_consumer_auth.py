"""Sprint 1 tests: Consumer authentication, token rotation, CSRF, sessions, and profile."""

from __future__ import annotations

import pytest


def _register_and_login(client, email="alice@example.com", password="StrongPassword123!", full_name="Alice Sharma"):
    reg = client.post(
        "/api/auth/register",
        json={"full_name": full_name, "email": email, "password": password},
    )
    assert reg.status_code == 201, reg.text
    verify_tok = reg.json().get("verification_token")
    login = client.post(
        "/api/auth/login",
        json={"email": email, "password": password, "device_information": "pytest-device"},
    )
    assert login.status_code == 200, login.text
    return reg.json(), verify_tok, login.json()


def test_register_verify_and_login_flow(client):
    reg_data, verify_tok, login_data = _register_and_login(client, email="verify_flow@example.com")
    assert reg_data["user"]["email"] == "verify_flow@example.com"
    assert reg_data["user"]["email_verified"] is False
    assert verify_tok

    # Verify email
    v_res = client.post("/api/auth/verify-email", json={"token": verify_tok})
    assert v_res.status_code == 200
    assert v_res.json()["user"]["email_verified"] is True

    # Single-use token cannot be replayed
    replay = client.post("/api/auth/verify-email", json={"token": verify_tok})
    assert replay.status_code == 400

    # Access protected /api/auth/me
    me = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {login_data['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "verify_flow@example.com"
    assert me.json()["user"]["email_verified"] is True


def test_duplicate_email_and_weak_password(client):
    _register_and_login(client, email="dup@example.com")
    dup = client.post(
        "/api/auth/register",
        json={"full_name": "Dup", "email": "DUP@example.com", "password": "StrongPassword123!"},
    )
    assert dup.status_code == 409

    weak = client.post(
        "/api/auth/register",
        json={"full_name": "Weak", "email": "weak@example.com", "password": "short"},
    )
    assert weak.status_code == 422


def test_refresh_token_rotation_and_reuse_detection(client):
    _, _, login_data = _register_and_login(client, email="rotate@example.com")
    old_refresh = login_data["refresh_token"]

    # Rotate once
    rot = client.post("/api/auth/refresh", json={"refresh_token": old_refresh})
    assert rot.status_code == 200
    new_refresh = rot.json()["refresh_token"]
    new_access = rot.json()["access_token"]
    assert new_refresh != old_refresh

    # New access token works
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {new_access}"})
    assert me.status_code == 200

    # Replaying old_refresh triggers reuse detection and revokes all sessions!
    reuse = client.post("/api/auth/refresh", json={"refresh_token": old_refresh})
    assert reuse.status_code == 401

    # Even the previously valid new_refresh and new_access are now revoked
    after_reuse_refresh = client.post("/api/auth/refresh", json={"refresh_token": new_refresh})
    assert after_reuse_refresh.status_code == 401
    after_reuse_me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {new_access}"})
    assert after_reuse_me.status_code == 401


def test_logout_and_session_revocation(client):
    _, _, login_data = _register_and_login(client, email="logout@example.com")
    headers = {"Authorization": f"Bearer {login_data['access_token']}"}

    sessions = client.get("/api/auth/sessions", headers=headers)
    assert sessions.status_code == 200
    assert len(sessions.json()["sessions"]) >= 1

    out = client.post(
        "/api/auth/logout",
        json={"refresh_token": login_data["refresh_token"]},
        headers=headers,
    )
    assert out.status_code == 200

    # Access token is tied to the revoked session, so /me must reject it
    me_after = client.get("/api/auth/me", headers=headers)
    assert me_after.status_code == 401


def test_forgot_and_reset_password(client):
    _, _, login_data = _register_and_login(client, email="reset@example.com", password="OldPassword123!")
    forgot = client.post("/api/auth/forgot-password", json={"email": "reset@example.com"})
    assert forgot.status_code == 200
    reset_tok = forgot.json()["reset_token"]

    res = client.post(
        "/api/auth/reset-password",
        json={"token": reset_tok, "new_password": "NewPassword456!"},
    )
    assert res.status_code == 200

    # Old session was revoked
    me_old = client.get("/api/auth/me", headers={"Authorization": f"Bearer {login_data['access_token']}"})
    assert me_old.status_code == 401

    # Old password fails, new password succeeds
    bad_login = client.post("/api/auth/login", json={"email": "reset@example.com", "password": "OldPassword123!"})
    assert bad_login.status_code == 401
    good_login = client.post("/api/auth/login", json={"email": "reset@example.com", "password": "NewPassword456!"})
    assert good_login.status_code == 200


def test_web_cookie_auth_and_csrf_protection(client):
    client.post(
        "/api/auth/register",
        json={"full_name": "Web User", "email": "web@example.com", "password": "WebPassword123!"},
    )
    login = client.post(
        "/api/auth/login",
        json={"email": "web@example.com", "password": "WebPassword123!", "use_cookies": True},
    )
    assert login.status_code == 200
    csrf_tok = login.json()["csrf_token"]

    # GET works with cookie
    me = client.get("/api/auth/me")
    assert me.status_code == 200

    # State-changing PATCH without X-CSRF-Token fails with 403
    no_csrf = client.patch("/api/auth/me", json={"full_name": "Hacker"})
    assert no_csrf.status_code == 403

    # State-changing PATCH with valid X-CSRF-Token succeeds
    with_csrf = client.patch(
        "/api/auth/me",
        json={"full_name": "Web User Updated"},
        headers={"X-CSRF-Token": csrf_tok},
    )
    assert with_csrf.status_code == 200
    assert with_csrf.json()["user"]["full_name"] == "Web User Updated"


def test_deactivate_and_delete_account(client):
    _, _, d1 = _register_and_login(client, email="deact@example.com")
    h1 = {"Authorization": f"Bearer {d1['access_token']}"}
    res = client.post("/api/auth/deactivate", headers=h1)
    assert res.status_code == 200
    assert client.post("/api/auth/login", json={"email": "deact@example.com", "password": "StrongPassword123!"}).status_code == 403

    _, _, d2 = _register_and_login(client, email="del@example.com")
    h2 = {"Authorization": f"Bearer {d2['access_token']}"}
    exp = client.get("/api/auth/export", headers=h2)
    assert exp.status_code == 200
    assert exp.json()["user"]["email"] == "del@example.com"

    del_res = client.delete("/api/auth/account", headers=h2)
    assert del_res.status_code == 200
    assert client.post("/api/auth/login", json={"email": "del@example.com", "password": "StrongPassword123!"}).status_code == 401
