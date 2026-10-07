"""
Tests for Milestone 22: Resident Move-In Onboarding & Police Verification Desk
Verifies onboarding record initialization, active resident auto-synchronization,
Form-10 police verification form generation with digital compliance hash,
status updates, resident portal address/guardian updates, and CSV export.
"""

from datetime import date, datetime, timedelta
import pytest
from starlette.testclient import TestClient

from app.models.customer import Customer
from app.models.pg import PG
from app.models.user import User
from app.models.onboarding import TenantOnboarding
from app.utils.security import hash_password, create_access_token


@pytest.fixture
def onboarding_auth_setup(db_session):
    owner = User(
        username="onboarding_admin",
        email="onboarding_admin@example.com",
        password_hash=hash_password("Password@123"),
        is_active=True,
    )
    db_session.add(owner)
    db_session.commit()
    db_session.refresh(owner)

    pg = PG(
        owner_id=owner.id,
        name="Serenity Residency PG",
        address="44 Tech Park Link Road",
        city="Bengaluru",
        contact_number="9876543222",
    )
    db_session.add(pg)
    db_session.commit()
    db_session.refresh(pg)

    cust1 = Customer(
        pg_id=pg.id,
        name="Vikram Sethi",
        phone="9876500077",
        email="vikram.sethi@example.com",
        room_no="301",
        bed_no="Bed-A",
        joining_date=date.today() - timedelta(days=10),
        status="active",
        monthly_rent=9500.0,
        security_deposit=18000.0,
        id_proof_type="Aadhaar Card",
        id_proof_number="9988-7766-5544",
        address="House 12, Civil Lines, Kanpur, UP",
        emergency_contact_name="Mahesh Sethi",
        emergency_contact_phone="9839012345",
    )
    cust2 = Customer(
        pg_id=pg.id,
        name="Ananya Roy",
        phone="9876500078",
        email="ananya.roy@example.com",
        room_no="302",
        bed_no="Bed-B",
        joining_date=date.today() - timedelta(days=2),
        status="active",
        monthly_rent=8500.0,
        security_deposit=15000.0,
        id_proof_type="Passport",
        id_proof_number="Z8891024",
        address="Flat 4B, Salt Lake Sector 1, Kolkata, WB",
        emergency_contact_name="Debabrata Roy",
        emergency_contact_phone="9830012345",
    )
    db_session.add_all([cust1, cust2])
    db_session.commit()
    db_session.refresh(cust1)
    db_session.refresh(cust2)

    admin_token = create_access_token(data={"sub": str(owner.id), "username": owner.username})
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    tenant_token = create_access_token(data={
        "sub": str(cust1.id),
        "phone": cust1.phone,
        "role": "tenant",
    })
    tenant_headers = {"Authorization": f"Bearer {tenant_token}"}

    return {
        "owner": owner,
        "pg": pg,
        "cust1": cust1,
        "cust2": cust2,
        "admin_headers": admin_headers,
        "tenant_headers": tenant_headers,
    }


def test_onboarding_full_lifecycle(client: TestClient, onboarding_auth_setup):
    data = onboarding_auth_setup
    admin_headers = data["admin_headers"]
    tenant_headers = data["tenant_headers"]
    pg = data["pg"]
    cust1 = data["cust1"]
    cust2 = data["cust2"]

    # 1. Fetch Stats initially
    res = client.get(f"/api/onboarding/stats?pg_id={pg.id}", headers=admin_headers)
    assert res.status_code == 200
    stats = res.json()
    assert "total_active_residents" in stats
    assert stats["total_active_residents"] == 2
    assert "compliance_percentage" in stats

    # 2. List Onboarding Records (auto-synchronizes active residents)
    res = client.get(f"/api/onboarding?pg_id={pg.id}", headers=admin_headers)
    assert res.status_code == 200
    records = res.json()
    assert len(records) == 2
    assert any(r["customer_id"] == cust1.id for r in records)
    assert any(r["customer_id"] == cust2.id for r in records)

    target_rec = next(r for r in records if r["customer_id"] == cust1.id)
    onboard_id = target_rec["id"]
    assert target_rec["police_verification_status"] == "Pending"

    # 3. Update Record Details (Admin edits work & thana info)
    update_payload = {
        "police_station_name": "Electronic City Police Station",
        "occupation_type": "Senior Software Engineer",
        "workplace_or_college": "Wipro Technologies, Sarjapur",
        "work_id_or_student_id": "WIPRO-09121",
        "permanent_address": "House 12, Civil Lines, Kanpur, UP - 208001",
        "father_or_guardian_name": "Mahesh Sethi",
        "father_or_guardian_phone": "9839012345",
        "notes": "Verified original Aadhaar card at desk.",
    }
    res = client.put(f"/api/onboarding/{onboard_id}", json=update_payload, headers=admin_headers)
    assert res.status_code == 200
    updated = res.json()
    assert updated["police_station_name"] == "Electronic City Police Station"
    assert updated["work_id_or_student_id"] == "WIPRO-09121"

    # 4. Generate Official Form-10 Police Verification Sheet
    res = client.get(f"/api/onboarding/{onboard_id}/police-form", headers=admin_headers)
    assert res.status_code == 200
    form_data = res.json()
    assert form_data["resident_name"] == cust1.name
    assert form_data["room_number"] == cust1.room_no
    assert form_data["police_jurisdiction_thana"] == "Electronic City Police Station"
    assert form_data["digital_compliance_hash"]
    assert "declaration_text" in form_data

    # 5. Quick Status Update: Transition to "Submitted to Police"
    status_payload = {
        "police_verification_status": "Submitted to Police",
        "acknowledgment_number": "ELC/PV/2026/99410",
        "submission_date": str(date.today()),
        "notes": "Submitted physical dossier to thana duty officer.",
    }
    res = client.put(f"/api/onboarding/{onboard_id}/status", json=status_payload, headers=admin_headers)
    assert res.status_code == 200
    sub_rec = res.json()
    assert sub_rec["police_verification_status"] == "Submitted to Police"
    assert sub_rec["acknowledgment_number"] == "ELC/PV/2026/99410"

    # 6. Quick Status Update: Transition to "Verified / Stamped"
    verify_payload = {
        "police_verification_status": "Verified / Stamped",
        "acknowledgment_number": "ELC/PV/2026/99410-STAMPED",
        "verification_date": str(date.today()),
    }
    res = client.put(f"/api/onboarding/{onboard_id}/status", json=verify_payload, headers=admin_headers)
    assert res.status_code == 200
    assert res.json()["police_verification_status"] == "Verified / Stamped"

    # 7. Resident Portal: Check Onboarding status and Form
    res = client.get("/api/tenant/onboarding", headers=tenant_headers)
    assert res.status_code == 200
    tenant_view = res.json()
    assert tenant_view["customer_id"] == cust1.id
    assert tenant_view["police_verification_status"] == "Verified / Stamped"

    # Resident updates personal emergency info
    tenant_update_payload = {
        "father_or_guardian_phone": "9839099887",
        "permanent_address": "House 12, Civil Lines, Kanpur, UP - 208001 (Updated by Resident)",
    }
    res = client.put("/api/tenant/onboarding", json=tenant_update_payload, headers=tenant_headers)
    assert res.status_code == 200
    assert res.json()["father_or_guardian_phone"] == "9839099887"

    # Resident downloads Form-10
    res = client.get("/api/tenant/onboarding/police-form", headers=tenant_headers)
    assert res.status_code == 200
    assert res.json()["digital_compliance_hash"]

    # 8. Export CSV Register
    res = client.get(f"/api/onboarding/export?pg_id={pg.id}", headers=admin_headers)
    assert res.status_code == 200
    assert "text/csv" in res.headers["content-type"]
    assert "Resident Name" in res.text
    assert cust1.name in res.text

    # 9. Delete onboarding record
    res = client.delete(f"/api/onboarding/{onboard_id}", headers=admin_headers)
    assert res.status_code == 200
    assert res.json()["id"] == onboard_id
