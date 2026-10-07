"""
Tests for Milestone 20: Asset & Inventory Management Desk
Verifies asset registration, room inventory, warranty alerts, maintenance logs with expense sync,
physical audits, resident asset defect reporting, and CSV export.
"""

from datetime import date, datetime, timedelta
import pytest
from starlette.testclient import TestClient

from app.models.customer import Customer
from app.models.pg import PG
from app.models.user import User
from app.models.asset import PGAsset, AssetMaintenanceLog, AssetAuditItem
from app.utils.security import hash_password, create_access_token


@pytest.fixture
def asset_auth_setup(db_session):
    owner = User(
        username="asset_admin",
        email="asset_admin@example.com",
        password_hash=hash_password("Password@123"),
        is_active=True,
    )
    db_session.add(owner)
    db_session.commit()
    db_session.refresh(owner)

    pg = PG(
        owner_id=owner.id,
        name="Asset Test PG",
        address="456 Innovation Highway",
        city="Bengaluru",
        contact_number="9876543299",
    )
    db_session.add(pg)
    db_session.commit()
    db_session.refresh(pg)

    cust = Customer(
        pg_id=pg.id,
        name="Vikram Sethi",
        phone="9876500099",
        room_no="301",
        bed_no="Bed-A",
        joining_date=date.today(),
        status="active",
        monthly_rent=8500.0,
        security_deposit=12000.0,
    )
    db_session.add(cust)
    db_session.commit()
    db_session.refresh(cust)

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


def test_asset_management_full_lifecycle(client: TestClient, asset_auth_setup):
    admin_headers = asset_auth_setup["admin_headers"]
    tenant_headers = asset_auth_setup["tenant_headers"]
    pg_id = asset_auth_setup["pg"].id
    today = date.today()

    # 1. Fetch initial stats
    res_stats = client.get("/api/assets/stats", headers=admin_headers)
    assert res_stats.status_code == 200
    stats_data = res_stats.json()
    assert "total_assets" in stats_data
    assert "operational_assets" in stats_data
    assert "warranty_expiring_soon" in stats_data
    assert "total_asset_value" in stats_data

    # 2. Register a new asset (Smart TV in Room 301)
    create_payload = {
        "pg_id": pg_id,
        "asset_tag": "AST-TV-301-TEST",
        "name": "Samsung 43-inch Crystal 4K Smart TV",
        "category": "Electronics & Appliances",
        "location_type": "Room",
        "room_number": "301",
        "brand": "Samsung",
        "model_number": "UA43AUE60AKLXL",
        "serial_number": "SAM-TV-99201",
        "purchase_date": str(today - timedelta(days=90)),
        "purchase_cost": 28990.0,
        "warranty_expiry": str(today + timedelta(days=275)),
        "status": "Operational",
        "condition": "Good",
        "notes": "Wall-mounted above study unit. Comes with voice remote.",
    }
    res_create = client.post("/api/assets", json=create_payload, headers=admin_headers)
    assert res_create.status_code == 201, res_create.text
    created = res_create.json()
    asset_id = created["id"]
    assert created["asset_tag"] == "AST-TV-301-TEST"
    assert created["is_warranty_valid"] is True
    assert created["days_to_warranty_expiry"] > 0

    # 3. Retrieve single asset and list with filter
    res_get = client.get(f"/api/assets/{asset_id}", headers=admin_headers)
    assert res_get.status_code == 200
    assert res_get.json()["name"] == "Samsung 43-inch Crystal 4K Smart TV"

    res_list = client.get("/api/assets?room_number=301", headers=admin_headers)
    assert res_list.status_code == 200
    matching = [a for a in res_list.json() if a["id"] == asset_id]
    assert len(matching) == 1

    # 4. Update asset
    update_payload = {
        "brand": "Samsung India",
        "notes": "Firmware updated to Tizen v6.2. Audio tested.",
    }
    res_update = client.put(f"/api/assets/{asset_id}", json=update_payload, headers=admin_headers)
    assert res_update.status_code == 200
    assert res_update.json()["brand"] == "Samsung India"

    # 5. Record Physical Audit
    audit_payload = {
        "audit_date": str(today),
        "audited_by": "Senior Caretaker",
        "condition_found": "Functional & Clean",
        "action_required": "None",
        "estimated_penalty": 0.0,
        "notes": "Remote working, screen spotless, cables tied cleanly.",
    }
    res_audit = client.post(f"/api/assets/{asset_id}/audit", json=audit_payload, headers=admin_headers)
    assert res_audit.status_code == 201
    audit_data = res_audit.json()
    assert audit_data["condition_found"] == "Functional & Clean"

    res_audits = client.get(f"/api/assets/{asset_id}/audit", headers=admin_headers)
    assert res_audits.status_code == 200
    assert len(res_audits.json()) >= 1

    # 6. Record Maintenance Log with auto expense sync
    maint_payload = {
        "service_type": "Routine Servicing",
        "service_date": str(today),
        "cost": 500.0,
        "technician_name": "Samsung Authorized Care",
        "technician_phone": "1800407267864",
        "work_summary": "HDMI port cleaning and remote button battery replacement",
        "next_service_due": str(today + timedelta(days=180)),
        "sync_to_expenses": True,
    }
    res_maint = client.post(f"/api/assets/{asset_id}/maintenance", json=maint_payload, headers=admin_headers)
    assert res_maint.status_code == 201
    maint_data = res_maint.json()
    assert maint_data["cost"] == 500.0
    assert maint_data["synced_expense_id"] is not None

    res_maint_list = client.get(f"/api/assets/{asset_id}/maintenance", headers=admin_headers)
    assert res_maint_list.status_code == 200
    assert len(res_maint_list.json()) >= 1

    # 7. Check Warranty Alerts endpoint
    res_warranty = client.get("/api/assets/warranty-alerts", headers=admin_headers)
    assert res_warranty.status_code == 200
    assert isinstance(res_warranty.json(), list)

    # 8. Check Room Inventory endpoint
    res_breakdown = client.get(f"/api/assets/room-inventory?pg_id={pg_id}", headers=admin_headers)
    assert res_breakdown.status_code == 200
    assert isinstance(res_breakdown.json(), dict)

    # 9. Tenant Portal: Resident views assets & reports defect
    res_tenant_assets = client.get("/api/tenant/assets", headers=tenant_headers)
    assert res_tenant_assets.status_code == 200
    tenant_items = res_tenant_assets.json()
    assert isinstance(tenant_items, list)
    assert any(a["id"] == asset_id for a in tenant_items)

    report_payload = {
        "asset_id": asset_id,
        "issue_description": "Display backlight flickering intermittently on HDMI 2 port.",
        "severity": "Normal",
    }
    res_report = client.post("/api/tenant/assets/report", json=report_payload, headers=tenant_headers)
    assert res_report.status_code == 200
    report_resp = res_report.json()
    assert "complaint_id" in report_resp
    assert report_resp["asset_status"] == "Under Maintenance"

    # 10. Export CSV
    res_export = client.get(f"/api/assets/export?pg_id={pg_id}", headers=admin_headers)
    assert res_export.status_code == 200
    assert "Asset Tag" in res_export.text
    assert "Samsung 43-inch" in res_export.text

    # 11. Cleanup test asset
    res_del = client.delete(f"/api/assets/{asset_id}", headers=admin_headers)
    assert res_del.status_code == 200
    assert res_del.json()["success"] is True

    # Verify 404 after deletion
    res_del_verify = client.get(f"/api/assets/{asset_id}", headers=admin_headers)
    assert res_del_verify.status_code == 404
