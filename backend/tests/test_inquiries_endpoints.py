"""
Tests for Milestone 24: Prospective Tenant Inquiries, Bed Reservation & Token Advance CRM
Verifies inquiry lifecycle, public lead capture, scheduled site visits,
token advance bed reservations, 1-click conversion to active resident customer,
token payment receipt ledger crediting, reservation cancellation/forfeiture, and CSV export.
"""

from datetime import datetime, date, timedelta, timezone
import pytest
from starlette.testclient import TestClient

from app.models.customer import Customer
from app.models.inquiry import Inquiry
from app.models.onboarding import TenantOnboarding
from app.models.payment import Payment
from app.models.pg import PG
from app.models.room import Room
from app.models.user import User
from app.utils.security import hash_password, create_access_token


@pytest.fixture
def inquiry_auth_setup(db_session):
    owner = User(
        username="inquiry_admin",
        email="inquiry_admin@example.com",
        password_hash=hash_password("Password@123"),
        is_active=True,
    )
    db_session.add(owner)
    db_session.commit()
    db_session.refresh(owner)

    pg = PG(
        owner_id=owner.id,
        name="Apex Heights Residency",
        address="77 Residency Road",
        city="Bengaluru",
        contact_number="9876543210",
    )
    db_session.add(pg)
    db_session.commit()
    db_session.refresh(pg)

    # Room 202
    room = Room(
        pg_id=pg.id,
        room_number="202",
        floor="2nd Floor",
        sharing_type=2,
        base_rent=8500.0,
        has_attached_bathroom=True,
        has_ac=True,
    )
    db_session.add(room)
    db_session.commit()
    db_session.refresh(room)

    admin_token = create_access_token(data={"sub": str(owner.id), "username": owner.username})
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    return {
        "owner": owner,
        "pg": pg,
        "room": room,
        "admin_headers": admin_headers,
    }


def test_inquiry_stats_and_empty_list(client: TestClient, inquiry_auth_setup):
    headers = inquiry_auth_setup["admin_headers"]
    pg = inquiry_auth_setup["pg"]

    # Stats on empty database
    res = client.get(f"/api/inquiries/stats?pg_id={pg.id}", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["total_active_leads"] == 0
    assert data["reserved_beds_count"] == 0
    assert data["total_token_advance_held"] == 0.0

    # List on empty database
    res = client.get(f"/api/inquiries?pg_id={pg.id}", headers=headers)
    assert res.status_code == 200
    assert res.json() == []


def test_admin_create_and_update_inquiry(client: TestClient, inquiry_auth_setup):
    headers = inquiry_auth_setup["admin_headers"]
    pg = inquiry_auth_setup["pg"]

    payload = {
        "pg_id": pg.id,
        "prospect_name": "Karan Malhotra",
        "phone": "9876543210",
        "email": "karan.m@example.com",
        "gender": "Male",
        "lead_source": "Google Maps",
        "preferred_sharing": "2-Sharing",
        "budget_max": 9000.0,
        "expected_move_in_date": str(date.today() + timedelta(days=5)),
        "notes": "Looking for AC room close to metro.",
    }

    res = client.post("/api/inquiries", json=payload, headers=headers)
    assert res.status_code == 201
    inq = res.json()
    assert inq["prospect_name"] == "Karan Malhotra"
    assert inq["inquiry_number"].startswith("INQ-")
    assert inq["status"] == "New Inquiry"
    assert inq["pg_name"] == "Apex Heights Residency"
    inq_id = inq["id"]

    # Schedule a site visit
    visit_time = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    up_payload = {
        "status": "Site Visit Scheduled",
        "visit_scheduled_at": visit_time,
        "visit_notes": "Prospect visiting with brother tomorrow afternoon.",
        "assigned_staff": "Property Manager",
    }
    res = client.put(f"/api/inquiries/{inq_id}", json=up_payload, headers=headers)
    assert res.status_code == 200
    updated = res.json()
    assert updated["status"] == "Site Visit Scheduled"
    assert updated["assigned_staff"] == "Property Manager"


def test_public_capture_inquiry(client: TestClient, inquiry_auth_setup):
    pg = inquiry_auth_setup["pg"]

    # Public unauthenticated lead capture
    payload = {
        "pg_id": pg.id,
        "prospect_name": "Riya Sen",
        "phone": "9811223344",
        "email": "riya.sen@example.com",
        "gender": "Female",
        "preferred_sharing": "Single Room",
        "budget_max": 15000.0,
        "expected_move_in_date": str(date.today() + timedelta(days=12)),
        "notes": "Enquired via reception lobby QR code.",
    }

    res = client.post("/api/inquiries/public-capture", json=payload)
    assert res.status_code == 201
    data = res.json()
    assert data["prospect_name"] == "Riya Sen"
    assert data["lead_source"] == "Website / QR Walk-in"
    assert data["status"] == "New Inquiry"
    assert data["inquiry_number"].startswith("INQ-")


def test_bed_reservation_and_token_advance(client: TestClient, inquiry_auth_setup):
    headers = inquiry_auth_setup["admin_headers"]
    pg = inquiry_auth_setup["pg"]

    # Create lead
    payload = {
        "pg_id": pg.id,
        "prospect_name": "Varun Kapoor",
        "phone": "9845112233",
        "preferred_sharing": "2-Sharing",
        "budget_max": 8500.0,
    }
    res = client.post("/api/inquiries", json=payload, headers=headers)
    assert res.status_code == 201
    inq_id = res.json()["id"]

    # Reserve Room 202 Bed B with Rs. 2,000 Token Advance
    valid_until = (datetime.now(timezone.utc) + timedelta(days=4)).isoformat()
    reserve_payload = {
        "room_number": "202",
        "bed_number": "Bed B",
        "token_amount_paid": 2000.0,
        "token_payment_mode": "UPI",
        "token_payment_ref": "UPI/TKN/992211",
        "reservation_valid_until": valid_until,
        "notes": "Holding bed until Saturday key handover.",
    }
    res = client.post(f"/api/inquiries/{inq_id}/reserve-bed", json=reserve_payload, headers=headers)
    assert res.status_code == 200
    res_data = res.json()
    assert res_data["status"] == "Bed Reserved (Token Paid)"
    assert res_data["token_status"] == "Held"
    assert res_data["token_amount_paid"] == 2000.0
    assert res_data["reserved_room_number"] == "202"
    assert res_data["reserved_bed_number"] == "Bed B"
    assert res_data["is_reservation_expired"] is False

    # Check KPI stats
    s_res = client.get(f"/api/inquiries/stats?pg_id={pg.id}", headers=headers)
    assert s_res.status_code == 200
    stats = s_res.json()
    assert stats["reserved_beds_count"] >= 1
    assert stats["total_token_advance_held"] >= 2000.0


def test_1click_conversion_to_resident(client: TestClient, inquiry_auth_setup, db_session):
    headers = inquiry_auth_setup["admin_headers"]
    pg = inquiry_auth_setup["pg"]

    # 1. Create lead & reserve bed with Rs. 3,000 token advance
    payload = {
        "pg_id": pg.id,
        "prospect_name": "Siddharth Jain",
        "phone": "9899001122",
        "email": "sid.jain@example.com",
        "preferred_sharing": "2-Sharing",
        "budget_max": 8500.0,
    }
    res = client.post("/api/inquiries", json=payload, headers=headers)
    assert res.status_code == 201
    inq_id = res.json()["id"]

    client.post(
        f"/api/inquiries/{inq_id}/reserve-bed",
        json={
            "room_number": "202",
            "bed_number": "Bed A",
            "token_amount_paid": 3000.0,
            "token_payment_mode": "UPI",
            "token_payment_ref": "UPI/UTR/887766",
        },
        headers=headers,
    )

    # 2. 1-Click Convert to Resident!
    convert_payload = {
        "joining_date": str(date.today()),
        "monthly_rent": 8500.0,
        "security_deposit": 17000.0,
        "room_number": "202",
        "bed_number": "Bed A",
        "apply_token_to": "deposit",
        "emergency_contact_name": "Mahesh Jain",
        "emergency_contact_phone": "9811223344",
        "id_proof_type": "Aadhaar Card",
        "id_proof_number": "9988-7766-5544",
        "notes": "Verified original documents during physical check-in.",
    }
    res = client.post(f"/api/inquiries/{inq_id}/convert", json=convert_payload, headers=headers)
    assert res.status_code == 200
    conv_data = res.json()
    assert conv_data["status"] == "Converted to Resident"
    assert conv_data["token_status"] == "Applied to Rent/Deposit"
    cust_id = conv_data["converted_customer_id"]
    assert cust_id is not None
    assert conv_data["converted_customer_name"] == "Siddharth Jain"

    # 3. Verify Customer was created in database
    cust = db_session.query(Customer).filter(Customer.id == cust_id).first()
    assert cust is not None
    assert cust.name == "Siddharth Jain"
    assert cust.phone == "9899001122"
    assert cust.room_no == "202"
    assert cust.bed_no == "Bed A"
    assert cust.monthly_rent == 8500.0
    assert cust.security_deposit == 17000.0

    # 4. Verify Payment receipt for Token Advance was created
    payment = db_session.query(Payment).filter(Payment.customer_id == cust_id).first()
    assert payment is not None
    assert payment.amount_paid == 3000.0
    assert payment.payment_mode == "UPI"
    assert "RCP-TKN-" in payment.receipt_number

    # 5. Verify Onboarding Form-10 profile was created
    onboard = db_session.query(TenantOnboarding).filter(TenantOnboarding.customer_id == cust_id).first()
    assert onboard is not None
    assert onboard.father_or_guardian_name == "Mahesh Jain"


def test_release_bed_reservation_refund_and_forfeit(client: TestClient, inquiry_auth_setup):
    headers = inquiry_auth_setup["admin_headers"]
    pg = inquiry_auth_setup["pg"]

    # Create lead & reserve bed
    res = client.post(
        "/api/inquiries",
        json={
            "pg_id": pg.id,
            "prospect_name": "Gaurav Sen",
            "phone": "9876599900",
        },
        headers=headers,
    )
    inq_id = res.json()["id"]

    client.post(
        f"/api/inquiries/{inq_id}/reserve-bed",
        json={"room_number": "202", "bed_number": "Bed B", "token_amount_paid": 1500.0},
        headers=headers,
    )

    # Release bed reservation with refund
    res = client.post(
        f"/api/inquiries/{inq_id}/release-reservation",
        json={"action": "refund", "reason": "Prospect relocated to Pune before move-in."},
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()
    assert data["token_status"] == "Refunded"
    assert data["status"] == "Lost / Dropped"
    assert data["reserved_room_number"] is None
    assert data["reserved_bed_number"] is None

    # Test forfeit on another inquiry
    res2 = client.post(
        "/api/inquiries",
        json={"pg_id": pg.id, "prospect_name": "Amit Shah", "phone": "9876511100"},
        headers=headers,
    )
    inq2_id = res2.json()["id"]
    client.post(
        f"/api/inquiries/{inq2_id}/reserve-bed",
        json={"room_number": "202", "bed_number": "Bed A", "token_amount_paid": 2000.0},
        headers=headers,
    )
    res2_rel = client.post(
        f"/api/inquiries/{inq2_id}/release-reservation",
        json={"action": "forfeit", "reason": "No show after 5 days hold expiry."},
        headers=headers,
    )
    assert res2_rel.status_code == 200
    assert res2_rel.json()["token_status"] == "Forfeited"


def test_csv_export_and_delete_inquiry(client: TestClient, inquiry_auth_setup):
    headers = inquiry_auth_setup["admin_headers"]
    pg = inquiry_auth_setup["pg"]

    # Create lead
    res = client.post(
        "/api/inquiries",
        json={
            "pg_id": pg.id,
            "prospect_name": "Nandita Das",
            "phone": "9876540099",
            "lead_source": "Referral",
        },
        headers=headers,
    )
    inq_id = res.json()["id"]

    # CSV Export
    csv_res = client.get(f"/api/inquiries/export?pg_id={pg.id}", headers=headers)
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "Nandita Das" in csv_res.text
    assert "Inquiry Ref" in csv_res.text

    # Delete inquiry
    del_res = client.delete(f"/api/inquiries/{inq_id}", headers=headers)
    assert del_res.status_code == 200
    assert del_res.json()["id"] == inq_id

    # 404 check
    get_res = client.get(f"/api/inquiries/{inq_id}", headers=headers)
    assert get_res.status_code == 404
