"""
Tests for Milestone 23: Resident Gate Pass, Curfew Monitoring & Digital Movement Register
Verifies gate pass creation, approval, security guard pass code verification,
gate punch-out / punch-in state machine, curfew breach detection, resident self-service,
and CSV movement register export.
"""

from datetime import datetime, timedelta
import pytest
from starlette.testclient import TestClient

from app.models.customer import Customer
from app.models.gate_pass import ResidentGatePass
from app.models.pg import PG
from app.models.user import User
from app.utils.security import hash_password, create_access_token


@pytest.fixture
def gate_pass_auth_setup(db_session):
    owner = User(
        username="gatepass_admin",
        email="gatepass_admin@example.com",
        password_hash=hash_password("Password@123"),
        is_active=True,
    )
    db_session.add(owner)
    db_session.commit()
    db_session.refresh(owner)

    pg = PG(
        owner_id=owner.id,
        name="Royal Palms Residency",
        address="102 MG Road",
        city="Bengaluru",
        contact_number="9876543210",
    )
    db_session.add(pg)
    db_session.commit()
    db_session.refresh(pg)

    cust1 = Customer(
        pg_id=pg.id,
        name="Rohan Verma",
        phone="9876511122",
        email="rohan.verma@example.com",
        room_no="204",
        bed_no="Bed-1",
        joining_date=datetime.utcnow().date(),
        status="active",
        monthly_rent=8500.0,
        security_deposit=17000.0,
        emergency_contact_name="Sunil Verma",
        emergency_contact_phone="9829011122",
    )
    cust2 = Customer(
        pg_id=pg.id,
        name="Meera Nair",
        phone="9876533344",
        email="meera.nair@example.com",
        room_no="108",
        bed_no="Bed-2",
        joining_date=datetime.utcnow().date(),
        status="active",
        monthly_rent=9000.0,
        security_deposit=18000.0,
        emergency_contact_name="Radha Nair",
        emergency_contact_phone="9849033344",
    )
    db_session.add_all([cust1, cust2])
    db_session.commit()
    db_session.refresh(cust1)
    db_session.refresh(cust2)

    admin_token = create_access_token(data={"sub": str(owner.id), "username": owner.username})
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    tenant1_token = create_access_token(data={
        "sub": str(cust1.id),
        "phone": cust1.phone,
        "role": "tenant",
    })
    tenant1_headers = {"Authorization": f"Bearer {tenant1_token}"}

    tenant2_token = create_access_token(data={
        "sub": str(cust2.id),
        "phone": cust2.phone,
        "role": "tenant",
    })
    tenant2_headers = {"Authorization": f"Bearer {tenant2_token}"}

    return {
        "owner": owner,
        "pg": pg,
        "cust1": cust1,
        "cust2": cust2,
        "admin_headers": admin_headers,
        "tenant1_headers": tenant1_headers,
        "tenant2_headers": tenant2_headers,
    }


def test_gate_pass_stats_and_creation(client: TestClient, gate_pass_auth_setup):
    setup = gate_pass_auth_setup
    admin_headers = setup["admin_headers"]
    pg = setup["pg"]
    cust1 = setup["cust1"]

    # Check initial stats
    res = client.get("/api/gate-passes/stats", headers=admin_headers)
    assert res.status_code == 200
    stats = res.json()
    assert "total_active_outside" in stats
    assert "curfew_breaches" in stats
    assert "pending_approval" in stats

    # Create a new gate pass by admin
    now = datetime.utcnow()
    payload = {
        "pg_id": pg.id,
        "customer_id": cust1.id,
        "pass_type": "Night-Out Stay",
        "departure_datetime": (now + timedelta(hours=2)).isoformat(),
        "expected_return_datetime": (now + timedelta(hours=14)).isoformat(),
        "destination_address": "Indiranagar, Bangalore",
        "purpose": "Attending college reunion and dinner",
        "guardian_contact": "9829011122",
        "guardian_notified": True,
        "approved_by": "Warden / Manager",
    }
    create_res = client.post("/api/gate-passes", json=payload, headers=admin_headers)
    assert create_res.status_code == 201
    created = create_res.json()
    assert created["pass_code"].startswith("NOP-")
    assert created["customer_name"] == cust1.name
    assert created["status"] == "Approved"


def test_gate_pass_verify_and_punch_flow(client: TestClient, gate_pass_auth_setup):
    setup = gate_pass_auth_setup
    admin_headers = setup["admin_headers"]
    pg = setup["pg"]
    cust1 = setup["cust1"]

    now = datetime.utcnow()
    create_res = client.post(
        "/api/gate-passes",
        json={
            "pg_id": pg.id,
            "customer_id": cust1.id,
            "pass_type": "Late-Night Entry",
            "departure_datetime": (now - timedelta(minutes=10)).isoformat(),
            "expected_return_datetime": (now + timedelta(hours=3)).isoformat(),
            "destination_address": "Tech Park Gym & Social Hub",
            "purpose": "Workout & dinner",
            "guardian_contact": "9829011122",
            "guardian_notified": False,
        },
        headers=admin_headers,
    )
    assert create_res.status_code == 201
    pass_data = create_res.json()
    pass_id = pass_data["id"]
    pass_code = pass_data["pass_code"]

    # 1. Verify code as security guard
    verify_res = client.post(
        "/api/gate-passes/verify-code",
        json={"pass_code": pass_code},
        headers=admin_headers,
    )
    assert verify_res.status_code == 200
    assert verify_res.json()["pass_code"] == pass_code
    assert verify_res.json()["customer_name"] == cust1.name

    # 2. Punch Out
    punch_out_res = client.post(
        f"/api/gate-passes/{pass_id}/punch",
        json={"action": "punch_out", "notes": "Left on foot via North Gate"},
        headers=admin_headers,
    )
    assert punch_out_res.status_code == 200
    punched_out = punch_out_res.json()
    assert punched_out["status"] == "Out (Active)"
    assert punched_out["actual_exit_at"] is not None
    assert "North Gate" in punched_out["gate_security_notes"]

    # 3. Punch In
    punch_in_res = client.post(
        f"/api/gate-passes/{pass_id}/punch",
        json={"action": "punch_in", "notes": "Returned safely"},
        headers=admin_headers,
    )
    assert punch_in_res.status_code == 200
    punched_in = punch_in_res.json()
    assert punched_in["status"] == "Returned"
    assert punched_in["actual_return_at"] is not None


def test_tenant_gate_pass_lifecycle(client: TestClient, gate_pass_auth_setup):
    setup = gate_pass_auth_setup
    tenant1_headers = setup["tenant1_headers"]

    now = datetime.utcnow()
    # 1. Tenant requests a night-out pass
    req_payload = {
        "pass_type": "Weekend Travel / Home Visit",
        "departure_datetime": (now + timedelta(hours=5)).isoformat(),
        "expected_return_datetime": (now + timedelta(days=2)).isoformat(),
        "destination_address": "Kanpur, Uttar Pradesh",
        "purpose": "Home visit for festival",
        "guardian_contact": "9829011122",
        "guardian_notified": True,
    }
    apply_res = client.post(
        "/api/tenant/gate-passes",
        json=req_payload,
        headers=tenant1_headers,
    )
    assert apply_res.status_code == 201
    applied_pass = apply_res.json()
    pass_id = applied_pass["id"]
    assert applied_pass["pass_code"].startswith("NOP-")
    assert applied_pass["status"] == "Approved"

    # 2. Tenant views pass list
    list_res = client.get("/api/tenant/gate-passes", headers=tenant1_headers)
    assert list_res.status_code == 200
    pass_list = list_res.json()
    assert len(pass_list) >= 1
    assert any(p["id"] == pass_id for p in pass_list)

    # 3. Tenant retrieves digital pass
    digital_res = client.get(
        f"/api/tenant/gate-passes/{pass_id}/digital-pass",
        headers=tenant1_headers,
    )
    assert digital_res.status_code == 200
    digital_pass = digital_res.json()
    assert digital_pass["id"] == pass_id
    assert digital_pass["pass_code"] == applied_pass["pass_code"]

    # 4. Tenant cancels pass before departure
    cancel_res = client.delete(
        f"/api/tenant/gate-passes/{pass_id}",
        headers=tenant1_headers,
    )
    assert cancel_res.status_code == 200
    assert "cancelled successfully" in cancel_res.json()["message"]


def test_gate_pass_export_and_delete(client: TestClient, gate_pass_auth_setup):
    setup = gate_pass_auth_setup
    admin_headers = setup["admin_headers"]
    pg = setup["pg"]
    cust2 = setup["cust2"]

    now = datetime.utcnow()
    # Create pass
    create_res = client.post(
        "/api/gate-passes",
        json={
            "pg_id": pg.id,
            "customer_id": cust2.id,
            "pass_type": "Office Night Shift",
            "departure_datetime": (now - timedelta(hours=1)).isoformat(),
            "expected_return_datetime": (now + timedelta(hours=7)).isoformat(),
            "destination_address": "Whitefield IT Park",
            "purpose": "Night release",
        },
        headers=admin_headers,
    )
    assert create_res.status_code == 201
    pass_id = create_res.json()["id"]

    # Export CSV
    export_res = client.get("/api/gate-passes/export", headers=admin_headers)
    assert export_res.status_code == 200
    assert "text/csv" in export_res.headers.get("content-type", "")
    assert "Pass Code" in export_res.text
    assert cust2.name in export_res.text

    # Delete pass
    del_res = client.delete(f"/api/gate-passes/{pass_id}", headers=admin_headers)
    assert del_res.status_code == 200
    assert del_res.json()["id"] == pass_id

    # Verify 404 after delete
    get_res = client.get(f"/api/gate-passes/{pass_id}", headers=admin_headers)
    assert get_res.status_code == 404
