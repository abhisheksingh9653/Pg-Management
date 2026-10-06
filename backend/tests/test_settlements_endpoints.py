from datetime import date, timedelta
import pytest
from app.models.customer import Customer
from app.models.payment import Payment
from app.models.settlement import Settlement


def test_settlements_full_lifecycle(client, auth_headers, test_pg, db_session):
    pg_id = test_pg.id
    today = date.today()
    current_month = today.strftime("%Y-%m")

    # 1. Create a resident with security deposit and partial rent
    cust = Customer(
        name="Settlement Test Tenant",
        phone="9988776655",
        email="settlement_test@example.com",
        room_no="202-B",
        bed_no="Bed 1",
        joining_date=today - timedelta(days=120),
        monthly_rent=9000.0,
        security_deposit=18000.0,
        pg_id=pg_id,
        status="active",
        portal_pin="6655",
    )
    db_session.add(cust)
    db_session.commit()
    db_session.refresh(cust)
    cust_id = cust.id

    # Record partial payment: 5000 paid out of 9000 (leaves 4000 due)
    payment = Payment(
        customer_id=cust_id,
        amount_paid=5000.0,
        total_due=9000.0,
        billing_month=current_month,
        payment_date=today,
        payment_mode="UPI",
        status="partial",
        receipt_number="REC-TEST-SETTLE-01",
    )
    db_session.add(payment)
    db_session.commit()

    # 2. Check stats endpoint
    stats_res = client.get("/api/settlements/stats", headers=auth_headers)
    assert stats_res.status_code == 200
    stats = stats_res.json()
    assert "total_settlements" in stats
    assert "total_deposits_held_in_system" in stats
    assert stats["total_deposits_held_in_system"] >= 18000.0

    # 3. Check candidate pre-calculation endpoint
    cand_res = client.get(f"/api/settlements/candidate/{cust_id}", headers=auth_headers)
    assert cand_res.status_code == 200
    candidate = cand_res.json()
    assert candidate["customer_id"] == cust_id
    assert candidate["security_deposit_held"] == 18000.0
    assert candidate["calculated_pending_dues"] == 4000.0
    assert candidate["suggested_net_refund"] == 14000.0
    assert candidate["has_existing_settlement"] is False

    # 4. Create a settlement with deductions
    settle_payload = {
        "customer_id": cust_id,
        "vacate_date": str(today),
        "notice_date": str(today - timedelta(days=30)),
        "keys_returned": True,
        "room_inspection_passed": True,
        "inspection_notes": "Room handed over in good state. 1 key returned.",
        "inventory_checklist": "Keys: OK; Fan: OK; Geyser: OK; AC Remote: OK",
        "security_deposit_held": 18000.0,
        "unpaid_rent_deduction": 4000.0,
        "utility_charges_deduction": 500.0,
        "damage_repair_deduction": 0.0,
        "cleaning_charges_deduction": 500.0,
        "other_deductions": 0.0,
        "deduction_reasons": "₹4,000 pending rent for current month, ₹500 deep cleaning, ₹500 utility electricity share",
        "refund_payment_mode": "UPI",
        "refund_transaction_ref": "UPI/20261006/UTR99881122",
        "refund_paid_date": str(today),
        "tenant_bank_account": "tenant@okhdfcbank",
        "status": "refunded",
        "auto_vacate_customer": True,
    }
    create_res = client.post("/api/settlements", json=settle_payload, headers=auth_headers)
    assert create_res.status_code == 201
    settlement = create_res.json()
    settle_id = settlement["id"]
    assert settlement["settlement_number"].startswith("CLR-")
    assert settlement["security_deposit_held"] == 18000.0
    assert settlement["total_deductions"] == 5000.0
    assert settlement["net_refund_amount"] == 13000.0  # 18000 - 5000
    assert settlement["status"] == "refunded"
    assert settlement["refund_payment_mode"] == "UPI"

    # Verify that resident is automatically marked vacated
    db_session.refresh(cust)
    assert cust.status == "vacated"
    assert cust.leaving_date == today

    # 5. List settlements and filter
    list_res = client.get(f"/api/settlements?pg_id={pg_id}&status=refunded", headers=auth_headers)
    assert list_res.status_code == 200
    settlements = list_res.json()
    assert len(settlements) >= 1
    found = next((s for s in settlements if s["id"] == settle_id), None)
    assert found is not None

    # 6. Get single settlement
    single_res = client.get(f"/api/settlements/{settle_id}", headers=auth_headers)
    assert single_res.status_code == 200
    assert single_res.json()["net_refund_amount"] == 13000.0

    # 7. Update settlement
    update_payload = {
        "inspection_notes": "Updated remarks: Deep cleaning completed, refund verified.",
        "refund_transaction_ref": "UPI/20261006/UTR99881122-VERIFIED",
    }
    update_res = client.put(f"/api/settlements/{settle_id}", json=update_payload, headers=auth_headers)
    assert update_res.status_code == 200
    assert "VERIFIED" in update_res.json()["refund_transaction_ref"]

    # 8. Get No-Dues Clearance Certificate
    cert_res = client.get(f"/api/settlements/{settle_id}/certificate", headers=auth_headers)
    assert cert_res.status_code == 200
    cert = cert_res.json()
    assert cert["settlement_number"] == settlement["settlement_number"]
    assert cert["resident_name"] == "Settlement Test Tenant"
    assert cert["net_refund_amount"] == 13000.0
    assert cert["total_deductions"] == 5000.0
    assert len(cert["certificate_verification_hash"]) == 16
    assert cert["refund_status"] == "REFUNDED"

    # 9. Tenant Portal Notice to Vacate Flow
    tenant_login_res = client.post("/api/tenant/login", json={"phone": "9988776655", "pin": "6655"})
    assert tenant_login_res.status_code == 200
    tenant_token = tenant_login_res.json()["access_token"]
    tenant_headers = {"Authorization": f"Bearer {tenant_token}"}

    # Fetch tenant settlement status
    t_settle_res = client.get("/api/tenant/settlement", headers=tenant_headers)
    assert t_settle_res.status_code == 200
    t_settle = t_settle_res.json()
    assert t_settle["has_settlement"] is True
    assert t_settle["settlement_number"] == settlement["settlement_number"]
    assert t_settle["net_refund_amount"] == 13000.0

    # 10. Clean up / Delete settlement
    del_res = client.delete(f"/api/settlements/{settle_id}", headers=auth_headers)
    assert del_res.status_code == 200
    assert "deleted successfully" in del_res.json()["message"]
