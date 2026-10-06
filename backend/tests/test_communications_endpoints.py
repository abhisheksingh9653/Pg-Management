from datetime import date
import pytest
from app.models.customer import Customer
from app.models.payment import Payment
from app.models.communication import CommunicationLog


def test_communications_workflow(client, auth_headers, test_pg, db_session):
    pg_id = test_pg.id
    today = date.today()
    current_month = today.strftime("%Y-%m")

    # 1. Create a customer with pending rent
    cust = Customer(
        name="Communication Test Resident",
        phone="9876543299",
        email="commtest@example.com",
        room_no="101-C",
        bed_no="Bed A",
        joining_date=today,
        monthly_rent=8000.0,
        security_deposit=16000.0,
        pg_id=pg_id,
        status="active",
    )
    db_session.add(cust)
    db_session.commit()
    db_session.refresh(cust)
    cust_id = cust.id

    # Add partial payment of 3000 (leaving 5000 due)
    payment = Payment(
        customer_id=cust_id,
        amount_paid=3000.0,
        total_due=8000.0,
        billing_month=current_month,
        payment_date=today,
        payment_mode="UPI",
        status="partial",
        receipt_number="REC-TEST-COMM-01",
    )
    db_session.add(payment)
    db_session.commit()

    # 2. Check stats endpoint
    stats_res = client.get("/api/communications/stats", headers=auth_headers)
    assert stats_res.status_code == 200
    stats = stats_res.json()
    assert "total_dispatches" in stats
    assert "pending_dues_candidates" in stats
    assert stats["pending_dues_candidates"] >= 1

    # 3. Check due candidates endpoint
    cand_res = client.get(f"/api/communications/due-candidates?pg_id={pg_id}", headers=auth_headers)
    assert cand_res.status_code == 200
    candidates = cand_res.json()
    assert len(candidates) >= 1
    target_cand = next((c for c in candidates if c["customer_id"] == cust_id), None)
    assert target_cand is not None
    assert target_cand["balance_due"] == 5000.0
    assert "wa.me" in target_cand["suggested_whatsapp_url"]
    assert "9876543299" in target_cand["suggested_whatsapp_url"]
    assert "5,000.00" in target_cand["preview_message"]

    # 4. Dispatch single rent reminder
    send_payload = {
        "customer_id": cust_id,
        "message_type": "rent_reminder",
        "channel": "whatsapp",
        "billing_month": current_month,
    }
    send_res = client.post("/api/communications/send", json=send_payload, headers=auth_headers)
    assert send_res.status_code == 201
    log_data = send_res.json()
    assert log_data["customer_id"] == cust_id
    assert log_data["recipient_name"] == "Communication Test Resident"
    assert log_data["message_type"] == "rent_reminder"
    assert log_data["channel"] == "whatsapp"
    assert log_data["status"] == "sent"
    assert "wa.me" in log_data["whatsapp_url"]
    log_id = log_data["id"]

    # 5. Dispatch welcome kit
    welcome_res = client.post(f"/api/communications/welcome-kit/{cust_id}?channel=both", headers=auth_headers)
    assert welcome_res.status_code == 201
    w_data = welcome_res.json()
    assert w_data["message_type"] == "welcome_kit"
    assert "WELCOME TO" in w_data["message_body"]
    assert "tenant.html" in w_data["message_body"]

    # 6. Dispatch batch reminders
    batch_payload = {
        "pg_id": pg_id,
        "billing_month": current_month,
        "filter_type": "all_dues",
        "channel": "whatsapp",
    }
    batch_res = client.post("/api/communications/batch-reminders", json=batch_payload, headers=auth_headers)
    assert batch_res.status_code == 201
    b_data = batch_res.json()
    assert b_data["dispatched_count"] >= 1
    assert len(b_data["items"]) >= 1

    # 7. List logs with filter
    logs_res = client.get(f"/api/communications/logs?pg_id={pg_id}", headers=auth_headers)
    assert logs_res.status_code == 200
    logs = logs_res.json()
    assert len(logs) >= 3

    # 8. Delete communication log
    del_res = client.delete(f"/api/communications/logs/{log_id}", headers=auth_headers)
    assert del_res.status_code == 200
    assert "deleted successfully" in del_res.json()["message"]
