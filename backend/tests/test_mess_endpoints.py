from datetime import date, timedelta
import pytest
from starlette.testclient import TestClient

from app.main import app
from app.models.customer import Customer
from app.models.pg import PG
from app.models.user import User
from app.models.mess import MessMenu, MealAttendance, MealLeave
from app.utils.security import hash_password, create_access_token


@pytest.fixture
def auth_setup(db_session):
    # Create test owner user
    owner = User(
        username="mess_owner",
        email="mess_owner@example.com",
        password_hash=hash_password("Password@123"),
        is_active=True,
    )
    db_session.add(owner)
    db_session.commit()
    db_session.refresh(owner)

    # Create test PG property
    pg = PG(
        owner_id=owner.id,
        name="Royal Mess Residency",
        address="123 Food Street, Koramangala",
        city="Bengaluru",
        contact_number="9876500000",
    )
    db_session.add(pg)
    db_session.commit()
    db_session.refresh(pg)

    # Create 3 active customers
    c1 = Customer(
        pg_id=pg.id,
        name="Aarav Sharma",
        phone="9876543210",
        room_no="101",
        bed_no="A",
        joining_date=date.today(),
        status="active",
        monthly_rent=8000.0,
        security_deposit=10000.0,
    )
    c2 = Customer(
        pg_id=pg.id,
        name="Diya Iyer",
        phone="9876543211",
        room_no="102",
        bed_no="B",
        joining_date=date.today(),
        status="active",
        monthly_rent=8500.0,
        security_deposit=10000.0,
    )
    c3 = Customer(
        pg_id=pg.id,
        name="Rohan Verma",
        phone="9876543212",
        room_no="103",
        bed_no="A",
        joining_date=date.today(),
        status="active",
        monthly_rent=9000.0,
        security_deposit=10000.0,
    )
    db_session.add_all([c1, c2, c3])
    db_session.commit()
    db_session.refresh(c1)
    db_session.refresh(c2)
    db_session.refresh(c3)

    # Tokens
    owner_token = create_access_token({"sub": str(owner.id), "username": owner.username})
    tenant_token = create_access_token({
        "sub": str(c1.id),
        "role": "tenant",
        "phone": c1.phone,
        "name": c1.name,
        "pg_id": pg.id,
    })

    return {
        "owner": owner,
        "pg": pg,
        "customers": [c1, c2, c3],
        "owner_headers": {"Authorization": f"Bearer {owner_token}"},
        "tenant_headers": {"Authorization": f"Bearer {tenant_token}"},
    }


def test_mess_full_lifecycle(client: TestClient, auth_setup):
    owner_headers = auth_setup["owner_headers"]
    tenant_headers = auth_setup["tenant_headers"]
    pg_id = auth_setup["pg"].id
    c1 = auth_setup["customers"][0]
    c2 = auth_setup["customers"][1]

    # 1. Fetch Stats
    res = client.get("/api/mess/stats", headers=owner_headers)
    assert res.status_code == 200
    stats = res.json()
    assert stats["total_active_residents"] == 3
    assert stats["today_breakfast_headcount"] == 3

    # 2. Add / Update Menu Item
    menu_payload = {
        "pg_id": pg_id,
        "day_of_week": "Monday",
        "meal_type": "Breakfast",
        "title": "Idli Sambar & Medu Vada",
        "items_description": "Steamed Idlis, Crispy Vada, Coconut Chutney, Hot Filter Coffee",
        "dietary_type": "Veg",
        "is_special": False,
        "timings": "07:30 AM - 09:30 AM",
    }
    res = client.post("/api/mess/menu", json=menu_payload, headers=owner_headers)
    assert res.status_code == 201
    menu_item = res.json()
    assert menu_item["title"] == "Idli Sambar & Medu Vada"
    menu_id = menu_item["id"]

    # 3. View Weekly Menu
    res = client.get(f"/api/mess/menu?pg_id={pg_id}", headers=owner_headers)
    assert res.status_code == 200
    weekly = res.json()
    assert len(weekly["schedule"]) == 7
    monday = next(d for d in weekly["schedule"] if d["day"] == "Monday")
    assert monday["meals"]["Breakfast"]["title"] == "Idli Sambar & Medu Vada"

    # 4. View Daily Headcount
    res = client.get(f"/api/mess/headcount?pg_id={pg_id}", headers=owner_headers)
    assert res.status_code == 200
    headcount_data = res.json()
    assert headcount_data["total_active_residents"] == 3
    assert len(headcount_data["attending_residents"]) == 3

    # 5. Caretaker Batch Mark Attendance
    batch_payload = {
        "pg_id": pg_id,
        "date": str(date.today()),
        "meal_type": "Dinner",
        "attendance_list": [
            {"customer_id": c1.id, "status": "Attended"},
            {"customer_id": c2.id, "status": "Skipped"},
        ],
    }
    res = client.post("/api/mess/attendance/mark", json=batch_payload, headers=owner_headers)
    assert res.status_code == 200
    assert res.json()["count"] == 2

    # Verify headcount recalculated
    res = client.get(f"/api/mess/headcount?pg_id={pg_id}", headers=owner_headers)
    assert res.status_code == 200
    dinner_count = res.json()["headcount"]["Dinner"]
    assert dinner_count["skipped_count"] == 1
    assert dinner_count["expected_diners"] == 2

    # 6. Tenant Self-Service: View Menu & Opt-out
    res = client.get("/api/tenant/mess/menu", headers=tenant_headers)
    assert res.status_code == 200
    t_weekly = res.json()
    assert t_weekly["pg_id"] == pg_id

    # Tenant Opts Out of Tomorrow's Lunch
    tomorrow = date.today() + timedelta(days=1)
    opt_out_payload = {
        "date": str(tomorrow),
        "meal_type": "Lunch",
        "status": "Skipped",
        "notes": "Office team lunch outside",
    }
    res = client.post("/api/tenant/mess/opt-out", json=opt_out_payload, headers=tenant_headers)
    assert res.status_code == 200
    assert res.json()["status"] == "Skipped"

    # 7. Tenant Submits Multi-Day Meal Leave (>= 3 days gets rebate)
    leave_start = date.today() + timedelta(days=2)
    leave_end = date.today() + timedelta(days=5)  # 4 days
    leave_payload = {
        "start_date": str(leave_start),
        "end_date": str(leave_end),
        "meals_affected": "All",
        "reason": "Visiting home for weekend + festival",
    }
    res = client.post("/api/tenant/mess/leave", json=leave_payload, headers=tenant_headers)
    assert res.status_code == 201
    leave_res = res.json()
    assert leave_res["total_days"] == 4
    assert leave_res["rebate_eligible"] is True
    assert leave_res["total_rebate_amount"] == 400.0  # 4 * 100
    leave_id = leave_res["id"]

    # 8. Admin Reviews and Approves Meal Leave
    res = client.get(f"/api/mess/leaves?pg_id={pg_id}", headers=owner_headers)
    assert res.status_code == 200
    leaves_list = res.json()
    assert len(leaves_list) >= 1

    res = client.put(
        f"/api/mess/leaves/{leave_id}",
        json={"status": "Approved", "admin_notes": "Leave verified and mess rebate credited"},
        headers=owner_headers,
    )
    assert res.status_code == 200
    approved_leave = res.json()
    assert approved_leave["status"] == "Approved"
    assert approved_leave["total_rebate_amount"] == 400.0

    # 9. Kitchen Preparation Sheet
    res = client.get(f"/api/mess/kitchen-sheet?pg_id={pg_id}", headers=owner_headers)
    assert res.status_code == 200
    sheet = res.json()
    assert sheet["property_name"] == "Royal Mess Residency"
    assert sheet["total_capacity"] == 3

    # 10. Clean up Menu item
    res = client.delete(f"/api/mess/menu/{menu_id}", headers=owner_headers)
    assert res.status_code == 200
