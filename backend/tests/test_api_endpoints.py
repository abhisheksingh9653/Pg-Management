import pytest
from datetime import date


def test_health_check(client):
    response = client.get("/api/health")
    assert response.status_code in [200, 503]
    data = response.json()
    assert "service" in data
    assert data["service"] == "pg-management-api"


def test_auth_login_success(client, test_user):
    response = client.post(
        "/api/auth/login",
        json={"username_or_email": "testowner", "password": "Password@123"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["username"] == "testowner"


def test_auth_login_invalid_credentials(client):
    response = client.post(
        "/api/auth/login",
        json={"username_or_email": "testowner", "password": "WrongPassword999"},
    )
    assert response.status_code == 401
    assert "Invalid credentials" in response.json()["detail"]


def test_auth_me(client, auth_headers):
    response = client.get("/api/auth/me", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["username"] == "testowner"
    assert data["email"] == "owner@testpg.com"


def test_pg_crud_workflow(client, auth_headers):
    # 1. Create PG
    create_payload = {
        "name": "Sunrise Grand PG",
        "city": "Bengaluru",
        "address": "45th Cross, HSR Layout",
        "contact_number": "9123456780",
        "status": "active",
        "description": "Premium 2-sharing rooms with Wi-Fi and food",
    }
    response = client.post("/api/pgs", json=create_payload, headers=auth_headers)
    assert response.status_code == 201
    created_pg = response.json()
    pg_id = created_pg["id"]
    assert created_pg["name"] == "Sunrise Grand PG"

    # 2. Prevent duplicate PG name for same owner
    dup_res = client.post("/api/pgs", json=create_payload, headers=auth_headers)
    assert dup_res.status_code == 400
    assert "already exists" in dup_res.json()["detail"]

    # 3. Read PG list
    list_res = client.get("/api/pgs", headers=auth_headers)
    assert list_res.status_code == 200
    pg_ids = [p["id"] for p in list_res.json()]
    assert pg_id in pg_ids

    # 4. Update PG
    update_payload = {"city": "Bengaluru South", "status": "active"}
    update_res = client.put(f"/api/pgs/{pg_id}", json=update_payload, headers=auth_headers)
    assert update_res.status_code == 200
    assert update_res.json()["city"] == "Bengaluru South"


def test_customer_and_payment_workflow(client, auth_headers, test_pg):
    # 1. Onboard customer
    cust_payload = {
        "pg_id": test_pg.id,
        "name": "Rahul Verma",
        "phone": "+91 9876543210",
        "email": "rahul.verma@example.com",
        "room_no": "204",
        "bed_no": "Bed-A",
        "monthly_rent": 8500.0,
        "security_deposit": 5000.0,
        "joining_date": str(date.today()),
        "status": "active",
        "id_proof_type": "Aadhaar Card",
        "id_proof_number": "1234 5678 9012",
        "emergency_contact_name": "Suresh Verma",
        "emergency_contact_phone": "9812345678",
    }
    cust_res = client.post("/api/customers", json=cust_payload, headers=auth_headers)
    assert cust_res.status_code == 201
    customer = cust_res.json()
    cust_id = customer["id"]
    assert customer["name"] == "Rahul Verma"
    assert customer["phone"] == "9876543210"  # Normalized to 10 digits

    # 2. Verify Deletion Guard: PG cannot be deleted while active residents exist
    del_pg_res = client.delete(f"/api/pgs/{test_pg.id}", headers=auth_headers)
    assert del_pg_res.status_code == 400
    assert "Cannot delete PG" in del_pg_res.json()["detail"]

    # 3. Record Rent Payment
    current_month = date.today().strftime("%Y-%m")
    pay_payload = {
        "customer_id": cust_id,
        "amount_paid": 8500.0,
        "billing_month": current_month,
        "payment_date": str(date.today()),
        "payment_mode": "UPI",
        "transaction_reference": "UPI9988776655",
        "notes": "Full rent for month",
    }
    pay_res = client.post("/api/payments", json=pay_payload, headers=auth_headers)
    assert pay_res.status_code == 201
    payment = pay_res.json()
    assert payment["receipt_number"].startswith(f"REC-{current_month.replace('-', '')}-")
    assert payment["status"] == "paid"
    pay_id = payment["id"]

    # 4. View Printable Receipt
    receipt_res = client.get(f"/api/payments/{pay_id}/receipt", headers=auth_headers)
    assert receipt_res.status_code == 200
    receipt_data = receipt_res.json()
    assert receipt_data["customer"]["name"] == "Rahul Verma"
    assert receipt_data["property"]["name"] == test_pg.name
    assert receipt_data["amount_paid"] == 8500.0

    # 5. Check Pending Dues (should be empty/0 for this resident since full rent paid)
    dues_res = client.get(f"/api/payments/pending-dues?billing_month={current_month}", headers=auth_headers)
    assert dues_res.status_code == 200
    dues_data = dues_res.json()
    assert isinstance(dues_data, list)
    assert len(dues_data) == 0

    # 6. Mark resident as vacated
    vacate_res = client.post(
        f"/api/customers/{cust_id}/vacate",
        params={"leaving_date": str(date.today())},
        headers=auth_headers,
    )
    assert vacate_res.status_code == 200
    assert vacate_res.json()["status"] == "vacated"


def test_reports_and_analytics(client, auth_headers, test_pg):
    # Overview includes room/bed stats and pending complaints
    overview_res = client.get("/api/reports/overview", headers=auth_headers)
    assert overview_res.status_code == 200
    data = overview_res.json()
    assert "properties" in data
    assert "rooms" in data
    assert "complaints" in data
    assert "residents" in data
    assert "financials" in data
    assert "collection_rate_percent" in data["financials"]

    # Payments CSV Export
    pay_csv_res = client.get("/api/reports/export/payments", headers=auth_headers)
    assert pay_csv_res.status_code == 200
    assert "text/csv" in pay_csv_res.headers.get("content-type", "")
    assert "Receipt No" in pay_csv_res.text


def test_duplicate_bed_allocation_and_checkout(client, auth_headers, test_pg):
    today = str(date.today())
    # Create first active tenant in 101 / Bed-A
    r1 = client.post(
        "/api/customers",
        json={
            "pg_id": test_pg.id,
            "name": "Amit Kumar",
            "phone": "9876500001",
            "room_no": "101",
            "bed_no": "Bed-A",
            "monthly_rent": 8000.0,
            "security_deposit": 10000.0,
            "joining_date": today,
            "status": "active",
        },
        headers=auth_headers,
    )
    assert r1.status_code == 201
    t1_id = r1.json()["id"]

    # Attempt duplicate bed with different spacing ('Bed A' vs 'Bed-A')
    dup = client.post(
        "/api/customers",
        json={
            "pg_id": test_pg.id,
            "name": "Rohit Singh",
            "phone": "9876500002",
            "room_no": "101",
            "bed_no": "Bed A",
            "monthly_rent": 8000.0,
            "security_deposit": 10000.0,
            "joining_date": today,
            "status": "active",
        },
        headers=auth_headers,
    )
    assert dup.status_code == 400
    assert "already occupied" in dup.json()["detail"]

    # Checkout with deposit settlement
    co = client.post(
        f"/api/customers/{t1_id}/checkout",
        json={
            "leaving_date": today,
            "deductions": 2500.0,
            "deduction_notes": "Cleaning & minor paint",
            "refund_mode": "UPI",
        },
        headers=auth_headers,
    )
    assert co.status_code == 200
    assert co.json()["customer"]["status"] == "vacated"
    assert co.json()["settlement"]["net_refund"] == 7500.0

    # Bed-A is now free for a new tenant
    r2 = client.post(
        "/api/customers",
        json={
            "pg_id": test_pg.id,
            "name": "Rohit Singh",
            "phone": "9876500002",
            "room_no": "101",
            "bed_no": "Bed-A",
            "monthly_rent": 8000.0,
            "security_deposit": 10000.0,
            "joining_date": today,
            "status": "active",
        },
        headers=auth_headers,
    )
    assert r2.status_code == 201
