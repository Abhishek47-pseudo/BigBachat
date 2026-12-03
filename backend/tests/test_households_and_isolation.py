"""Sprint 2 tests: Household RBAC, onboarding, connection verification, and multi-tenant data isolation."""

from __future__ import annotations

from database import ElectricityConnection


def _auth_headers(client, email: str, full_name: str = "Test User"):
    client.post(
        "/api/auth/register",
        json={"full_name": full_name, "email": email, "password": "StrongPassword123!"},
    )
    login = client.post(
        "/api/auth/login",
        json={"email": email, "password": "StrongPassword123!"},
    )
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_household_onboarding_connection_and_meter_linking(client, db_session):
    h_alice = _auth_headers(client, "alice_hh@example.com", "Alice")

    # Create household
    hh_res = client.post(
        "/api/households",
        json={"name": "Sharma Residence", "city": "Mathura", "state": "Uttar Pradesh", "postal_code": "281001"},
        headers=h_alice,
    )
    assert hh_res.status_code == 201, hh_res.text
    hh = hh_res.json()
    hh_id = hh["id"]
    assert hh["my_role"] == "owner"

    # Run onboarding steps (skip step 4, complete step 7 & 8)
    s4 = client.post(
        f"/api/households/{hh_id}/onboarding/step",
        json={"step": 4, "skipped": True},
        headers=h_alice,
    )
    assert s4.status_code == 200
    s8 = client.post(
        f"/api/households/{hh_id}/onboarding/step",
        json={"step": 8, "skipped": False, "data": {"energy_goals": {"target_reduction_pct": 15, "solar_interest": True}}},
        headers=h_alice,
    )
    assert s8.status_code == 200
    assert s8.json()["onboarding_completed"] is True

    # Add electricity connection (identifiers encrypted at rest, masked in response)
    conn_res = client.post(
        f"/api/households/{hh_id}/connections",
        json={
            "consumer_account_number": "ACC-9988776655",
            "meter_number": "MTR-ALICE-001",
            "discom": "UPPCL",
            "sanctioned_load": 5.0,
        },
        headers=h_alice,
    )
    assert conn_res.status_code == 201
    conn = conn_res.json()
    assert conn["verification_status"] == "pending"
    assert conn["consumer_account_masked"] == "****6655"
    assert conn["meter_number_masked"] == "****-001"

    # Verify DB stores encrypted ciphertext, not plaintext
    db_conn = db_session.query(ElectricityConnection).filter(ElectricityConnection.id == conn["id"]).first()
    assert db_conn.consumer_account_number_encrypted != "ACC-9988776655"
    assert "9988776655" not in db_conn.consumer_account_number_encrypted

    # Cannot link meter while connection is still pending
    link_fail = client.post(
        f"/api/households/{hh_id}/connections/{conn['id']}/link-meter",
        json={"meter_id": "MTR-ALICE-001"},
        headers=h_alice,
    )
    assert link_fail.status_code == 400

    # Cannot verify without verifiable proof
    verify_no_proof = client.post(
        f"/api/households/{hh_id}/connections/{conn['id']}/verify",
        json={"target_status": "verified", "verification_proof": "123"},
        headers=h_alice,
    )
    assert verify_no_proof.status_code == 422

    # Verify with valid proof, then link meter
    verify_ok = client.post(
        f"/api/households/{hh_id}/connections/{conn['id']}/verify",
        json={"target_status": "verified", "verification_proof": "BILL-2026-12-998877"},
        headers=h_alice,
    )
    assert verify_ok.status_code == 200
    assert verify_ok.json()["verification_status"] == "verified"

    link_ok = client.post(
        f"/api/households/{hh_id}/connections/{conn['id']}/link-meter",
        json={"meter_id": "MTR-ALICE-001"},
        headers=h_alice,
    )
    assert link_ok.status_code == 200
    assert link_ok.json()["meter_id"] == "MTR-ALICE-001"


def test_cross_household_data_isolation_and_rbac(client):
    h_alice = _auth_headers(client, "alice_iso@example.com", "Alice Iso")
    h_bob = _auth_headers(client, "bob_iso@example.com", "Bob Iso")
    h_viewer = _auth_headers(client, "viewer_iso@example.com", "Viewer Iso")

    # Alice creates household + verified connection + meter
    hh_a = client.post("/api/households", json={"name": "Alice Home"}, headers=h_alice).json()["id"]
    conn_a = client.post(
        f"/api/households/{hh_a}/connections",
        json={"consumer_account_number": "1122334455", "discom": "MSEDCL"},
        headers=h_alice,
    ).json()["id"]
    client.post(
        f"/api/households/{hh_a}/connections/{conn_a}/verify",
        json={"target_status": "verified", "verification_proof": "REF-123456"},
        headers=h_alice,
    )
    client.post(
        f"/api/households/{hh_a}/connections/{conn_a}/link-meter",
        json={"meter_id": "MTR-ISO-ALICE"},
        headers=h_alice,
    )

    # Alice adds viewer_iso as Viewer
    add_v = client.post(
        f"/api/households/{hh_a}/members",
        json={"email": "viewer_iso@example.com", "role": "viewer"},
        headers=h_alice,
    )
    assert add_v.status_code == 200

    # Viewer can read Alice's household & meter, but CANNOT add connections or update household
    assert client.get(f"/api/households/{hh_a}", headers=h_viewer).status_code == 200
    assert client.get("/api/meters/MTR-ISO-ALICE", headers=h_viewer).status_code == 200
    assert client.post(
        f"/api/households/{hh_a}/connections",
        json={"consumer_account_number": "9999999999", "discom": "MSEDCL"},
        headers=h_viewer,
    ).status_code == 403

    # Bob (outside user) is blocked from ALL of Alice's resources (IDOR prevention)
    assert client.get(f"/api/households/{hh_a}", headers=h_bob).status_code == 403
    assert client.get("/api/meters/MTR-ISO-ALICE", headers=h_bob).status_code == 403
    assert client.get("/api/meters/MTR-ISO-ALICE/intervals", headers=h_bob).status_code == 403
    assert client.get("/api/billing/estimate?meter_id=MTR-ISO-ALICE", headers=h_bob).status_code == 403
    assert client.get(f"/api/personalisation/profile/{hh_a}", headers=h_bob).status_code == 403
    assert client.get(f"/api/personalisation/recommendations/{hh_a}", headers=h_bob).status_code == 403

    # Bob's /api/meters list does not include Alice's meter
    bob_meters = client.get("/api/meters", headers=h_bob).json()
    assert all(m["id"] != "MTR-ISO-ALICE" for m in bob_meters)

    # Authenticated user requesting unknown meter gets 404 (no silent fake telemetry!)
    assert client.get("/api/meters/UNKNOWN-METER-999", headers=h_bob).status_code == 404
