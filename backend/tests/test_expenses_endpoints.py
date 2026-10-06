import io
import pytest
from datetime import date, timedelta


def test_expenses_crud_workflow(client, auth_headers):
    # 1. Create a PG property for scoping
    pg_res = client.post(
        "/api/pgs",
        json={
            "name": "Expense Test PG",
            "city": "Bengaluru",
            "address": "BTM Layout 2nd Stage",
            "contact_number": "9123456789",
            "status": "active",
        },
        headers=auth_headers,
    )
    assert pg_res.status_code == 201
    pg_id = pg_res.json()["id"]

    today = date.today()
    current_month = today.strftime("%Y-%m")

    # 2. Log a property-specific expense (Electricity)
    elec_payload = {
        "pg_id": pg_id,
        "title": "BESCOM Electricity Bill October",
        "category": "Electricity",
        "amount": 3500.50,
        "expense_date": today.isoformat(),
        "billing_month": current_month,
        "payment_mode": "UPI",
        "reference_number": "BESCOM-TEST-101",
        "notes": "Main electrical meter",
    }
    create_res = client.post("/api/expenses", json=elec_payload, headers=auth_headers)
    assert create_res.status_code == 201
    exp1 = create_res.json()
    assert exp1["title"] == elec_payload["title"]
    assert exp1["amount"] == 3500.50
    assert exp1["pg_id"] == pg_id
    assert exp1["pg_name"] == "Expense Test PG"
    exp1_id = exp1["id"]

    # 3. Log an overhead / global expense (Food & Mess)
    food_payload = {
        "pg_id": None,
        "title": "Provisions & Rice Bags Purchase",
        "category": "Food & Mess",
        "amount": 4200.00,
        "expense_date": (today - timedelta(days=1)).isoformat(),
        "billing_month": current_month,
        "payment_mode": "Bank Transfer",
        "reference_number": "GROC-992",
        "notes": "Bulk supply purchase",
    }
    create_res2 = client.post("/api/expenses", json=food_payload, headers=auth_headers)
    assert create_res2.status_code == 201
    exp2 = create_res2.json()
    assert exp2["pg_name"] == "Global / Overhead"

    # 4. List all expenses
    list_res = client.get("/api/expenses", headers=auth_headers)
    assert list_res.status_code == 200
    all_expenses = list_res.json()
    assert len(all_expenses) >= 2

    # 5. Filter by property
    filter_pg = client.get(f"/api/expenses?pg_id={pg_id}", headers=auth_headers)
    assert filter_pg.status_code == 200
    assert all(e["pg_id"] == pg_id for e in filter_pg.json())

    # 6. Filter by category
    filter_cat = client.get("/api/expenses?category=Electricity", headers=auth_headers)
    assert filter_cat.status_code == 200
    assert all(e["category"] == "Electricity" for e in filter_cat.json())

    # 7. Search filter
    search_res = client.get("/api/expenses?search=BESCOM", headers=auth_headers)
    assert search_res.status_code == 200
    assert len(search_res.json()) >= 1

    # 8. Get single expense
    get_res = client.get(f"/api/expenses/{exp1_id}", headers=auth_headers)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == exp1_id

    # 9. Update expense
    update_res = client.put(
        f"/api/expenses/{exp1_id}",
        json={"amount": 3650.00, "notes": "Updated meter reading"},
        headers=auth_headers,
    )
    assert update_res.status_code == 200
    assert update_res.json()["amount"] == 3650.00
    assert update_res.json()["notes"] == "Updated meter reading"

    # 10. Delete expense
    del_res = client.delete(f"/api/expenses/{exp1_id}", headers=auth_headers)
    assert del_res.status_code == 200

    # 11. Verify 404 after deletion
    get_del = client.get(f"/api/expenses/{exp1_id}", headers=auth_headers)
    assert get_del.status_code == 404


def test_expense_stats_and_net_profit(client, auth_headers):
    # 1. Create a PG
    pg_res = client.post(
        "/api/pgs",
        json={
            "name": "Profitability Test PG",
            "city": "Bengaluru",
            "address": "Koramangala 5th Block",
            "contact_number": "9123456788",
            "status": "active",
        },
        headers=auth_headers,
    )
    assert pg_res.status_code == 201
    pg_id = pg_res.json()["id"]

    today = date.today()
    current_month = today.strftime("%Y-%m")

    # 2. Add customer
    cust_res = client.post(
        "/api/customers",
        json={
            "pg_id": pg_id,
            "name": "Finance Resident",
            "phone": "9998887711",
            "room_no": "501",
            "joining_date": today.isoformat(),
            "monthly_rent": 10000.0,
            "status": "active",
        },
        headers=auth_headers,
    )
    assert cust_res.status_code == 201
    cust_id = cust_res.json()["id"]

    # 3. Add payment for this resident
    pay_res = client.post(
        "/api/payments",
        json={
            "customer_id": cust_id,
            "amount_paid": 10000.0,
            "payment_date": today.isoformat(),
            "billing_month": current_month,
            "payment_mode": "UPI",
            "status": "paid",
        },
        headers=auth_headers,
    )
    assert pay_res.status_code == 201

    # 4. Add an expense for this PG
    exp_res = client.post(
        "/api/expenses",
        json={
            "pg_id": pg_id,
            "title": "Cook Salary",
            "category": "Salaries",
            "amount": 4000.0,
            "expense_date": today.isoformat(),
            "billing_month": current_month,
            "payment_mode": "Bank Transfer",
        },
        headers=auth_headers,
    )
    assert exp_res.status_code == 201

    # 5. Query stats scoped to this PG
    stats_res = client.get(
        f"/api/expenses/stats?pg_id={pg_id}&billing_month={current_month}",
        headers=auth_headers,
    )
    assert stats_res.status_code == 200
    stats = stats_res.json()
    assert stats["gross_collected_month"] == 10000.0
    assert stats["total_expenses_month"] == 4000.0
    assert stats["net_profit_month"] == 6000.0
    assert stats["profit_margin_percent"] == 60.0
    assert len(stats["category_breakdown"]) >= 1
    assert stats["category_breakdown"][0]["category"] == "Salaries"


def test_expense_csv_export(client, auth_headers):
    res = client.get("/api/reports/export/expenses", headers=auth_headers)
    assert res.status_code == 200
    assert "text/csv" in res.headers.get("content-type", "")
    content = res.text
    assert "Expense ID,Property,Title,Category,Amount (INR)" in content


def test_expense_receipt_upload(client, auth_headers):
    # Create an expense
    create_res = client.post(
        "/api/expenses",
        json={
            "title": "Wi-Fi Receipt Test",
            "category": "Wi-Fi & Internet",
            "amount": 999.0,
            "expense_date": date.today().isoformat(),
            "payment_mode": "UPI",
        },
        headers=auth_headers,
    )
    assert create_res.status_code == 201
    exp_id = create_res.json()["id"]

    # Upload mock receipt
    fake_file = io.BytesIO(b"%PDF-1.4 Mock PDF receipt file content")
    upload_res = client.post(
        f"/api/expenses/{exp_id}/receipt",
        files={"file": ("wifi_bill.pdf", fake_file, "application/pdf")},
        headers=auth_headers,
    )
    assert upload_res.status_code == 200
    exp_updated = upload_res.json()
    assert exp_updated["receipt_document"] is not None
    assert exp_updated["receipt_document"].endswith(".pdf")
