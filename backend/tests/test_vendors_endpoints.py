"""
Tests for Milestone 26: Vendor Directory, Maintenance Work Orders & AMC Contracts Desk
Verifies vendor registrations, work order assignment and auto-expense settlement,
Annual Maintenance Contracts (AMC), preventative service visit logs, 1-click renewals, and CSV exports.
"""

from datetime import datetime, date, timedelta, timezone
import pytest
from starlette.testclient import TestClient

from app.models.expense import Expense
from app.models.pg import PG
from app.models.user import User
from app.models.vendor import AMCContract, AMCServiceLog, Vendor, WorkOrder
from app.utils.security import hash_password, create_access_token


@pytest.fixture
def vendor_auth_setup(db_session):
    owner = User(
        username="vendor_mgr",
        email="vendor_mgr@example.com",
        password_hash=hash_password("Password@123"),
        is_active=True,
    )
    db_session.add(owner)
    db_session.commit()
    db_session.refresh(owner)

    pg = PG(
        owner_id=owner.id,
        name="Apex Heights PG",
        address="44 Whitefield Main Road",
        city="Bengaluru",
        contact_number="9876543210",
    )
    db_session.add(pg)
    db_session.commit()
    db_session.refresh(pg)

    token = create_access_token(data={"sub": str(owner.id), "username": owner.username})
    headers = {"Authorization": f"Bearer {token}"}

    return {
        "owner": owner,
        "pg": pg,
        "headers": headers,
    }


def test_vendor_desk_stats(client: TestClient, db_session, vendor_auth_setup):
    pg = vendor_auth_setup["pg"]
    headers = vendor_auth_setup["headers"]

    res = client.get(f"/api/vendors/stats?pg_id={pg.id}", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert "total_vendors" in data
    assert "active_work_orders" in data
    assert "emergency_work_orders" in data
    assert "active_amc_contracts" in data
    assert "amc_services_due_soon" in data
    assert "total_maintenance_expenses" in data


def test_vendor_crud_lifecycle(client: TestClient, db_session, vendor_auth_setup):
    pg = vendor_auth_setup["pg"]
    headers = vendor_auth_setup["headers"]

    # 1. Create Vendor
    payload = {
        "pg_id": pg.id,
        "name": "Reliable Electrical Works",
        "category": "Electrical",
        "contact_person": "Kishore Kumar",
        "phone": "9845112233",
        "email": "kishore.elec@gmail.com",
        "address": "12 BDA Complex, HSR Layout",
        "gstin": "29AABCU4412R1ZX",
        "bank_details": "SBI A/c 2011928192, IFSC SBIN0004051",
        "rating": 4.8,
        "status": "Active",
        "notes": "Available for night-shift emergency fuse and phase trips."
    }
    create_res = client.post("/api/vendors", json=payload, headers=headers)
    assert create_res.status_code == 201
    created_v = create_res.json()
    v_id = created_v["id"]
    assert created_v["name"] == "Reliable Electrical Works"
    assert created_v["category"] == "Electrical"
    assert created_v["phone"] == "9845112233"

    # 2. Get Single Vendor
    get_res = client.get(f"/api/vendors/{v_id}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["contact_person"] == "Kishore Kumar"

    # 3. Filter and List Vendors
    list_res = client.get(f"/api/vendors?pg_id={pg.id}&category=Electrical", headers=headers)
    assert list_res.status_code == 200
    items = list_res.json()
    assert len(items) >= 1
    assert any(x["id"] == v_id for x in items)

    # 4. Search Vendor
    search_res = client.get(f"/api/vendors?pg_id={pg.id}&search=Reliable", headers=headers)
    assert search_res.status_code == 200
    assert len(search_res.json()) >= 1

    # 5. Update Vendor
    up_res = client.put(f"/api/vendors/{v_id}", json={"rating": 5.0, "contact_person": "Kishore K Senior"}, headers=headers)
    assert up_res.status_code == 200
    assert up_res.json()["rating"] == 5.0
    assert up_res.json()["contact_person"] == "Kishore K Senior"

    # 6. Delete Vendor
    del_res = client.delete(f"/api/vendors/{v_id}", headers=headers)
    assert del_res.status_code == 200
    assert client.get(f"/api/vendors/{v_id}", headers=headers).status_code == 404


def test_work_order_full_lifecycle(client: TestClient, db_session, vendor_auth_setup):
    pg = vendor_auth_setup["pg"]
    headers = vendor_auth_setup["headers"]

    # Create vendor for assignment
    v = Vendor(
        pg_id=pg.id,
        name="QuickFix Plumbers",
        category="Plumbing",
        phone="9876001122",
        status="Active",
    )
    db_session.add(v)
    db_session.commit()
    db_session.refresh(v)

    # 1. Create Work Order (Draft)
    wo_payload = {
        "pg_id": pg.id,
        "vendor_id": None,
        "title": "Main Pipeline Pressure Valve Leakage",
        "description": "Ground floor booster pump leaking water into drainage channel.",
        "category": "Plumbing",
        "priority": "Critical / Emergency",
        "room_number": "Ground Pump Room",
        "estimated_cost": 1800.0,
        "notes": "Urgent attention required before evening tank fill."
    }
    wo_create_res = client.post("/api/vendors/work-orders", json=wo_payload, headers=headers)
    assert wo_create_res.status_code == 201
    wo = wo_create_res.json()
    wo_id = wo["id"]
    wo_num = wo["work_order_number"]
    assert wo_num.startswith("WO-")
    assert wo["status"] == "Draft"
    assert wo["priority"] == "Critical / Emergency"

    # 2. Assign Vendor to Work Order
    assign_res = client.put(f"/api/vendors/work-orders/{wo_id}", json={
        "vendor_id": v.id,
        "status": "Assigned / In Progress",
        "scheduled_date": date.today().isoformat()
    }, headers=headers)
    assert assign_res.status_code == 200
    assert assign_res.json()["status"] == "Assigned / In Progress"
    assert assign_res.json()["vendor_id"] == v.id

    # 3. Invoice & Pay Work Order (Auto-syncs into Expense Ledger)
    inv_payload = {
        "final_cost": 1800.0,
        "invoice_number": "INV-QF-9921",
        "payment_mode": "UPI",
        "auto_create_expense": True
    }
    pay_res = client.post(f"/api/vendors/work-orders/{wo_id}/invoice-and-pay", json=inv_payload, headers=headers)
    assert pay_res.status_code == 200
    paid_wo = pay_res.json()
    assert paid_wo["status"] == "Invoiced & Paid"
    assert paid_wo["final_cost"] == 1800.0
    assert paid_wo["invoice_number"] == "INV-QF-9921"
    assert paid_wo["expense_id"] is not None

    # Verify expense record created in Expense ledger
    exp = db_session.query(Expense).filter(Expense.id == paid_wo["expense_id"]).first()
    assert exp is not None
    assert exp.amount == 1800.0
    assert "Work Order" in exp.title
    assert "QuickFix" in exp.notes

    # 4. Clean up Work Order
    del_res = client.delete(f"/api/vendors/work-orders/{wo_id}", headers=headers)
    assert del_res.status_code == 200


def test_amc_contract_full_lifecycle(client: TestClient, db_session, vendor_auth_setup):
    pg = vendor_auth_setup["pg"]
    headers = vendor_auth_setup["headers"]

    # Create vendor
    v = Vendor(
        pg_id=pg.id,
        name="Schindler Elevator India",
        category="Lift / Elevator",
        phone="9900990011",
        status="Active",
    )
    db_session.add(v)
    db_session.commit()
    db_session.refresh(v)

    today = date.today()
    # 1. Create AMC Contract
    amc_payload = {
        "pg_id": pg.id,
        "vendor_id": v.id,
        "title": "Passenger Elevator Comprehensive Maintenance",
        "equipment_name": "Schindler 3300 8-Passenger Automatic Lift",
        "service_scope": "Monthly safety check, grease, door motor inspection, emergency battery backup test.",
        "start_date": today.isoformat(),
        "end_date": (today + timedelta(days=365)).isoformat(),
        "service_frequency": "Monthly",
        "annual_fee": 32000.0,
        "record_initial_expense": True,
        "notes": "Includes free replacement of door rollers and belts."
    }
    create_res = client.post("/api/vendors/amc", json=amc_payload, headers=headers)
    assert create_res.status_code == 201
    amc = create_res.json()
    amc_id = amc["id"]
    assert amc["contract_number"].startswith("AMC-")
    assert amc["status"] == "Active"
    assert amc["annual_fee"] == 32000.0
    assert amc["expense_id"] is not None

    # 2. Retrieve AMC details
    get_res = client.get(f"/api/vendors/amc/{amc_id}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["equipment_name"] == "Schindler 3300 8-Passenger Automatic Lift"

    # 3. Log Preventative Service Visit
    log_payload = {
        "service_date": today.isoformat(),
        "technician_name": "Ramesh Kumar",
        "work_summary": "Completed monthly inspection: Lubricated hoist cables, checked governor safety switch, aligned landing door sill.",
        "parts_replaced": "Landing door rubber guide shoe",
        "additional_charges": 350.0,
        "supervisor_signoff": "vendor_mgr",
        "update_next_service_due_days": 30
    }
    log_res = client.post(f"/api/vendors/amc/{amc_id}/service-logs", json=log_payload, headers=headers)
    assert log_res.status_code == 201
    log = log_res.json()
    assert log["technician_name"] == "Ramesh Kumar"
    assert log["additional_charges"] == 350.0

    # Verify AMC updated with last_service_date and next_service_due
    updated_amc_res = client.get(f"/api/vendors/amc/{amc_id}", headers=headers)
    updated_amc = updated_amc_res.json()
    assert updated_amc["last_service_date"] == today.isoformat()
    assert updated_amc["next_service_due"] == (today + timedelta(days=30)).isoformat()
    assert len(updated_amc["service_logs"]) == 1

    # 4. Clean up AMC Contract
    del_res = client.delete(f"/api/vendors/amc/{amc_id}", headers=headers)
    assert del_res.status_code == 200


def test_amc_one_click_renewal(client: TestClient, db_session, vendor_auth_setup):
    pg = vendor_auth_setup["pg"]
    headers = vendor_auth_setup["headers"]

    v = Vendor(
        pg_id=pg.id,
        name="BlueStar Air Conditioning",
        category="Air Conditioning (HVAC)",
        phone="9844001122",
        status="Active",
    )
    db_session.add(v)
    db_session.commit()
    db_session.refresh(v)

    today = date.today()
    amc = AMCContract(
        contract_number="AMC-202510-9901",
        pg_id=pg.id,
        vendor_id=v.id,
        title="Ductable AC & Split AC Maintenance",
        equipment_name="Dining Hall 5-Ton Ductable Unit",
        start_date=today - timedelta(days=360),
        end_date=today + timedelta(days=5),
        service_frequency="Quarterly",
        annual_fee=24000.0,
        status="Active",
    )
    db_session.add(amc)
    db_session.commit()
    db_session.refresh(amc)

    # 1-Click Renewal
    renew_payload = {
        "new_start_date": (amc.end_date + timedelta(days=1)).isoformat(),
        "annual_fee": 26000.0,
        "notes": "Annual price escalation 8% agreed."
    }
    renew_res = client.post(f"/api/vendors/amc/{amc.id}/renew", json=renew_payload, headers=headers)
    assert renew_res.status_code == 201
    new_amc = renew_res.json()
    assert new_amc["id"] != amc.id
    assert new_amc["renewal_parent_id"] == amc.id
    assert new_amc["annual_fee"] == 26000.0

    # Verify old AMC status transitioned to 'Renewed'
    old_check = client.get(f"/api/vendors/amc/{amc.id}", headers=headers)
    assert old_check.status_code == 200
    assert old_check.json()["status"] == "Renewed"


def test_vendors_export_csv(client: TestClient, db_session, vendor_auth_setup):
    pg = vendor_auth_setup["pg"]
    headers = vendor_auth_setup["headers"]

    # Export Work Orders
    wo_export = client.get(f"/api/vendors/export?export_type=work_orders&pg_id={pg.id}", headers=headers)
    assert wo_export.status_code == 200
    assert "text/csv" in wo_export.headers.get("content-type", "")

    # Export AMC
    amc_export = client.get(f"/api/vendors/export?export_type=amc&pg_id={pg.id}", headers=headers)
    assert amc_export.status_code == 200
    assert "text/csv" in amc_export.headers.get("content-type", "")

    # Export Vendors
    v_export = client.get(f"/api/vendors/export?export_type=vendors&pg_id={pg.id}", headers=headers)
    assert v_export.status_code == 200
    assert "text/csv" in v_export.headers.get("content-type", "")
