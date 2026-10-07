"""
Tests for Milestone 21: Parcel & Courier Delivery Management Desk
Verifies gate inward logging, pickup OTP generation, resident portal delivery view,
OTP-verified handover, overdue packages, notification dispatch, and CSV export.
"""

from datetime import date, datetime, timedelta
import pytest
from starlette.testclient import TestClient

from app.models.customer import Customer
from app.models.pg import PG
from app.models.user import User
from app.models.parcel import PGParcel
from app.utils.security import hash_password, create_access_token


@pytest.fixture
def parcel_auth_setup(db_session):
    owner = User(
        username="parcel_admin",
        email="parcel_admin@example.com",
        password_hash=hash_password("Password@123"),
        is_active=True,
    )
    db_session.add(owner)
    db_session.commit()
    db_session.refresh(owner)

    pg = PG(
        owner_id=owner.id,
        name="Parcel Heights PG",
        address="102 Delivery Boulevard",
        city="Bengaluru",
        contact_number="9876543111",
    )
    db_session.add(pg)
    db_session.commit()
    db_session.refresh(pg)

    cust = Customer(
        pg_id=pg.id,
        name="Rohan Verma",
        phone="9876500088",
        room_no="202",
        bed_no="Bed-1",
        joining_date=date.today(),
        status="active",
        monthly_rent=9000.0,
        security_deposit=15000.0,
    )
    db_session.add(cust)
    db_session.commit()
    db_session.refresh(cust)

    admin_token = create_access_token(data={"sub": str(owner.id), "username": owner.username})
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    tenant_token = create_access_token(data={
        "sub": str(cust.id),
        "role": "tenant",
        "phone": cust.phone,
        "name": cust.name,
        "pg_id": pg.id,
    })
    tenant_headers = {"Authorization": f"Bearer {tenant_token}"}

    return {
        "admin": owner,
        "pg": pg,
        "customer": cust,
        "admin_headers": admin_headers,
        "tenant_headers": tenant_headers,
    }


def test_parcel_management_full_lifecycle(client: TestClient, parcel_auth_setup, db_session):
    admin_headers = parcel_auth_setup["admin_headers"]
    tenant_headers = parcel_auth_setup["tenant_headers"]
    pg_id = parcel_auth_setup["pg"].id
    customer_id = parcel_auth_setup["customer"].id

    # 1. Check initial stats
    res_stats = client.get(f"/api/parcels/stats?pg_id={pg_id}", headers=admin_headers)
    assert res_stats.status_code == 200
    stats = res_stats.json()
    assert "total_inward_today" in stats
    assert "awaiting_pickup" in stats
    assert "collected_today" in stats
    assert "overdue_packages" in stats

    # 2. Inward a new parcel at security gate
    inward_payload = {
        "pg_id": pg_id,
        "customer_id": customer_id,
        "carrier": "Amazon",
        "tracking_number": "TBA-TEST-998811",
        "package_type": "Box / Carton",
        "storage_location": "Rack A-2",
        "received_by": "Security Guard Mohan",
        "notes": "Fragile mechanical keyboard",
    }
    res_create = client.post("/api/parcels", json=inward_payload, headers=admin_headers)
    assert res_create.status_code == 201
    parcel = res_create.json()
    parcel_id = parcel["id"]
    pickup_otp = parcel["pickup_otp"]
    assert parcel_id is not None
    assert len(pickup_otp) == 4
    assert parcel["status"] == "Awaiting Pickup"
    assert parcel["customer_name"] == "Rohan Verma"
    assert parcel["customer_room"] == "202"

    # 3. List parcels with search & filters
    res_list = client.get(f"/api/parcels?pg_id={pg_id}&carrier=Amazon", headers=admin_headers)
    assert res_list.status_code == 200
    items = res_list.json()
    assert any(p["id"] == parcel_id for p in items)

    res_search = client.get(f"/api/parcels?pg_id={pg_id}&search=TBA-TEST", headers=admin_headers)
    assert res_search.status_code == 200
    assert any(p["id"] == parcel_id for p in res_search.json())

    # 4. Update parcel storage location
    update_payload = {
        "storage_location": "Rack B-1",
        "notes": "Moved to larger shelf Rack B-1",
    }
    res_update = client.put(f"/api/parcels/{parcel_id}", json=update_payload, headers=admin_headers)
    assert res_update.status_code == 200
    assert res_update.json()["storage_location"] == "Rack B-1"

    # 5. Send automated pickup reminder
    res_notify = client.post(f"/api/parcels/{parcel_id}/notify", headers=admin_headers)
    assert res_notify.status_code == 200
    assert res_notify.json()["success"] is True

    # 6. Tenant Portal: Resident views inward parcel with secret pickup OTP
    res_tenant_parcels = client.get("/api/tenant/parcels", headers=tenant_headers)
    assert res_tenant_parcels.status_code == 200
    t_items = res_tenant_parcels.json()
    assert isinstance(t_items, list)
    target_t_parcel = next((p for p in t_items if p["id"] == parcel_id), None)
    assert target_t_parcel is not None
    assert target_t_parcel["pickup_otp"] == pickup_otp
    assert target_t_parcel["storage_location"] == "Rack B-1"
    assert target_t_parcel["status"] == "Awaiting Pickup"

    # 7. Handover with incorrect OTP -> Should fail with 400
    bad_handover_payload = {
        "pickup_otp": "0000",
        "collected_by": "Rohan Verma",
    }
    res_bad_handover = client.post(f"/api/parcels/{parcel_id}/handover", json=bad_handover_payload, headers=admin_headers)
    assert res_bad_handover.status_code == 400
    assert "Incorrect Pickup OTP" in res_bad_handover.json()["detail"]

    # 8. Handover with valid OTP -> Should succeed
    good_handover_payload = {
        "pickup_otp": pickup_otp,
        "collected_by": "Rohan Verma",
        "notes": "Handed over at reception desk after OTP verification.",
    }
    res_handover = client.post(f"/api/parcels/{parcel_id}/handover", json=good_handover_payload, headers=admin_headers)
    assert res_handover.status_code == 200
    collected_parcel = res_handover.json()
    assert collected_parcel["status"] == "Collected"
    assert collected_parcel["collected_by"] == "Rohan Verma"
    assert collected_parcel["collected_at"] is not None

    # Duplicate handover should be rejected
    res_dup_handover = client.post(f"/api/parcels/{parcel_id}/handover", json=good_handover_payload, headers=admin_headers)
    assert res_dup_handover.status_code == 400

    # 9. Test Inwarding and Returning a second package
    res_create2 = client.post("/api/parcels", json={
        "pg_id": pg_id,
        "customer_id": customer_id,
        "carrier": "Blue Dart",
        "tracking_number": "BD-RETURN-001",
        "package_type": "Document / Envelope",
        "storage_location": "Security Cabin",
    }, headers=admin_headers)
    assert res_create2.status_code == 201
    parcel2_id = res_create2.json()["id"]

    res_return = client.post(f"/api/parcels/{parcel2_id}/return?reason=Resident+vacated", headers=admin_headers)
    assert res_return.status_code == 200
    assert res_return.json()["status"] == "Returned / Disposed"

    # 10. Export CSV register
    res_export = client.get(f"/api/parcels/export?pg_id={pg_id}", headers=admin_headers)
    assert res_export.status_code == 200
    assert "text/csv" in res_export.headers["content-type"]
    assert "TBA-TEST-998811" in res_export.text

    # 11. Cleanup test parcel records
    res_del1 = client.delete(f"/api/parcels/{parcel_id}", headers=admin_headers)
    assert res_del1.status_code == 200
    res_del2 = client.delete(f"/api/parcels/{parcel2_id}", headers=admin_headers)
    assert res_del2.status_code == 200
