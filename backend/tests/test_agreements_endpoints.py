"""
Tests for Milestone 25: Digital Rental Agreements, E-Signatures, Stamp Duty & Document Vault
Verifies 11-month standard agreement generation, dual-party e-signatures,
cryptographic SHA-256 digital seals, 1-click renewals, document vault uploads and verifications,
printable legal sheets, and CSV export.
"""

from datetime import datetime, date, timedelta, timezone
import pytest
from starlette.testclient import TestClient

from app.models.agreement import RentalAgreement, TenantDocument
from app.models.customer import Customer
from app.models.pg import PG
from app.models.room import Room
from app.models.user import User
from app.utils.security import hash_password, create_access_token


@pytest.fixture
def agreement_auth_setup(db_session):
    owner = User(
        username="agr_admin",
        email="agr_admin@example.com",
        password_hash=hash_password("Password@123"),
        is_active=True,
    )
    db_session.add(owner)
    db_session.commit()
    db_session.refresh(owner)

    pg = PG(
        owner_id=owner.id,
        name="Serenity Prime PG",
        address="100 Koramangala Outer Ring Road",
        city="Bengaluru",
        contact_number="9876543210",
    )
    db_session.add(pg)
    db_session.commit()
    db_session.refresh(pg)

    room = Room(
        pg_id=pg.id,
        room_number="101",
        floor="1st Floor",
        sharing_type=2,
        base_rent=8500.0,
        has_attached_bathroom=True,
        has_ac=True,
    )
    db_session.add(room)
    db_session.commit()
    db_session.refresh(room)

    customer = Customer(
        pg_id=pg.id,
        name="Vikram Seth",
        phone="9876543299",
        email="vikram.seth@example.com",
        room_no="101",
        bed_no="Bed A",
        joining_date=date.today(),
        monthly_rent=8500.0,
        security_deposit=17000.0,
        status="active",
    )
    db_session.add(customer)
    db_session.commit()
    db_session.refresh(customer)

    admin_token = create_access_token(data={"sub": str(owner.id), "username": owner.username})
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Tenant portal token
    tenant_token = create_access_token(data={"sub": str(customer.id), "role": "tenant", "customer_id": customer.id})
    tenant_headers = {"Authorization": f"Bearer {tenant_token}"}

    return {
        "admin": owner,
        "pg": pg,
        "customer": customer,
        "room": room,
        "admin_headers": admin_headers,
        "tenant_headers": tenant_headers,
    }


def test_agreement_stats_and_empty_list(client: TestClient, agreement_auth_setup):
    headers = agreement_auth_setup["admin_headers"]
    pg_id = agreement_auth_setup["pg"].id

    res = client.get(f"/api/agreements/stats?pg_id={pg_id}", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert "total_agreements" in data
    assert "active_agreements" in data
    assert "pending_resident_signature" in data
    assert "fully_executed" in data
    assert "expiring_in_30_days" in data
    assert "vault_documents_count" in data
    assert data["total_agreements"] == 0

    res_list = client.get(f"/api/agreements?pg_id={pg_id}", headers=headers)
    assert res_list.status_code == 200
    assert res_list.json() == []


def test_agreement_create_and_update(client: TestClient, agreement_auth_setup):
    headers = agreement_auth_setup["admin_headers"]
    pg = agreement_auth_setup["pg"]
    cust = agreement_auth_setup["customer"]

    payload = {
        "pg_id": pg.id,
        "customer_id": cust.id,
        "room_number": "101",
        "bed_number": "Bed A",
        "start_date": date.today().isoformat(),
        "lock_in_period_months": 3,
        "notice_period_days": 30,
        "monthly_rent": 8500.0,
        "security_deposit": 17000.0,
        "maintenance_charges": 500.0,
        "e_stamp_number": "IN-KA-887766554433",
        "e_stamp_amount": 100.0,
        "notes": "Standard 11-month contract with 3-month lock-in.",
    }

    res = client.post("/api/agreements", json=payload, headers=headers)
    assert res.status_code == 201
    created = res.json()
    assert created["agreement_number"].startswith("AGR-")
    assert created["status"] == "Pending Resident Signature"
    assert created["customer_name"] == cust.name
    assert created["pg_name"] == pg.name
    assert created["manager_signed_at"] is not None
    assert created["resident_signed_at"] is None
    assert created["is_fully_executed"] is False
    assert created["end_date"] is not None
    agr_id = created["id"]

    # Update agreement
    up_payload = {
        "maintenance_charges": 600.0,
        "notice_period_days": 45,
        "notes": "Updated maintenance charges and notice period to 45 days.",
    }
    res_up = client.put(f"/api/agreements/{agr_id}", json=up_payload, headers=headers)
    assert res_up.status_code == 200
    updated = res_up.json()
    assert updated["maintenance_charges"] == 600.0
    assert updated["notice_period_days"] == 45


def test_agreement_e_signatures_and_digital_seal(client: TestClient, agreement_auth_setup):
    admin_headers = agreement_auth_setup["admin_headers"]
    tenant_headers = agreement_auth_setup["tenant_headers"]
    pg = agreement_auth_setup["pg"]
    cust = agreement_auth_setup["customer"]

    # Create agreement
    res = client.post("/api/agreements", json={
        "pg_id": pg.id,
        "customer_id": cust.id,
        "room_number": "101",
        "bed_number": "Bed A",
        "start_date": date.today().isoformat(),
        "monthly_rent": 8500.0,
        "security_deposit": 17000.0,
        "e_stamp_number": "IN-KA-SEAL-TEST-01",
    }, headers=admin_headers)
    assert res.status_code == 201
    agr_id = res.json()["id"]

    # Resident signs via resident portal route
    sign_payload = {
        "signatory_type": "resident",
        "signatory_name": cust.name,
        "signature_declaration": "I accept all terms and rules.",
    }
    res_sign = client.post(f"/api/tenant/agreements/{agr_id}/sign", json=sign_payload, headers=tenant_headers)
    assert res_sign.status_code == 200
    signed = res_sign.json()
    assert signed["status"] == "Fully Executed"
    assert signed["is_fully_executed"] is True
    assert signed["resident_signed_at"] is not None
    assert signed["resident_signatory_name"] == cust.name
    assert signed["digital_seal_hash"] is not None
    assert len(signed["digital_seal_hash"]) == 64  # SHA-256


def test_agreement_printable_document(client: TestClient, agreement_auth_setup):
    admin_headers = agreement_auth_setup["admin_headers"]
    tenant_headers = agreement_auth_setup["tenant_headers"]
    pg = agreement_auth_setup["pg"]
    cust = agreement_auth_setup["customer"]

    # Create and sign agreement
    create_res = client.post("/api/agreements", json={
        "pg_id": pg.id,
        "customer_id": cust.id,
        "room_number": "101",
        "bed_number": "Bed A",
        "start_date": date.today().isoformat(),
        "monthly_rent": 8500.0,
        "security_deposit": 17000.0,
        "e_stamp_number": "IN-KA-PRINT-9988",
    }, headers=admin_headers)
    agr_id = create_res.json()["id"]

    client.post(f"/api/tenant/agreements/{agr_id}/sign", json={
        "signatory_type": "resident",
        "signatory_name": cust.name,
    }, headers=tenant_headers)

    # Admin printable sheet
    res_admin_print = client.get(f"/api/agreements/{agr_id}/printable", headers=admin_headers)
    assert res_admin_print.status_code == 200
    data = res_admin_print.json()
    assert data["agreement_number"] == create_res.json()["agreement_number"]
    assert data["pg_name"] == pg.name
    assert data["resident_name"] == cust.name
    assert data["monthly_rent"] == 8500.0
    assert len(data["house_rules"]) >= 1
    assert data["digital_seal_hash"] is not None
    assert data["is_fully_executed"] is True

    # Tenant printable sheet
    res_tenant_print = client.get(f"/api/tenant/agreements/{agr_id}/printable", headers=tenant_headers)
    assert res_tenant_print.status_code == 200
    assert res_tenant_print.json()["agreement_number"] == data["agreement_number"]


def test_agreement_one_click_renewal(client: TestClient, agreement_auth_setup):
    admin_headers = agreement_auth_setup["admin_headers"]
    pg = agreement_auth_setup["pg"]
    cust = agreement_auth_setup["customer"]

    # Create original agreement
    res = client.post("/api/agreements", json={
        "pg_id": pg.id,
        "customer_id": cust.id,
        "room_number": "101",
        "bed_number": "Bed A",
        "start_date": date.today().isoformat(),
        "monthly_rent": 8000.0,
        "security_deposit": 16000.0,
    }, headers=admin_headers)
    old_agr_id = res.json()["id"]

    # 1-Click Renew agreement
    renew_payload = {
        "new_monthly_rent": 8500.0,
        "new_security_deposit": 17000.0,
        "e_stamp_number": "IN-KA-RENEW-2026",
        "notes": "Annual 6% rent increment renewal.",
    }
    renew_res = client.post(f"/api/agreements/{old_agr_id}/renew", json=renew_payload, headers=admin_headers)
    assert renew_res.status_code == 201
    new_agr = renew_res.json()
    assert new_agr["renewal_parent_id"] == old_agr_id
    assert new_agr["monthly_rent"] == 8500.0
    assert new_agr["security_deposit"] == 17000.0
    assert new_agr["status"] == "Pending Resident Signature"

    # Verify old agreement status is now "Renewed"
    old_fetch = client.get(f"/api/agreements/{old_agr_id}", headers=admin_headers)
    assert old_fetch.status_code == 200
    assert old_fetch.json()["status"] == "Renewed"


def test_tenant_document_vault_lifecycle(client: TestClient, agreement_auth_setup):
    admin_headers = agreement_auth_setup["admin_headers"]
    tenant_headers = agreement_auth_setup["tenant_headers"]
    pg = agreement_auth_setup["pg"]
    cust = agreement_auth_setup["customer"]

    # 1. Resident uploads an Aadhaar Card via tenant portal
    doc_payload = {
        "document_type": "Government ID / Aadhaar",
        "document_title": "Self-Attested Aadhaar Card Copy",
        "document_number": "XXXX-XXXX-9901",
        "file_url": "vault/aadhaar_vikram.pdf",
        "notes": "Uploaded from mobile device during check-in.",
    }
    res_upload = client.post("/api/tenant/documents", json=doc_payload, headers=tenant_headers)
    assert res_upload.status_code == 201
    uploaded = res_upload.json()
    assert uploaded["verification_status"] == "Pending Verification"
    assert uploaded["customer_name"] == cust.name
    doc_id = uploaded["id"]

    # 2. Resident views uploaded documents
    res_tenant_list = client.get("/api/tenant/documents", headers=tenant_headers)
    assert res_tenant_list.status_code == 200
    assert len(res_tenant_list.json()) >= 1

    # 3. Admin lists vault documents
    res_admin_list = client.get(f"/api/documents?pg_id={pg.id}", headers=admin_headers)
    assert res_admin_list.status_code == 200
    assert any(d["id"] == doc_id for d in res_admin_list.json())

    # 4. Admin approves / stamps document
    verify_payload = {
        "verification_status": "Verified / Approved",
        "notes": "Verified against physical original card.",
    }
    res_verify = client.put(f"/api/documents/{doc_id}/verify", json=verify_payload, headers=admin_headers)
    assert res_verify.status_code == 200
    verified = res_verify.json()
    assert verified["verification_status"] == "Verified / Approved"
    assert verified["verified_by"] is not None

    # 5. Delete document
    res_del = client.delete(f"/api/documents/{doc_id}", headers=admin_headers)
    assert res_del.status_code == 200


def test_agreement_csv_export_and_delete(client: TestClient, agreement_auth_setup):
    admin_headers = agreement_auth_setup["admin_headers"]
    pg = agreement_auth_setup["pg"]
    cust = agreement_auth_setup["customer"]

    # Create agreement
    create_res = client.post("/api/agreements", json={
        "pg_id": pg.id,
        "customer_id": cust.id,
        "room_number": "101",
        "bed_number": "Bed A",
        "start_date": date.today().isoformat(),
        "monthly_rent": 8500.0,
        "security_deposit": 17000.0,
    }, headers=admin_headers)
    agr_id = create_res.json()["id"]

    # Export CSV
    res_csv = client.get(f"/api/agreements/export?pg_id={pg.id}", headers=admin_headers)
    assert res_csv.status_code == 200
    assert res_csv.headers["content-type"].startswith("text/csv")
    csv_text = res_csv.text
    assert "Agreement Ref" in csv_text
    assert "Vikram Seth" in csv_text

    # Delete draft agreement
    res_del = client.delete(f"/api/agreements/{agr_id}", headers=admin_headers)
    assert res_del.status_code == 200
    assert "deleted successfully" in res_del.json()["message"]
