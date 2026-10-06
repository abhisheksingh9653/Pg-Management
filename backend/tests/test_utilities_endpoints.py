from datetime import date, datetime, timedelta, timezone
import pytest
from starlette.testclient import TestClient

from app.main import app
from app.models.customer import Customer
from app.models.pg import PG
from app.models.user import User
from app.models.utility import ElectricityMeterReading, UtilityBillSplit
from app.utils.security import hash_password, create_access_token


@pytest.fixture
def auth_setup(db_session):
    # Create test owner user
    owner = User(
        username="utility_admin",
        email="utility_admin@example.com",
        password_hash=hash_password("Password@123"),
        is_active=True,
    )
    db_session.add(owner)
    db_session.commit()
    db_session.refresh(owner)

    # Create test PG property
    pg = PG(
        owner_id=owner.id,
        name="Sunview Executive PG",
        address="Sector 4, HSR Layout",
        city="Bengaluru",
        contact_number="9876500000",
    )
    db_session.add(pg)
    db_session.commit()
    db_session.refresh(pg)

    # Create 2 active customers sharing Room 303
    c1 = Customer(
        pg_id=pg.id,
        name="Rahul Verma",
        phone="9876543201",
        room_no="303",
        bed_no="Bed-1",
        joining_date=date.today(),
        status="active",
        monthly_rent=8500.0,
        security_deposit=10000.0,
    )
    c2 = Customer(
        pg_id=pg.id,
        name="Amit Gupta",
        phone="9876543202",
        room_no="303",
        bed_no="Bed-2",
        joining_date=date.today(),
        status="active",
        monthly_rent=8500.0,
        security_deposit=10000.0,
    )
    db_session.add_all([c1, c2])
    db_session.commit()
    db_session.refresh(c1)
    db_session.refresh(c2)

    # Generate JWT tokens
    admin_token = create_access_token({"sub": str(owner.id), "username": owner.username})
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
        "c1": c1,
        "c2": c2,
        "admin_headers": {"Authorization": f"Bearer {admin_token}"},
        "tenant_headers": {"Authorization": f"Bearer {tenant_token}"},
    }


def test_utilities_full_lifecycle(client: TestClient, auth_setup):
    admin_headers = auth_setup["admin_headers"]
    tenant_headers = auth_setup["tenant_headers"]
    pg = auth_setup["pg"]
    c1 = auth_setup["c1"]
    c2 = auth_setup["c2"]

    cycle = date.today().strftime("%Y-%m")

    # 1. Fetch initial utility stats (should be zeros)
    res = client.get(f"/api/utilities/stats?pg_id={pg.id}&billing_cycle={cycle}", headers=admin_headers)
    assert res.status_code == 200
    stats = res.json()
    assert stats["total_rooms_metered"] == 0
    assert stats["total_units_consumed"] == 0.0

    # 2. Lookup room previous reading and occupants
    res = client.get(f"/api/utilities/room-previous-reading?pg_id={pg.id}&room_number=303", headers=admin_headers)
    assert res.status_code == 200
    room_info = res.json()
    assert room_info["last_reading"] == 0.0
    assert len(room_info["active_occupants"]) == 2
    occupant_names = [o["customer_name"] for o in room_info["active_occupants"]]
    assert "Rahul Verma" in occupant_names
    assert "Amit Gupta" in occupant_names

    # 3. Create meter reading with validation guard (current < previous fails)
    invalid_payload = {
        "pg_id": pg.id,
        "room_number": "303",
        "meter_number": "MTR-303",
        "billing_cycle": cycle,
        "previous_reading": 500.0,
        "current_reading": 450.0,
        "rate_per_unit": 10.0,
    }
    res = client.post("/api/utilities/readings", json=invalid_payload, headers=admin_headers)
    assert res.status_code == 400

    # 4. Create valid meter reading: 100 units consumed @ Rs. 10/unit = Rs. 1000
    valid_payload = {
        "pg_id": pg.id,
        "room_number": "303",
        "meter_number": "MTR-303",
        "billing_cycle": cycle,
        "previous_reading": 1000.0,
        "current_reading": 1100.0,
        "rate_per_unit": 10.0,
        "notes": "End of cycle audit for Room 303",
    }
    res = client.post("/api/utilities/readings", json=valid_payload, headers=admin_headers)
    assert res.status_code == 201
    reading = res.json()
    assert reading["units_consumed"] == 100.0
    assert reading["total_amount"] == 1000.0
    assert reading["occupant_count"] == 2
    assert len(reading["splits"]) == 2

    # Check 50/50 split among the 2 roommates: 50 units and Rs. 500 each
    split_c1 = next(s for s in reading["splits"] if s["customer_id"] == c1.id)
    split_c2 = next(s for s in reading["splits"] if s["customer_id"] == c2.id)
    assert split_c1["share_percentage"] == 50.0
    assert split_c1["units_share"] == 50.0
    assert split_c1["amount"] == 500.0
    assert split_c1["status"] == "Unpaid"
    assert split_c2["amount"] == 500.0

    reading_id = reading["id"]
    split_c1_id = split_c1["id"]

    # 5. Admin lists readings
    res = client.get(f"/api/utilities/readings?pg_id={pg.id}&billing_cycle={cycle}", headers=admin_headers)
    assert res.status_code == 200
    readings_list = res.json()
    assert len(readings_list) == 1
    assert readings_list[0]["id"] == reading_id

    # 6. Admin details of reading
    res = client.get(f"/api/utilities/readings/{reading_id}", headers=admin_headers)
    assert res.status_code == 200
    assert res.json()["room_number"] == "303"

    # 7. Settle Resident C1's utility split
    pay_payload = {
        "payment_mode": "UPI",
        "transaction_ref": "UPI-UTL-889922",
        "notes": "Paid along with monthly rent",
    }
    res = client.put(f"/api/utilities/splits/{split_c1_id}/pay", json=pay_payload, headers=admin_headers)
    assert res.status_code == 200
    settled = res.json()
    assert settled["status"] == "Paid"
    assert settled["payment_mode"] == "UPI"
    assert settled["paid_at"] is not None

    # 8. Check stats after payment (Total: 1000, Collected: 500, Pending: 500)
    res = client.get(f"/api/utilities/stats?pg_id={pg.id}&billing_cycle={cycle}", headers=admin_headers)
    assert res.status_code == 200
    updated_stats = res.json()
    assert updated_stats["total_bill_amount"] == 1000.0
    assert updated_stats["total_collected_amount"] == 500.0
    assert updated_stats["total_pending_amount"] == 500.0
    assert updated_stats["unpaid_splits_count"] == 1

    # 9. Tenant C1 checks their utilities in Resident Portal
    res = client.get("/api/tenant/utilities", headers=tenant_headers)
    assert res.status_code == 200
    tenant_view = res.json()
    assert tenant_view["room_number"] == "303"
    assert tenant_view["active_roommates_count"] == 2
    assert tenant_view["latest_reading"] == 1100.0
    assert tenant_view["latest_units_consumed"] == 100.0
    assert len(tenant_view["splits"]) == 1
    assert tenant_view["splits"][0]["status"] == "Paid"

    # 10. Update reading numbers: change current reading to 1120.0 (120 units -> Rs. 1200)
    update_payload = {
        "current_reading": 1120.0,
        "notes": "Updated after meter re-check",
    }
    res = client.put(f"/api/utilities/readings/{reading_id}", json=update_payload, headers=admin_headers)
    assert res.status_code == 200
    updated_reading = res.json()
    assert updated_reading["units_consumed"] == 120.0
    assert updated_reading["total_amount"] == 1200.0

    # 11. Verify CSV export
    res = client.get(f"/api/utilities/export?pg_id={pg.id}", headers=admin_headers)
    assert res.status_code == 200
    assert "text/csv" in res.headers["content-type"]
    assert "Room Total Units" in res.text

    # 12. Delete reading
    res = client.delete(f"/api/utilities/readings/{reading_id}", headers=admin_headers)
    assert res.status_code == 200
    assert res.json()["id"] == reading_id

    # Verify reading is gone
    res = client.get(f"/api/utilities/readings/{reading_id}", headers=admin_headers)
    assert res.status_code == 404
