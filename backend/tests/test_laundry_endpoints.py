"""
Tests for Milestone 28: Smart Laundry, Linen Exchange & Valet Concierge Desk
Verifies batch order intake, monthly wash quota deductions, over-quota billings,
linen hygiene cycles, resident portal valet pickup requests, and CSV exports.
"""

from datetime import datetime, date, timezone
import pytest
from starlette.testclient import TestClient

from app.models.customer import Customer
from app.models.pg import PG
from app.models.user import User
from app.models.laundry import LaundryOrder, LinenExchange, LaundryQuota


@pytest.fixture
def laundry_setup(client: TestClient, db_session, auth_headers):
    # 1. Create PG
    pg_res = client.post(
        "/api/pgs",
        json={
            "name": "Sapphire Suites PG",
            "city": "Bengaluru",
            "address": "45 Richmond Road, Bengaluru",
            "contact_number": "9876543210",
            "status": "active",
        },
        headers=auth_headers,
    )
    assert pg_res.status_code == 201
    pg_id = pg_res.json()["id"]

    # 2. Create Resident Customer
    cust_res = client.post(
        "/api/customers",
        json={
            "pg_id": pg_id,
            "name": "Manish Verma",
            "phone": "9911223344",
            "room_no": "105",
            "bed_no": "Bed-A",
            "joining_date": str(date.today()),
            "monthly_rent": 10500.0,
            "security_deposit": 15000.0,
        },
        headers=auth_headers,
    )
    assert cust_res.status_code == 201
    customer_id = cust_res.json()["id"]

    # 3. Tenant Login
    t_login = client.post(
        "/api/tenant/login",
        json={"phone": "9911223344", "pin": "3344"},
    )
    assert t_login.status_code == 200
    tenant_token = t_login.json()["access_token"]
    tenant_headers = {"Authorization": f"Bearer {tenant_token}"}

    return {
        "pg_id": pg_id,
        "customer_id": customer_id,
        "tenant_headers": tenant_headers,
    }


def test_laundry_stats(client: TestClient, laundry_setup, auth_headers):
    pg_id = laundry_setup["pg_id"]

    res = client.get(f"/api/laundry/stats?pg_id={pg_id}", headers=auth_headers)
    assert res.status_code == 200
    data = res.json()
    assert "active_orders" in data
    assert "in_wash_cycle" in data
    assert "ready_for_pickup" in data
    assert "delivered_today" in data
    assert "linen_exchanges_due" in data
    assert "total_billed_amount" in data


def test_laundry_order_crud_and_quota_deduction(client: TestClient, laundry_setup, auth_headers):
    pg_id = laundry_setup["pg_id"]
    customer_id = laundry_setup["customer_id"]

    # Initial quota check
    q_res = client.get(f"/api/laundry/quotas?pg_id={pg_id}", headers=auth_headers)
    assert q_res.status_code == 200

    # Create Order (4.0 kg -> within 15.0 kg allowance)
    create_payload = {
        "pg_id": pg_id,
        "customer_id": customer_id,
        "service_type": "Wash & Iron",
        "bag_tag_code": "BAG-MV105",
        "shirt_count": 4,
        "pant_count": 3,
        "innerwear_count": 4,
        "towel_count": 1,
        "total_pieces": 12,
        "total_weight_kg": 4.0,
        "express_service": False,
        "rate_per_kg": 50.0,
        "extra_charges": 0.0,
        "notes": "Work shirts, light perfume wash.",
    }
    res = client.post("/api/laundry/orders", json=create_payload, headers=auth_headers)
    assert res.status_code == 201
    order = res.json()
    assert order["id"] is not None
    assert order["order_number"].startswith("LND-")
    assert order["bag_tag_code"] == "BAG-MV105"
    assert order["total_pieces"] == 12
    assert order["total_weight_kg"] == 4.0
    assert order["quota_free_applied_kg"] == 4.0
    assert order["billable_weight_kg"] == 0.0
    assert order["total_amount"] == 0.0
    assert order["payment_status"] == "Included in Rent"
    order_id = order["id"]

    # Get Single Order
    get_res = client.get(f"/api/laundry/orders/{order_id}", headers=auth_headers)
    assert get_res.status_code == 200
    assert get_res.json()["bag_tag_code"] == "BAG-MV105"

    # Update Order
    update_res = client.put(
        f"/api/laundry/orders/{order_id}",
        json={"notes": "Updated: extra starch on collar"},
        headers=auth_headers,
    )
    assert update_res.status_code == 200
    assert "extra starch" in update_res.json()["notes"]


def test_laundry_over_quota_billing(client: TestClient, laundry_setup, auth_headers):
    pg_id = laundry_setup["pg_id"]
    customer_id = laundry_setup["customer_id"]

    # Order that exceeds remaining quota: 18.0 kg total (15kg free, 3kg billable @ 50/kg = 150 + 100 express = 250)
    create_payload = {
        "pg_id": pg_id,
        "customer_id": customer_id,
        "service_type": "Wash & Iron",
        "bag_tag_code": "BAG-EXCESS-01",
        "total_pieces": 25,
        "total_weight_kg": 18.0,
        "express_service": True,
        "rate_per_kg": 50.0,
        "extra_charges": 100.0,
        "notes": "Large laundry bag with winter jackets.",
    }
    res = client.post("/api/laundry/orders", json=create_payload, headers=auth_headers)
    assert res.status_code == 201
    order = res.json()
    assert order["billable_weight_kg"] > 0
    assert order["total_amount"] > 0
    assert order["payment_status"] == "Pending Settlement"


def test_laundry_status_transitions(client: TestClient, laundry_setup, auth_headers):
    pg_id = laundry_setup["pg_id"]
    customer_id = laundry_setup["customer_id"]

    # Create Order
    create_payload = {
        "pg_id": pg_id,
        "customer_id": customer_id,
        "service_type": "Wash & Fold",
        "bag_tag_code": "BAG-STATUS-01",
        "total_pieces": 6,
        "total_weight_kg": 2.5,
    }
    order = client.post("/api/laundry/orders", json=create_payload, headers=auth_headers).json()
    order_id = order["id"]

    # Transition to "In Washing Machine"
    s1 = client.post(
        f"/api/laundry/orders/{order_id}/status",
        json={"status": "In Washing Machine", "notes": "Loaded in Commercial Washer #3"},
        headers=auth_headers,
    )
    assert s1.status_code == 200
    assert s1.json()["status"] == "In Washing Machine"

    # Transition to "Ready for Pickup"
    s2 = client.post(
        f"/api/laundry/orders/{order_id}/status",
        json={"status": "Ready for Pickup", "notes": "Folded and packed in green bag"},
        headers=auth_headers,
    )
    assert s2.status_code == 200
    assert s2.json()["status"] == "Ready for Pickup"

    # Transition to "Delivered / Returned"
    s3 = client.post(
        f"/api/laundry/orders/{order_id}/status",
        json={"status": "Delivered / Returned", "notes": "Handed over to resident at reception"},
        headers=auth_headers,
    )
    assert s3.status_code == 200
    assert s3.json()["status"] == "Delivered / Returned"
    assert s3.json()["actual_delivered_at"] is not None


def test_laundry_bill_to_ledger(client: TestClient, laundry_setup, auth_headers):
    pg_id = laundry_setup["pg_id"]
    customer_id = laundry_setup["customer_id"]

    # Create order with extra charges
    order = client.post(
        "/api/laundry/orders",
        json={
            "pg_id": pg_id,
            "customer_id": customer_id,
            "service_type": "Premium Dry Clean",
            "total_pieces": 2,
            "total_weight_kg": 1.5,
            "extra_charges": 350.0,
        },
        headers=auth_headers,
    ).json()
    order_id = order["id"]
    assert order["total_amount"] >= 350.0

    # Bill to ledger
    bill_res = client.post(
        f"/api/laundry/orders/{order_id}/bill-to-ledger",
        json={"payment_mode": "UPI", "notes": "Dry clean charges settled via GPay"},
        headers=auth_headers,
    )
    assert bill_res.status_code == 200
    assert bill_res.json()["status"] == "success"
    assert bill_res.json()["payment_status"] == "Paid / Ledger Billed"
    assert bill_res.json()["payment_id"] is not None


def test_linen_exchange_lifecycle(client: TestClient, laundry_setup, auth_headers):
    pg_id = laundry_setup["pg_id"]
    customer_id = laundry_setup["customer_id"]

    # Create Linen Exchange Schedule
    payload = {
        "pg_id": pg_id,
        "customer_id": customer_id,
        "room_number": "105",
        "bed_number": "Bed-A",
        "cycle_date": str(date.today()),
        "items_issued": "Complete Linen Kit",
        "status": "Due",
        "staff_handler": "Lakshmi Housekeeper",
        "notes": "Routine weekly hygiene exchange",
    }
    create_res = client.post("/api/laundry/linen", json=payload, headers=auth_headers)
    assert create_res.status_code == 201
    linen = create_res.json()
    linen_id = linen["id"]
    assert linen["items_issued"] == "Complete Linen Kit"

    # List Linen Exchanges
    list_res = client.get(f"/api/laundry/linen?pg_id={pg_id}", headers=auth_headers)
    assert list_res.status_code == 200
    assert any(item["id"] == linen_id for item in list_res.json())

    # Update status to "Issued / Replaced" with rating
    up_res = client.put(
        f"/api/laundry/linen/{linen_id}/status",
        json={"status": "Issued / Replaced", "cleanliness_rating": 5},
        headers=auth_headers,
    )
    assert up_res.status_code == 200
    assert up_res.json()["status"] == "Issued / Replaced"
    assert up_res.json()["cleanliness_rating"] == 5


def test_tenant_laundry_portal_workflow(client: TestClient, laundry_setup):
    tenant_headers = laundry_setup["tenant_headers"]

    # 1. Resident requests valet pickup
    pickup_payload = {
        "service_type": "Wash & Iron",
        "estimated_pieces": 8,
        "estimated_weight_kg": 3.0,
        "express_service": False,
        "pickup_slot": "Morning (09:00 - 11:00 AM)",
        "special_instructions": "Please leave bag outside room 105 door",
    }
    pickup_res = client.post(
        "/api/tenant/laundry/request-pickup",
        json=pickup_payload,
        headers=tenant_headers,
    )
    assert pickup_res.status_code == 201
    pickup_data = pickup_res.json()
    assert pickup_data["status"] == "success"
    order_id = pickup_data["order_id"]

    # 2. Resident views their orders
    orders_res = client.get("/api/tenant/laundry/my-orders", headers=tenant_headers)
    assert orders_res.status_code == 200
    assert any(o["id"] == order_id for o in orders_res.json())

    # 3. Resident views quota
    quota_res = client.get("/api/tenant/laundry/quota", headers=tenant_headers)
    assert quota_res.status_code == 200
    q = quota_res.json()
    assert "allocated_kg" in q
    assert "remaining_kg" in q

    # 4. Resident views linen schedule
    linen_res = client.get("/api/tenant/laundry/linen-schedule", headers=tenant_headers)
    assert linen_res.status_code == 200

    # 5. Resident rates laundry order
    feedback_payload = {
        "rating": 5,
        "feedback_notes": "Great wash quality, neatly ironed!",
    }
    fb_res = client.post(
        f"/api/tenant/laundry/{order_id}/feedback",
        json=feedback_payload,
        headers=tenant_headers,
    )
    assert fb_res.status_code == 200
    assert fb_res.json()["rating"] == 5


def test_laundry_csv_export_and_delete(client: TestClient, laundry_setup, auth_headers):
    pg_id = laundry_setup["pg_id"]
    customer_id = laundry_setup["customer_id"]

    # Create temporary order and linen
    order = client.post(
        "/api/laundry/orders",
        json={
            "pg_id": pg_id,
            "customer_id": customer_id,
            "service_type": "Wash & Fold",
            "total_pieces": 5,
            "total_weight_kg": 2.0,
        },
        headers=auth_headers,
    ).json()
    order_id = order["id"]

    linen = client.post(
        "/api/laundry/linen",
        json={
            "pg_id": pg_id,
            "customer_id": customer_id,
            "items_issued": "Standard Bedsheet & Pillow Cover",
        },
        headers=auth_headers,
    ).json()
    linen_id = linen["id"]

    # Export Orders CSV
    csv_orders = client.get(f"/api/laundry/export?export_type=orders&pg_id={pg_id}", headers=auth_headers)
    assert csv_orders.status_code == 200
    assert "text/csv" in csv_orders.headers["content-type"]
    assert "Order ID,Order Number" in csv_orders.text

    # Export Linen CSV
    csv_linen = client.get(f"/api/laundry/export?export_type=linen&pg_id={pg_id}", headers=auth_headers)
    assert csv_linen.status_code == 200
    assert "text/csv" in csv_linen.headers["content-type"]
    assert "ID,PG Name,Resident Name" in csv_linen.text

    # Delete Order
    del_order = client.delete(f"/api/laundry/orders/{order_id}", headers=auth_headers)
    assert del_order.status_code == 200

    # Delete Linen
    del_linen = client.delete(f"/api/laundry/linen/{linen_id}", headers=auth_headers)
    assert del_linen.status_code == 200
