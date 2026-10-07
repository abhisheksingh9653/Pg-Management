from datetime import date, datetime, timedelta
import pytest
from starlette.testclient import TestClient

from app.models.customer import Customer
from app.models.pg import PG
from app.models.user import User
from app.models.staff import StaffMember, HousekeepingRequest, StaffSalaryPayment
from app.utils.security import hash_password, create_access_token


@pytest.fixture
def staff_auth_setup(db_session):
    # Create test admin user
    owner = User(
        username="staff_admin",
        email="staff_admin@example.com",
        password_hash=hash_password("Password@123"),
        is_active=True,
    )
    db_session.add(owner)
    db_session.commit()
    db_session.refresh(owner)

    # Create test PG
    pg = PG(
        owner_id=owner.id,
        name="Staff Test PG",
        address="123 Tech Park Road",
        city="Bengaluru",
        contact_number="9876543210",
    )
    db_session.add(pg)
    db_session.commit()
    db_session.refresh(pg)

    # Create test resident customer
    cust = Customer(
        pg_id=pg.id,
        name="Rohan Verma",
        phone="9876500011",
        room_no="204",
        bed_no="Bed-A",
        joining_date=date.today(),
        status="active",
        monthly_rent=8000.0,
        security_deposit=10000.0,
    )
    db_session.add(cust)
    db_session.commit()
    db_session.refresh(cust)

    # Generate tokens
    admin_token = create_access_token({"sub": str(owner.id), "username": owner.username})
    tenant_token = create_access_token({
        "sub": str(cust.id),
        "role": "tenant",
        "phone": cust.phone,
        "name": cust.name,
        "pg_id": pg.id,
    })

    return {
        "owner": owner,
        "pg": pg,
        "cust": cust,
        "admin_headers": {"Authorization": f"Bearer {admin_token}"},
        "tenant_headers": {"Authorization": f"Bearer {tenant_token}"},
    }


def test_staff_and_housekeeping_lifecycle(client: TestClient, staff_auth_setup):
    admin_headers = staff_auth_setup["admin_headers"]
    tenant_headers = staff_auth_setup["tenant_headers"]
    pg = staff_auth_setup["pg"]
    cust = staff_auth_setup["cust"]

    # 1. Stats initial check
    res = client.get(f"/api/staff/stats?pg_id={pg.id}", headers=admin_headers)
    assert res.status_code == 200
    stats = res.json()
    assert stats["total_staff"] == 0
    assert stats["pending_housekeeping_requests"] == 0

    # 2. Admin adds a new staff member
    staff_payload = {
        "pg_id": pg.id,
        "name": "Sunita Devi",
        "phone": "9876541122",
        "role": "Housekeeping",
        "shift_timings": "Morning (08:00 - 16:00)",
        "monthly_salary": 12000.0,
        "status": "active",
        "joining_date": str(date.today()),
        "id_proof_number": "AADHAAR-1234-5678",
        "notes": "Floors 1 and 2 cleaning lead",
    }
    res = client.post("/api/staff", json=staff_payload, headers=admin_headers)
    assert res.status_code == 201
    staff_data = res.json()
    assert staff_data["name"] == "Sunita Devi"
    assert staff_data["role"] == "Housekeeping"
    staff_id = staff_data["id"]

    # 3. List staff members
    res = client.get(f"/api/staff?pg_id={pg.id}", headers=admin_headers)
    assert res.status_code == 200
    staff_list = res.json()
    assert len(staff_list) == 1
    assert staff_list[0]["id"] == staff_id

    # 4. Update staff member
    res = client.put(f"/api/staff/{staff_id}", json={"monthly_salary": 12500.0}, headers=admin_headers)
    assert res.status_code == 200
    assert res.json()["monthly_salary"] == 12500.0

    # 5. Resident books a room cleaning request
    booking_payload = {
        "service_type": "Room Cleaning",
        "requested_date": str(date.today()),
        "time_slot": "Morning (09:00 - 12:00)",
        "special_instructions": "Please mop floor and sanitize table",
    }
    res = client.post("/api/tenant/housekeeping/request", json=booking_payload, headers=tenant_headers)
    assert res.status_code == 201
    booking = res.json()
    assert booking["service_type"] == "Room Cleaning"
    assert booking["status"] == "Requested"
    assert booking["room_number"] == "204"
    req_id = booking["id"]

    # 6. Resident views housekeeping history
    res = client.get("/api/tenant/housekeeping", headers=tenant_headers)
    assert res.status_code == 200
    tenant_history = res.json()
    assert len(tenant_history) == 1
    assert tenant_history[0]["id"] == req_id

    # 7. Admin views pending housekeeping requests
    res = client.get(f"/api/staff/housekeeping/requests?pg_id={pg.id}", headers=admin_headers)
    assert res.status_code == 200
    requests_list = res.json()
    assert len(requests_list) == 1
    assert requests_list[0]["id"] == req_id

    # 8. Admin assigns staff to request
    assign_payload = {
        "assigned_staff_id": staff_id,
        "status": "Assigned",
    }
    res = client.put(f"/api/staff/housekeeping/requests/{req_id}/assign", json=assign_payload, headers=admin_headers)
    assert res.status_code == 200
    assigned_req = res.json()
    assert assigned_req["status"] == "Assigned"
    assert assigned_req["assigned_staff_id"] == staff_id
    assert assigned_req["assigned_staff_name"] == "Sunita Devi"

    # 9. Admin updates status to Completed
    status_payload = {
        "status": "Completed",
        "completion_notes": "Room mopped and sanitized thoroughly.",
    }
    res = client.put(f"/api/staff/housekeeping/requests/{req_id}/status", json=status_payload, headers=admin_headers)
    assert res.status_code == 200
    completed_req = res.json()
    assert completed_req["status"] == "Completed"
    assert completed_req["completion_notes"] == "Room mopped and sanitized thoroughly."
    assert completed_req["completed_at"] is not None

    # 10. Resident reviews the completed cleaning (5 stars)
    review_payload = {
        "rating": 5,
        "feedback": "Spotless clean! Sunita did an awesome job.",
    }
    res = client.post(f"/api/tenant/housekeeping/{req_id}/review", json=review_payload, headers=tenant_headers)
    assert res.status_code == 200
    reviewed_req = res.json()
    assert reviewed_req["rating"] == 5
    assert reviewed_req["feedback"] == "Spotless clean! Sunita did an awesome job."

    # 11. Disburse staff salary with automatic expense sync
    salary_payload = {
        "staff_id": staff_id,
        "pg_id": pg.id,
        "salary_month": date.today().strftime("%Y-%m"),
        "amount": 12500.0,
        "payment_date": str(date.today()),
        "payment_mode": "Bank Transfer",
        "transaction_ref": "NEFT-TEST-88391",
        "notes": "Full month salary disbursement",
        "sync_to_expenses": True,
    }
    res = client.post("/api/staff/salaries", json=salary_payload, headers=admin_headers)
    assert res.status_code == 201
    salary_res = res.json()
    assert salary_res["amount"] == 12500.0
    assert salary_res["staff_name"] == "Sunita Devi"

    # 12. List salaries
    res = client.get(f"/api/staff/salaries?pg_id={pg.id}", headers=admin_headers)
    assert res.status_code == 200
    salaries = res.json()
    assert len(salaries) == 1
    assert salaries[0]["staff_id"] == staff_id

    # 13. Verify stats reflect changes
    res = client.get(f"/api/staff/stats?pg_id={pg.id}", headers=admin_headers)
    assert res.status_code == 200
    updated_stats = res.json()
    assert updated_stats["total_staff"] == 1
    assert updated_stats["completed_today"] >= 1
    assert updated_stats["average_rating"] == 5.0
    assert updated_stats["total_wages_this_month"] == 12500.0

    # 14. Export CSV ledger
    res = client.get(f"/api/staff/export?pg_id={pg.id}", headers=admin_headers)
    assert res.status_code == 200
    assert "text/csv" in res.headers["content-type"]
    assert "Sunita Devi" in res.text

    # 15. Delete housekeeping request and staff member
    res = client.delete(f"/api/staff/housekeeping/requests/{req_id}", headers=admin_headers)
    assert res.status_code == 200

    res = client.delete(f"/api/staff/{staff_id}", headers=admin_headers)
    assert res.status_code == 200
    assert res.json()["success"] is True
