from datetime import date, datetime, timedelta
import pytest
from starlette.testclient import TestClient

from app.main import app
from app.models.customer import Customer
from app.models.pg import PG
from app.models.user import User
from app.models.visitor import VisitorPass
from app.utils.security import hash_password, create_access_token


@pytest.fixture
def auth_setup(db_session):
    # Create test owner user
    owner = User(
        username="gate_admin",
        email="gate_admin@example.com",
        password_hash=hash_password("Password@123"),
        is_active=True,
    )
    db_session.add(owner)
    db_session.commit()
    db_session.refresh(owner)

    # Create test PG property
    pg = PG(
        owner_id=owner.id,
        name="Security Gate Residency",
        address="100 Gate Road, HSR",
        city="Bengaluru",
        contact_number="9876500000",
    )
    db_session.add(pg)
    db_session.commit()
    db_session.refresh(pg)

    # Create 2 active customers
    c1 = Customer(
        pg_id=pg.id,
        name="Vikram Joshi",
        phone="9876512345",
        room_no="201",
        bed_no="A",
        joining_date=date.today(),
        status="active",
        monthly_rent=8000.0,
        security_deposit=10000.0,
    )
    c2 = Customer(
        pg_id=pg.id,
        name="Pooja Rao",
        phone="9876523456",
        room_no="202",
        bed_no="B",
        joining_date=date.today(),
        status="active",
        monthly_rent=8500.0,
        security_deposit=10000.0,
    )
    db_session.add_all([c1, c2])
    db_session.commit()
    db_session.refresh(c1)
    db_session.refresh(c2)

    admin_token = create_access_token({"sub": str(owner.id), "username": owner.username})
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    tenant1_token = create_access_token({
        "sub": str(c1.id),
        "role": "tenant",
        "phone": c1.phone,
        "name": c1.name,
        "pg_id": pg.id,
    })
    tenant1_headers = {"Authorization": f"Bearer {tenant1_token}"}

    return {
        "owner": owner,
        "pg": pg,
        "c1": c1,
        "c2": c2,
        "admin_headers": admin_headers,
        "tenant_headers": tenant1_headers,
    }


def test_visitor_full_lifecycle(client: TestClient, auth_setup):
    headers = auth_setup["admin_headers"]
    t_headers = auth_setup["tenant_headers"]
    pg = auth_setup["pg"]
    c1 = auth_setup["c1"]
    c2 = auth_setup["c2"]

    now = datetime.utcnow()
    arrival = (now + timedelta(hours=1)).isoformat()
    departure = (now + timedelta(hours=5)).isoformat()

    # 1. Check initial visitor stats
    res = client.get(f"/api/visitors/stats?pg_id={pg.id}", headers=headers)
    assert res.status_code == 200
    stats = res.json()
    assert stats["currently_inside_pg"] == 0
    assert stats["pending_overnight_requests"] == 0

    # 2. Admin logs walk-in visitor
    payload = {
        "pg_id": pg.id,
        "customer_id": c1.id,
        "visitor_name": "Siddharth Jain",
        "visitor_phone": "9811122233",
        "relationship": "Friend",
        "visit_type": "Day Visit",
        "id_proof_type": "Aadhaar",
        "id_proof_number": "1234 5678 9012",
        "expected_arrival": arrival,
        "expected_departure": departure,
        "purpose": "Study collaboration",
    }
    res = client.post("/api/visitors", json=payload, headers=headers)
    assert res.status_code == 201
    pass_data = res.json()
    pass_id = pass_data["id"]
    pass_code = pass_data["pass_code"]
    assert pass_code.startswith("GP-")
    assert pass_data["status"] == "Approved"
    assert pass_data["total_nights"] == 0

    # 3. 1-click Security Gate punch: Check In
    punch_in_payload = {
        "pass_code": pass_code,
        "action": "check_in",
        "gate_notes": "Main gate physical ID verified",
    }
    res = client.post("/api/visitors/punch", json=punch_in_payload, headers=headers)
    assert res.status_code == 200
    assert res.json()["status"] == "Checked In"
    assert res.json()["actual_check_in"] is not None

    # Check stats update
    res = client.get(f"/api/visitors/stats?pg_id={pg.id}", headers=headers)
    assert res.status_code == 200
    assert res.json()["currently_inside_pg"] == 1

    # 4. 1-click Security Gate punch: Check Out
    punch_out_payload = {
        "pass_code": pass_code,
        "action": "check_out",
        "gate_notes": "Exited main gate",
    }
    res = client.post("/api/visitors/punch", json=punch_out_payload, headers=headers)
    assert res.status_code == 200
    assert res.json()["status"] == "Checked Out"
    assert res.json()["actual_check_out"] is not None

    # 5. Resident applies for overnight guest stay via Tenant Portal
    o_arrival = (now + timedelta(days=2)).replace(hour=16, minute=0, second=0).isoformat()
    o_departure = (now + timedelta(days=5)).replace(hour=10, minute=0, second=0).isoformat()
    tenant_req_payload = {
        "visitor_name": "Anil Joshi",
        "visitor_phone": "9877766554",
        "relationship": "Parent",
        "visit_type": "Overnight Stay",
        "id_proof_type": "Aadhaar",
        "id_proof_number": "9988 7766 5544",
        "expected_arrival": o_arrival,
        "expected_departure": o_departure,
        "purpose": "Parents visiting from hometown",
    }
    res = client.post("/api/tenant/visitors/request", json=tenant_req_payload, headers=t_headers)
    assert res.status_code == 201
    overnight_pass = res.json()
    o_pass_id = overnight_pass["id"]
    o_pass_code = overnight_pass["pass_code"]
    assert overnight_pass["status"] == "Pending"
    assert overnight_pass["total_nights"] == 3
    assert overnight_pass["total_charges"] == 1500.0  # 3 nights * 500

    # Resident lists their visitor passes
    res = client.get("/api/tenant/visitors", headers=t_headers)
    assert res.status_code == 200
    resident_passes = res.json()
    assert len(resident_passes) >= 2  # The walk-in hosted for c1, plus the overnight pass

    # 6. Admin reviews and approves the overnight pass
    update_payload = {
        "status": "Approved",
        "is_charge_settled": True,
        "admin_notes": "Approved. Paid ₹1500 guest accommodation fee at reception.",
    }
    res = client.put(f"/api/visitors/{o_pass_id}", json=update_payload, headers=headers)
    assert res.status_code == 200
    assert res.json()["status"] == "Approved"
    assert res.json()["is_charge_settled"] is True

    # 7. Check Gate Register Daily View
    res = client.get(f"/api/visitors/gate-register?pg_id={pg.id}", headers=headers)
    assert res.status_code == 200
    register = res.json()
    assert register["pg_name"] == pg.name
    assert "entries" in register

    # 8. Resident requests another pass and cancels it
    cancel_req = {
        "visitor_name": "Temporary Guest",
        "visitor_phone": "9800000000",
        "relationship": "Friend",
        "visit_type": "Day Visit",
        "expected_arrival": arrival,
        "expected_departure": departure,
        "purpose": "Quick drop-off",
    }
    res = client.post("/api/tenant/visitors/request", json=cancel_req, headers=t_headers)
    assert res.status_code == 201
    temp_pass_id = res.json()["id"]

    res = client.delete(f"/api/tenant/visitors/{temp_pass_id}", headers=t_headers)
    assert res.status_code == 200
    assert res.json()["id"] == temp_pass_id

    # 9. Admin deletes a pass record
    res = client.delete(f"/api/visitors/{pass_id}", headers=headers)
    assert res.status_code == 200
    assert res.json()["id"] == pass_id

    # Verify 404
    res = client.get(f"/api/visitors/{pass_id}", headers=headers)
    assert res.status_code == 404
