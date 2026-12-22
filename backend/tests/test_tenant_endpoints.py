import pytest
from datetime import date


def test_tenant_portal_full_workflow(client, auth_headers):
    # 1. Create a PG
    pg_res = client.post(
        "/api/pgs",
        json={
            "name": "Orchid Residency PG",
            "city": "Bengaluru",
            "address": "BTM 2nd Stage",
            "contact_number": "9876599999",
            "status": "active",
        },
        headers=auth_headers,
    )
    assert pg_res.status_code == 201
    pg_id = pg_res.json()["id"]

    # 2. Register a Resident
    cust_res = client.post(
        "/api/customers",
        json={
            "pg_id": pg_id,
            "name": "Kavya Sharma",
            "phone": "9811223344",
            "room_no": "302",
            "bed_no": "Bed-1",
            "joining_date": str(date.today()),
            "monthly_rent": 9000.0,
            "security_deposit": 10000.0,
        },
        headers=auth_headers,
    )
    assert cust_res.status_code == 201
    customer_id = cust_res.json()["id"]

    # 3. Tenant Login with default PIN (last 4 digits of phone: '3344')
    t_login_res = client.post(
        "/api/tenant/login",
        json={"phone": "9811223344", "pin": "3344"},
    )
    assert t_login_res.status_code == 200
    t_data = t_login_res.json()
    assert "access_token" in t_data
    tenant_token = t_data["access_token"]
    tenant_headers = {"Authorization": f"Bearer {tenant_token}"}
    assert t_data["tenant"]["name"] == "Kavya Sharma"

    # 4. Tenant Profile Check
    me_res = client.get("/api/tenant/me", headers=tenant_headers)
    assert me_res.status_code == 200
    me_data = me_res.json()
    assert me_data["room_no"] == "302"
    assert me_data["pg_name"] == "Orchid Residency PG"

    # 5. Tenant Dues Check (before payment)
    dues_res = client.get("/api/tenant/dues", headers=tenant_headers)
    assert dues_res.status_code == 200
    dues_data = dues_res.json()
    assert dues_data["monthly_rent"] == 9000.0
    assert dues_data["balance_due"] == 9000.0
    assert dues_data["status"] in ("pending", "overdue")
    assert "upi_id" in dues_data

    # 5b. Owner records partial payment; tenant sees accurate remaining balance and receipt
    cur_month = date.today().strftime("%Y-%m")
    pay_res = client.post(
        "/api/payments",
        json={
            "customer_id": customer_id,
            "amount_paid": 4000.0,
            "billing_month": cur_month,
            "payment_date": str(date.today()),
            "payment_mode": "UPI",
        },
        headers=auth_headers,
    )
    assert pay_res.status_code == 201
    pay_id = pay_res.json()["id"]

    dues_after = client.get("/api/tenant/dues", headers=tenant_headers).json()
    assert dues_after["amount_paid"] == 4000.0
    assert dues_after["balance_due"] == 5000.0
    assert dues_after["status"] == "partial"

    receipt_res = client.get(f"/api/tenant/payments/{pay_id}/receipt", headers=tenant_headers)
    assert receipt_res.status_code == 200
    assert receipt_res.json()["balance_due"] == 5000.0

    # 5c. Tenant token must NOT access owner admin endpoints
    owner_blocked = client.get("/api/customers", headers=tenant_headers)
    assert owner_blocked.status_code == 403

    # 5d. Tenant login requires PIN
    no_pin = client.post("/api/tenant/login", json={"phone": "9811223344"})
    assert no_pin.status_code == 422

    # 5e. Tenant room endpoint works
    room_res = client.get("/api/tenant/room", headers=tenant_headers)
    assert room_res.status_code == 200
    assert room_res.json()["room_no"] == "302"

    # 6. Tenant Lodges a Maintenance Ticket
    complaint_res = client.post(
        "/api/tenant/complaints",
        json={
            "category": "Plumbing",
            "title": "Bathroom shower pressure low",
            "description": "Please check mixer valve pressure",
            "priority": "Medium",
        },
        headers=tenant_headers,
    )
    assert complaint_res.status_code == 201
    ticket_data = complaint_res.json()
    assert ticket_data["room_no"] == "302"
    assert ticket_data["status"] == "Open"
    ticket_id = ticket_data["id"]

    # 7. Tenant Checks Complaints List
    t_list_res = client.get("/api/tenant/complaints", headers=tenant_headers)
    assert t_list_res.status_code == 200
    assert any(c["id"] == ticket_id for c in t_list_res.json())

    # 8. Tenant Notices Check
    notices_res = client.get("/api/tenant/notices", headers=tenant_headers)
    assert notices_res.status_code == 200

    # 9. Tenant Changes PIN
    pin_res = client.put(
        "/api/tenant/change-pin",
        json={"old_pin": "3344", "new_pin": "9999"},
        headers=tenant_headers,
    )
    assert pin_res.status_code == 200

    # Verify Old PIN no longer works
    bad_login = client.post(
        "/api/tenant/login",
        json={"phone": "9811223344", "pin": "3344"},
    )
    assert bad_login.status_code == 401

    # Verify New PIN works
    new_login = client.post(
        "/api/tenant/login",
        json={"phone": "9811223344", "pin": "9999"},
    )
    assert new_login.status_code == 200
