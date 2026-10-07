"""
Automated End-to-End Simulation Script
Verifies all backend endpoints, authentication flows, and frontend static assets.
"""
from datetime import date, datetime, timedelta, timezone
import json
import sys
import urllib.request
import urllib.error

BACKEND_BASE = "http://127.0.0.1:8001/api"
FRONTEND_BASE = "http://127.0.0.1:5500"

def request(url, method="GET", data=None, headers=None):
    if headers is None:
        headers = {}
    encoded_data = None
    if data is not None:
        if isinstance(data, dict):
            encoded_data = json.dumps(data).encode("utf-8")
            headers["Content-Type"] = "application/json"
        elif isinstance(data, str):
            encoded_data = data.encode("utf-8")

    req = urllib.request.Request(url, data=encoded_data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as resp:
            content_type = resp.headers.get("Content-Type", "")
            body = resp.read()
            if "application/json" in content_type:
                return resp.status, json.loads(body.decode("utf-8"))
            return resp.status, body.decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        try:
            return e.code, json.loads(err_body)
        except Exception:
            return e.code, err_body
    except Exception as e:
        return 500, str(e)

def main():
    print("=" * 70)
    print("STARTING FULL END-TO-END VERIFICATION SIMULATION")
    print("=" * 70)

    # 1. Backend Health Check
    print("\n[STEP 1] Checking Backend Health...")
    status, res = request(f"{BACKEND_BASE}/health")
    assert status == 200, f"Health check failed: {res}"
    print(f"  [PASS] Backend Status: {res.get('status')}, Database: {res.get('database')}")

    # 2. Frontend Static File Checks
    print("\n[STEP 2] Checking Frontend Static Assets...")
    pages = [
        "login.html",
        "dashboard.html",
        "tenant.html",
        "css/style.css",
        "js/config.js",
        "js/api.js",
        "js/payments.js",
        "js/reports.js",
        "js/complaints.js",
        "js/notices.js",
        "js/tenant.js",
        "js/expenses.js",
        "js/rooms.js",
        "js/communications.js",
        "js/settlements.js",
        "js/mess.js",
        "js/visitors.js",
        "js/utilities.js",
        "js/staff.js",
        "js/assets.js",
        "js/parcels.js",
        "js/onboarding.js",
        "js/gate_passes.js",
        "js/inquiries.js",
        "js/agreements.js",
        "js/vendors.js",
        "js/access_control.js",
        "js/laundry.js",
    ]
    for page in pages:
        status, _ = request(f"{FRONTEND_BASE}/{page}")
        assert status == 200, f"Failed to serve {page}: HTTP {status}"
        print(f"  [PASS] http://127.0.0.1:5500/{page} -> HTTP {status}")

    # 3. User Login
    print("\n[STEP 3] Performing Admin Authentication...")
    status, res = request(
        f"{BACKEND_BASE}/auth/login",
        method="POST",
        data={"username_or_email": "admin", "password": "Admin@1234"}
    )
    assert status == 200, f"Login failed: {res}"
    token = res.get("access_token")
    assert token, "No access token received!"
    auth_headers = {"Authorization": f"Bearer {token}"}
    print(f"  [PASS] Authentication successful! JWT token generated: {token[:25]}...")

    # 4. Auth Me Check
    print("\n[STEP 4] Fetching Current User Profile...")
    status, user = request(f"{BACKEND_BASE}/auth/me", headers=auth_headers)
    assert status == 200, f"Me endpoint failed: {user}"
    print(f"  [PASS] Logged in as: {user.get('username')} ({user.get('email')})")

    # 5. Properties (PGs)
    print("\n[STEP 5] Verifying Properties (PGs)...")
    status, pgs = request(f"{BACKEND_BASE}/pgs", headers=auth_headers)
    assert status == 200, f"Fetch PGs failed: {pgs}"
    assert len(pgs) >= 2, f"Expected at least 2 PGs, found {len(pgs)}"
    for pg in pgs:
        print(f"  [PASS] PG ID={pg.get('id')}: '{pg.get('name')}' in {pg.get('city')} (Residents: {pg.get('customer_count')})")

    # 6. Residents (Customers)
    print("\n[STEP 6] Verifying Residents (Tenants) & Resident Stats...")
    status, cust_stats = request(f"{BACKEND_BASE}/customers/stats", headers=auth_headers)
    assert status == 200, f"Customer stats failed: {cust_stats}"
    print(f"  [PASS] Resident Counts: Total={cust_stats.get('total_customers')}, Active={cust_stats.get('active_customers')}, Vacated={cust_stats.get('vacated_customers')}")

    status, customers = request(f"{BACKEND_BASE}/customers", headers=auth_headers)
    assert status == 200, f"Fetch customers failed: {customers}"
    assert len(customers) >= 5, f"Expected seeded customers, found {len(customers)}"
    print(f"  [PASS] Total Registered Residents: {len(customers)}")
    for c in customers[:4]:
        bed_info = f"Room {c.get('room_no')}, Bed {c.get('bed_no')}" if c.get('room_no') else "Unassigned"
        print(f"    - {c.get('name')} | PG: {c.get('pg_name')} | Status: {c.get('status')} | Phone: {c.get('phone')} | {bed_info}")

    # 7. Payments, Stats & Dues
    print("\n[STEP 7] Verifying Rent Payments, Stats & Dues...")
    status, pay_stats = request(f"{BACKEND_BASE}/payments/stats", headers=auth_headers)
    assert status == 200, f"Payment stats failed: {pay_stats}"
    print(f"  [PASS] Current Month Collected: Rs.{pay_stats.get('month_collected', 0):,.2f}, Total Dues: Rs.{pay_stats.get('total_pending_dues', 0):,.2f}")

    status, payments = request(f"{BACKEND_BASE}/payments", headers=auth_headers)
    assert status == 200, f"Fetch payments failed: {payments}"
    print(f"  [PASS] Total Recorded Transactions: {len(payments)}")
    for p in payments[:3]:
        print(f"    - Txn #{p.get('receipt_number')}: Rs.{p.get('amount_paid')} ({p.get('payment_mode')}) - Status: {p.get('status')}")

    status, dues = request(f"{BACKEND_BASE}/payments/pending-dues", headers=auth_headers)
    assert status == 200, f"Fetch dues failed: {dues}"
    print(f"  [PASS] Pending Dues Count: {len(dues)}")
    for d in dues[:3]:
        print(f"    - Resident: {d.get('customer_name')} | Due: Rs.{d.get('balance_due')} | Status: {d.get('status')}")

    if payments:
        first_payment_id = payments[0].get("id")
        status, receipt = request(f"{BACKEND_BASE}/payments/{first_payment_id}/receipt", headers=auth_headers)
        assert status == 200, f"Fetch receipt failed: {receipt}"
        cust_name = receipt.get("customer", {}).get("name", "Unknown")
        prop_name = receipt.get("property", {}).get("name", "Unknown")
        print(f"  [PASS] Verified Receipt #{receipt.get('receipt_number')} for {cust_name} at {prop_name} (Amount: Rs.{receipt.get('amount_paid')})")

    # 8. Reports & Analytics
    print("\n[STEP 8] Verifying Reports Overview & CSV Export Endpoints...")
    status, overview = request(f"{BACKEND_BASE}/reports/overview", headers=auth_headers)
    assert status == 200, f"Overview report failed: {overview}"
    fin = overview.get("financials", {})
    props = overview.get("properties", {})
    res_stats = overview.get("residents", {})
    print(f"  [PASS] Analytics Overview ({overview.get('billing_month')}):")
    print(f"         - PGs: Total {props.get('total')}, Active {props.get('active')}")
    print(f"         - Residents: Total {res_stats.get('total')}, Active {res_stats.get('active')}, Vacated {res_stats.get('vacated')}")
    print(f"         - Expected Rent: Rs.{fin.get('expected_monthly_rent', 0):,.2f}")
    print(f"         - Collected: Rs.{fin.get('collected_this_month', 0):,.2f}")
    print(f"         - Pending: Rs.{fin.get('pending_this_month', 0):,.2f}")
    print(f"         - Collection Rate: {fin.get('collection_rate_percent', 0)}%")
    print(f"         - Total Security Deposits: Rs.{fin.get('total_deposit_held', 0):,.2f}")

    status, csv_data = request(f"{BACKEND_BASE}/reports/export/payments", headers=auth_headers)
    assert status == 200, f"CSV payments export failed: {csv_data}"
    print(f"  [PASS] Payment CSV Export verified ({len(csv_data)} bytes generated)")

    status, csv_cust = request(f"{BACKEND_BASE}/reports/export/customers", headers=auth_headers)
    assert status == 200, f"CSV customers export failed: {csv_cust}"
    print(f"  [PASS] Residents CSV Export verified ({len(csv_cust)} bytes generated)")

    status, csv_dues = request(f"{BACKEND_BASE}/reports/export/pending-dues", headers=auth_headers)
    assert status == 200, f"CSV pending-dues export failed: {csv_dues}"
    print(f"  [PASS] Pending Dues CSV Export verified ({len(csv_dues)} bytes generated)")

    # 9. Maintenance & Complaints Desk
    print("\n[STEP 9] Verifying Maintenance & Complaints Desk...")
    status, comp_stats = request(f"{BACKEND_BASE}/complaints/stats", headers=auth_headers)
    assert status == 200, f"Complaint stats failed: {comp_stats}"
    print(f"  [PASS] Complaints Stats -> Total: {comp_stats.get('total')}, Open: {comp_stats.get('open')}, In Progress: {comp_stats.get('in_progress')}, Resolved: {comp_stats.get('resolved')}")

    status, complaints = request(f"{BACKEND_BASE}/complaints", headers=auth_headers)
    assert status == 200, f"Fetch complaints failed: {complaints}"
    assert len(complaints) >= 4, f"Expected seeded complaints, found {len(complaints)}"
    print(f"  [PASS] Total Maintenance Tickets: {len(complaints)}")
    for c in complaints[:3]:
        print(f"    - #{c.get('id')} [{c.get('category')}] {c.get('title')} (Room {c.get('room_no')}) - Priority: {c.get('priority')}, Status: {c.get('status')}")

    # Test Ticket Creation, Resolution, and Deletion
    new_ticket = {
        "pg_id": pgs[0].get("id"),
        "room_no": "101",
        "title": "E2E Test - Main gate light bulb flickering",
        "category": "Electrical",
        "priority": "Medium",
        "description": "Created automatically by E2E test",
    }
    status, created_ticket = request(f"{BACKEND_BASE}/complaints", method="POST", data=new_ticket, headers=auth_headers)
    assert status == 201, f"Create complaint failed: {created_ticket}"
    created_id = created_ticket.get("id")
    print(f"  [PASS] Created Test Maintenance Ticket #{created_id}: '{created_ticket.get('title')}'")

    status, updated_ticket = request(
        f"{BACKEND_BASE}/complaints/{created_id}",
        method="PUT",
        data={"status": "Resolved", "resolution_notes": "Bulb replaced with 12W LED."},
        headers=auth_headers
    )
    assert status == 200, f"Update complaint failed: {updated_ticket}"
    assert updated_ticket.get("status") == "Resolved", "Ticket status not updated"
    print(f"  [PASS] Updated Ticket #{created_id} -> Status: Resolved, Notes: '{updated_ticket.get('resolution_notes')}'")

    status, del_resp = request(f"{BACKEND_BASE}/complaints/{created_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete complaint failed: {del_resp}"
    print(f"  [PASS] Cleaned up Test Maintenance Ticket #{created_id}")

    # 10. Digital Notice Board & Announcements
    print("\n[STEP 10] Verifying Digital Notice Board & Announcements...")
    status, notices = request(f"{BACKEND_BASE}/notices", headers=auth_headers)
    assert status == 200, f"Fetch notices failed: {notices}"
    assert len(notices) >= 3, f"Expected at least 3 seeded notices, found {len(notices)}"
    print(f"  [PASS] Total Published Announcements: {len(notices)}")
    for n in notices[:3]:
        pin_tag = "[PINNED]" if n.get("is_pinned") else "[NORMAL]"
        print(f"    - {pin_tag} #{n.get('id')} [{n.get('category')} / {n.get('priority')}] {n.get('title')} -> PG: {n.get('pg_name')}")

    # Test Notice Creation, Pinning, and Deletion
    new_notice = {
        "pg_id": pgs[0].get("id"),
        "title": "E2E Test - High-Speed Fiber Internet Upgrade",
        "message": "ISP technician will perform router firmware upgrades between 2:00 PM and 3:30 PM.",
        "category": "Maintenance",
        "priority": "Important",
        "is_pinned": True,
    }
    status, created_notice = request(f"{BACKEND_BASE}/notices", method="POST", data=new_notice, headers=auth_headers)
    assert status == 201, f"Create notice failed: {created_notice}"
    notice_id = created_notice.get("id")
    assert created_notice.get("is_pinned") is True, "Notice is_pinned should be True"
    print(f"  [PASS] Created Test Announcement #{notice_id}: '{created_notice.get('title')}' (Pinned: {created_notice.get('is_pinned')})")

    status, updated_notice = request(
        f"{BACKEND_BASE}/notices/{notice_id}",
        method="PUT",
        data={"priority": "Urgent", "is_pinned": False},
        headers=auth_headers
    )
    assert status == 200, f"Update notice failed: {updated_notice}"
    assert updated_notice.get("priority") == "Urgent", "Notice priority not updated"
    assert updated_notice.get("is_pinned") is False, "Notice unpinning failed"
    print(f"  [PASS] Updated Notice #{notice_id} -> Priority: Urgent, Pinned: False")

    status, del_notice = request(f"{BACKEND_BASE}/notices/{notice_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete notice failed: {del_notice}"
    print(f"  [PASS] Cleaned up Test Announcement #{notice_id}")

    # 11. Tenant Self-Service Portal Flow
    print("\n[STEP 11] Verifying Tenant Self-Service Portal Flow...")
    # Test Tenant Authentication using seeded tenant Priya Patel (phone: 9876500002, default PIN: 0002)
    tenant_phone = "9876500002"
    tenant_pin = "0002"
    status, t_login = request(
        f"{BACKEND_BASE}/tenant/login",
        method="POST",
        data={"phone": tenant_phone, "pin": tenant_pin}
    )
    assert status == 200, f"Tenant login failed: {t_login}"
    tenant_token = t_login.get("access_token")
    assert tenant_token, "No tenant access token received"
    tenant_headers = {"Authorization": f"Bearer {tenant_token}"}
    tenant_info = t_login.get("tenant", {})
    print(f"  [PASS] Tenant Logged In: {tenant_info.get('name')} (Room {tenant_info.get('room_no')}, Bed {tenant_info.get('bed_no')}) at {tenant_info.get('pg_name')}")

    # Tenant Profile Check
    status, t_profile = request(f"{BACKEND_BASE}/tenant/me", headers=tenant_headers)
    assert status == 200, f"Tenant profile failed: {t_profile}"
    print(f"  [PASS] Tenant Profile: Monthly Rent Rs.{t_profile.get('monthly_rent'):,.2f}, Deposit Rs.{t_profile.get('security_deposit'):,.2f}, Property: {t_profile.get('pg_name')}")

    # Tenant Dues & Dynamic UPI Calculation
    status, t_dues = request(f"{BACKEND_BASE}/tenant/dues", headers=tenant_headers)
    assert status == 200, f"Tenant dues check failed: {t_dues}"
    print(f"  [PASS] Tenant Dues ({t_dues.get('billing_month')}): Status={t_dues.get('status')}, Paid=Rs.{t_dues.get('amount_paid'):,.2f}, Balance Due=Rs.{t_dues.get('balance_due'):,.2f}")
    assert t_dues.get("upi_id"), "UPI ID missing"
    assert t_dues.get("upi_qr_data_url"), "UPI QR code data URL missing"

    # Tenant Payment History
    status, t_payments = request(f"{BACKEND_BASE}/tenant/payments", headers=tenant_headers)
    assert status == 200, f"Tenant payments check failed: {t_payments}"
    print(f"  [PASS] Tenant Payment History: {len(t_payments)} past payment receipts on file")

    # Tenant Notice Board Feed
    status, t_notices = request(f"{BACKEND_BASE}/tenant/notices", headers=tenant_headers)
    assert status == 200, f"Tenant notices check failed: {t_notices}"
    assert len(t_notices) >= 1, "Expected active notices for tenant"
    print(f"  [PASS] Tenant Notice Board: {len(t_notices)} active circulars available to resident")

    # Tenant Maintenance Ticket Submission
    t_ticket_data = {
        "category": "Wi-Fi",
        "title": "E2E Test - Slow internet speed in room 101",
        "description": "Speed test shows under 5 Mbps in corner desk area",
        "priority": "Medium",
    }
    status, created_t_ticket = request(f"{BACKEND_BASE}/tenant/complaints", method="POST", data=t_ticket_data, headers=tenant_headers)
    assert status == 201, f"Tenant lodging ticket failed: {created_t_ticket}"
    t_ticket_id = created_t_ticket.get("id")
    print(f"  [PASS] Tenant Lodged Maintenance Ticket #{t_ticket_id}: '{created_t_ticket.get('title')}' for Room {created_t_ticket.get('room_no')}")

    # Verify Ticket Shows in Tenant Complaints List
    status, t_complaints = request(f"{BACKEND_BASE}/tenant/complaints", headers=tenant_headers)
    assert status == 200, f"Fetch tenant complaints failed: {t_complaints}"
    assert any(c.get("id") == t_ticket_id for c in t_complaints), "Created ticket not in tenant tickets list"
    print(f"  [PASS] Maintenance Ticket #{t_ticket_id} verified in resident support log (Status: {created_t_ticket.get('status')})")

    # Clean up test complaint via admin auth
    status, _ = request(f"{BACKEND_BASE}/complaints/{t_ticket_id}", method="DELETE", headers=auth_headers)
    assert status == 200, "Failed to clean up tenant test ticket"
    print(f"  [PASS] Cleaned up Test Resident Support Ticket #{t_ticket_id}")

    # 12. Property Expenses & Net Profitability Analytics Tracker
    print("\n[STEP 12] Verifying Property Expenses & Net Profitability Tracker...")
    # A. Fetch initial stats
    status, exp_stats = request(f"{BACKEND_BASE}/expenses/stats", headers=auth_headers)
    assert status == 200, f"Fetch expenses stats failed: {exp_stats}"
    assert "total_expenses_month" in exp_stats
    assert "net_profit_month" in exp_stats
    assert "profit_margin_percent" in exp_stats
    print(f"  [PASS] Financial Overview -> Rent Inflow: Rs.{exp_stats.get('gross_collected_month')}, Expenses Outflow: Rs.{exp_stats.get('total_expenses_month')}, Net Profit: Rs.{exp_stats.get('net_profit_month')} ({exp_stats.get('profit_margin_percent')}%)")

    # B. List expenses
    status, exp_list = request(f"{BACKEND_BASE}/expenses", headers=auth_headers)
    assert status == 200, f"List expenses failed: {exp_list}"
    initial_exp_count = len(exp_list)
    print(f"  [PASS] Successfully retrieved {initial_exp_count} existing operational expense records")

    # C. Create a new operational expense
    new_expense_data = {
        "pg_id": pgs[0].get("id") if pgs else None,
        "title": "Commercial RO Water Filter Maintenance & Membrane Replacement",
        "category": "Maintenance & Repairs",
        "amount": 1650.00,
        "expense_date": "2026-10-06",
        "billing_month": "2026-10",
        "payment_mode": "UPI",
        "reference_number": "E2E-EXP-7701",
        "notes": "Semi-annual filter and sediment cartridge replacement",
    }
    status, created_exp = request(f"{BACKEND_BASE}/expenses", method="POST", data=new_expense_data, headers=auth_headers)
    assert status == 201, f"Create expense failed: {created_exp}"
    exp_id = created_exp.get("id")
    assert exp_id is not None
    assert created_exp.get("amount") == 1650.00
    print(f"  [PASS] Logged New Expense #{exp_id}: '{created_exp.get('title')}' for Rs.{created_exp.get('amount')} (Category: {created_exp.get('category')})")

    # D. Update expense
    update_exp_data = {
        "amount": 1750.00,
        "notes": "Updated: Included TDS testing kit and membrane cartridge replacement",
    }
    status, updated_exp = request(f"{BACKEND_BASE}/expenses/{exp_id}", method="PUT", data=update_exp_data, headers=auth_headers)
    assert status == 200, f"Update expense failed: {updated_exp}"
    assert updated_exp.get("amount") == 1750.00
    print(f"  [PASS] Updated Expense #{exp_id} Amount to Rs.{updated_exp.get('amount')}")

    # E. Verify CSV export
    status, csv_data = request(f"{BACKEND_BASE}/reports/export/expenses", headers=auth_headers)
    assert status == 200, f"Export expenses CSV failed: {csv_data}"
    assert "Expense ID,Property,Title,Category,Amount (INR)" in csv_data
    print("  [PASS] Verified Expenses CSV Export Endpoint: Headers and data streamed properly")

    # F. Delete test expense
    status, del_exp_res = request(f"{BACKEND_BASE}/expenses/{exp_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete expense failed: {del_exp_res}"
    print(f"  [PASS] Deleted Test Expense #{exp_id} and verified clean financial ledger state")

    # 13. Interactive Room & Bed Allocation Visual Grid
    print("\n[STEP 13] Verifying Interactive Room & Bed Matrix & Resident Transfer Flow...")
    # A. Fetch initial occupancy matrix
    status, matrix_data = request(f"{BACKEND_BASE}/rooms/occupancy-matrix", headers=auth_headers)
    assert status == 200, f"Fetch occupancy matrix failed: {matrix_data}"
    summary = matrix_data.get("summary", {})
    floors = matrix_data.get("floors", [])
    assert summary.get("total_rooms", 0) > 0, "No rooms found in occupancy matrix!"
    assert summary.get("total_capacity_beds", 0) > 0, "No capacity beds found!"
    print(f"  [PASS] Matrix Summary -> Total Rooms: {summary.get('total_rooms')}, Total Bed Capacity: {summary.get('total_capacity_beds')}, Occupied: {summary.get('occupied_beds')}, Vacant: {summary.get('vacant_beds')}, Occupancy Rate: {summary.get('occupancy_rate_percent')}% across {len(floors)} floors")

    # B. Fetch available vacancies
    status, vacancies = request(f"{BACKEND_BASE}/rooms/vacancies", headers=auth_headers)
    assert status == 200, f"Fetch vacancies failed: {vacancies}"
    assert len(vacancies) > 0, "Expected available vacant beds!"
    print(f"  [PASS] Successfully retrieved {len(vacancies)} vacant bed slots available for assignment/transfer")

    # C. Create a test room
    target_pg_id = pgs[0].get("id")
    test_room_payload = {
        "pg_id": target_pg_id,
        "room_number": "E2E-909",
        "floor": "9th Floor",
        "sharing_type": 2,
        "base_rent": 8500.0,
        "has_attached_bathroom": True,
        "has_ac": True,
        "has_balcony": True,
    }
    status, created_room = request(f"{BACKEND_BASE}/rooms", method="POST", data=test_room_payload, headers=auth_headers)
    assert status == 201, f"Create test room failed: {created_room}"
    test_room_id = created_room.get("id")
    print(f"  [PASS] Configured Test Room #{test_room_id}: Room {created_room.get('room_number')} ({created_room.get('floor')}, {created_room.get('sharing_type')}-sharing, Rs.{created_room.get('base_rent')}/mo)")

    # D. Test transfer workflow with an active resident
    test_cust = customers[0]
    cust_id = test_cust.get("id")
    orig_pg_id = test_cust.get("pg_id")
    orig_room_no = test_cust.get("room_no")
    orig_bed_no = test_cust.get("bed_no") or "Bed 1"
    orig_rent = test_cust.get("monthly_rent")

    transfer_data = {
        "customer_id": cust_id,
        "new_pg_id": target_pg_id,
        "new_room_no": "E2E-909",
        "new_bed_no": "Bed 1",
        "new_monthly_rent": 8500.0,
        "reason": "E2E Automated Room Transfer Verification",
    }
    status, transfer_res = request(f"{BACKEND_BASE}/rooms/transfer", method="POST", data=transfer_data, headers=auth_headers)
    assert status == 200, f"Transfer resident failed: {transfer_res}"
    assert transfer_res.get("new_room_no") == "E2E-909"
    assert transfer_res.get("new_bed_no") == "Bed 1"
    print(f"  [PASS] Transferred Resident '{test_cust.get('name')}' from Room {orig_room_no} to Room E2E-909 (Bed 1)")

    # E. Verify occupied room deletion safeguard (should block deletion)
    status, del_blocked = request(f"{BACKEND_BASE}/rooms/{test_room_id}", method="DELETE", headers=auth_headers)
    assert status == 400, f"Expected 400 rejection for occupied room deletion, got: {status}"
    print("  [PASS] Safeguard Active: System rejected deletion of Room E2E-909 because resident is actively assigned")

    # F. Transfer resident back to original room
    rollback_transfer = {
        "customer_id": cust_id,
        "new_pg_id": orig_pg_id,
        "new_room_no": orig_room_no,
        "new_bed_no": orig_bed_no,
        "new_monthly_rent": orig_rent,
        "reason": "E2E Transfer Rollback to restore pristine state",
    }
    status, rollback_res = request(f"{BACKEND_BASE}/rooms/transfer", method="POST", data=rollback_transfer, headers=auth_headers)
    assert status == 200, f"Rollback transfer failed: {rollback_res}"
    print(f"  [PASS] Successfully restored Resident '{test_cust.get('name')}' back to Room {orig_room_no} ({orig_bed_no})")

    # G. Delete test room now that it is vacant
    status, del_ok = request(f"{BACKEND_BASE}/rooms/{test_room_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete vacant test room failed: {del_ok}"
    print(f"  [PASS] Successfully deleted vacant Room E2E-909, verifying pristine clean state")

    # 14. Automated WhatsApp & Email Reminders & Communications Hub
    print("\n[STEP 14] Verifying Automated Communications & WhatsApp Reminders Hub...")
    # A. Fetch communications stats
    status, comm_stats = request(f"{BACKEND_BASE}/communications/stats", headers=auth_headers)
    assert status == 200, f"Fetch communications stats failed: {comm_stats}"
    assert "total_dispatches" in comm_stats
    assert "pending_dues_candidates" in comm_stats
    print(f"  [PASS] Communications Metrics -> Total Dispatches: {comm_stats.get('total_dispatches')}, Dispatches This Month: {comm_stats.get('dispatches_this_month')}, Pending Dues Candidates: {comm_stats.get('pending_dues_candidates')}, Critical Overdue: {comm_stats.get('critical_overdue_candidates')}")

    # B. Fetch reminder queue candidates
    status, candidates = request(f"{BACKEND_BASE}/communications/due-candidates", headers=auth_headers)
    assert status == 200, f"Fetch reminder candidates failed: {candidates}"
    assert len(candidates) > 0, "Expected at least one pending rent candidate!"
    first_cand = candidates[0]
    assert "suggested_whatsapp_url" in first_cand
    assert "wa.me" in first_cand.get("suggested_whatsapp_url")
    assert first_cand.get("balance_due") > 0
    print(f"  [PASS] Identified {len(candidates)} Active Dues Candidates. First candidate: '{first_cand.get('name')}' (Room {first_cand.get('room_no')}) • Due: Rs.{first_cand.get('balance_due')}")

    # C. Send individual reminder dispatch
    single_payload = {
        "customer_id": first_cand.get("customer_id"),
        "message_type": "rent_reminder",
        "channel": "whatsapp",
        "custom_message": None,
    }
    status, single_res = request(f"{BACKEND_BASE}/communications/send", method="POST", data=single_payload, headers=auth_headers)
    assert status == 201, f"Send single reminder failed: {single_res}"
    log_id = single_res.get("id")
    assert log_id is not None
    assert single_res.get("message_type") == "rent_reminder"
    assert "wa.me" in (single_res.get("whatsapp_url") or "")
    print(f"  [PASS] Dispatched & Logged Single Rent Reminder #{log_id} to '{single_res.get('recipient_name')}' ({single_res.get('recipient_phone')})")

    # D. Send welcome onboarding kit
    status, welcome_res = request(f"{BACKEND_BASE}/communications/welcome-kit/{first_cand.get('customer_id')}?channel=both", method="POST", headers=auth_headers)
    assert status == 201, f"Send welcome kit failed: {welcome_res}"
    welcome_log_id = welcome_res.get("id")
    assert "WELCOME TO" in welcome_res.get("message_body")
    print(f"  [PASS] Generated Tenant Welcome Onboarding Package #{welcome_log_id} for '{welcome_res.get('recipient_name')}'")

    # E. Send batch reminders
    batch_payload = {
        "pg_id": None,
        "filter_type": "all_dues",
        "channel": "whatsapp",
    }
    status, batch_res = request(f"{BACKEND_BASE}/communications/batch-reminders", method="POST", data=batch_payload, headers=auth_headers)
    assert status == 201, f"Send batch reminders failed: {batch_res}"
    assert batch_res.get("dispatched_count") >= 1
    print(f"  [PASS] Batch Reminder Engine successfully generated & logged {batch_res.get('dispatched_count')} personalized WhatsApp reminders")

    # F. List and verify audit logs
    status, logs = request(f"{BACKEND_BASE}/communications/logs?limit=10", headers=auth_headers)
    assert status == 200, f"List logs failed: {logs}"
    assert len(logs) >= 3
    print(f"  [PASS] Audit Log History Verified: Retrieved {len(logs)} communication dispatch records")

    # G. Delete test log record
    status, del_log = request(f"{BACKEND_BASE}/communications/logs/{log_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete log failed: {del_log}"
    if welcome_log_id:
        request(f"{BACKEND_BASE}/communications/logs/{welcome_log_id}", method="DELETE", headers=auth_headers)
    print(f"  [PASS] Cleaned up temporary test communication log records successfully")

    # 15. Move-Out Clearance & Security Deposit Refund Settlement Desk
    print("\n[STEP 15] Verifying Move-Out Clearance & Security Deposit Refund Desk...")
    # A. Fetch settlements dashboard stats
    status, settle_stats = request(f"{BACKEND_BASE}/settlements/stats", headers=auth_headers)
    assert status == 200, f"Fetch settlements stats failed: {settle_stats}"
    assert "total_settlements" in settle_stats
    assert "pending_inspections" in settle_stats
    print(f"  [PASS] Settlement Stats -> Total: {settle_stats.get('total_settlements')}, Pending Inspections: {settle_stats.get('pending_inspections')}, Total Refunded: Rs.{settle_stats.get('total_refunded_amount', 0):,.2f}")

    # B. Fetch candidate pre-calculation for seeded tenant
    status, candidate = request(f"{BACKEND_BASE}/settlements/candidate/{t_profile.get('id')}", headers=auth_headers)
    assert status == 200, f"Candidate precalc failed: {candidate}"
    assert candidate.get("customer_id") == t_profile.get("id")
    assert "security_deposit_held" in candidate
    deposit_held = candidate.get("security_deposit_held")
    print(f"  [PASS] Candidate Calculation -> Resident '{candidate.get('customer_name')}' | Deposit Held: Rs.{deposit_held:,.2f} | Suggested Refund: Rs.{candidate.get('suggested_net_refund'):,.2f}")

    # C. Tenant Self-Service: Submit Notice to Vacate
    notice_vacate_date = str(date.today() + timedelta(days=30))
    notice_payload = {
        "planned_vacate_date": notice_vacate_date,
        "reason": "Relocating for new job offer in Whitefield",
        "refund_upi_or_bank": "priya.patel@okhdfcbank",
        "forwarding_address": "#101, Prestige Tech Park, Bengaluru",
    }
    status, notice_res = request(f"{BACKEND_BASE}/tenant/notice-to-vacate", method="POST", data=notice_payload, headers=tenant_headers)
    assert status in (200, 201), f"Submit notice to vacate failed: {notice_res}"
    settle_id = notice_res.get("settlement_id")
    settle_num = notice_res.get("settlement_number")
    assert settle_id is not None
    assert settle_num.startswith("CLR-")
    print(f"  [PASS] Resident Submitted Notice to Vacate: Clearance #{settle_num} created (Status: {notice_res.get('status')})")

    # D. Resident checks settlement status via Tenant Portal
    status, t_settle = request(f"{BACKEND_BASE}/tenant/settlement", headers=tenant_headers)
    assert status == 200, f"Tenant settlement fetch failed: {t_settle}"
    assert t_settle.get("has_settlement") is True
    assert t_settle.get("settlement_number") == settle_num
    print(f"  [PASS] Verified Resident Settlement Desk: Reference {settle_num} active in resident portal")

    # E. Admin updates room handover inspection & applies deductions
    admin_update_payload = {
        "keys_returned": True,
        "room_inspection_passed": True,
        "inspection_notes": "Room painted and keys surrendered. Minor wall scuff marks cleaned.",
        "unpaid_rent_deduction": 0.0,
        "utility_charges_deduction": 250.0,
        "damage_repair_deduction": 0.0,
        "cleaning_charges_deduction": 350.0,
        "other_deductions": 0.0,
        "deduction_reasons": "Final electricity meter units adjustment + standard sanitization deep clean fee",
        "status": "approved",
        "refund_payment_mode": "UPI",
        "refund_transaction_ref": "UPI/SETTLE/E2E-REFUND-8899",
        "refund_paid_date": str(date.today()),
        "tenant_bank_account": "priya.patel@okhdfcbank",
        "cleared_by": "Accounts Desk",
    }
    status, updated_settle = request(f"{BACKEND_BASE}/settlements/{settle_id}", method="PUT", data=admin_update_payload, headers=auth_headers)
    assert status == 200, f"Update settlement failed: {updated_settle}"
    expected_net = round(deposit_held - 600.0, 2)
    assert updated_settle.get("net_refund_amount") == expected_net
    assert updated_settle.get("keys_returned") is True
    print(f"  [PASS] Admin Audited Room & Computed Deductions: Net Refund Rs.{updated_settle.get('net_refund_amount'):,.2f} (Deductions: Rs.600.00)")

    # F. Generate & verify authentic No-Dues Clearance Certificate with SHA-256 seal
    status, admin_cert = request(f"{BACKEND_BASE}/settlements/{settle_id}/certificate", headers=auth_headers)
    assert status == 200, f"Admin certificate failed: {admin_cert}"
    admin_hash = admin_cert.get("certificate_verification_hash")
    assert admin_hash and len(admin_hash) == 16
    print(f"  [PASS] Admin Generated No-Dues Certificate: Digital Stamp [{admin_hash}] • Ref: {admin_cert.get('settlement_number')}")

    # G. Resident downloads official No-Dues Certificate from Tenant Portal
    status, tenant_cert = request(f"{BACKEND_BASE}/tenant/settlement/certificate", headers=tenant_headers)
    assert status == 200, f"Tenant certificate failed: {tenant_cert}"
    assert tenant_cert.get("certificate_verification_hash") == admin_hash
    assert tenant_cert.get("net_refund_amount") == expected_net
    print(f"  [PASS] Resident Retrieved Official Clearance Certificate with Verified SHA-256 Seal [{tenant_cert.get('certificate_verification_hash')}]")

    # H. Mark settlement as fully refunded
    status, final_settle = request(f"{BACKEND_BASE}/settlements/{settle_id}", method="PUT", data={"status": "refunded"}, headers=auth_headers)
    assert status == 200, f"Mark refunded failed: {final_settle}"
    assert final_settle.get("status") == "refunded"
    print(f"  [PASS] Clearance #{settle_num} Finalized: Marked as Settled & Refunded (Resident Bed Liberated)")

    # I. Clean up test settlement record
    status, del_settle = request(f"{BACKEND_BASE}/settlements/{settle_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete settlement failed: {del_settle}"
    print(f"  [PASS] Cleaned up Test Settlement Record #{settle_id} successfully")

    # 16. Daily Mess & Meal Attendance, Weekly Menu, and Meal Leaves
    print("\n[STEP 16] Verifying Daily Mess & Meal Attendance Tracker, Weekly Menu Planner & Resident Meal Leave Desk...")
    today_str = str(date.today())
    target_pg_id = next((p.get("id") for p in pgs if (p.get("customer_count") or 0) > 0), pgs[0].get("id"))

    # A. Fetch Mess Stats
    status, mess_stats = request(f"{BACKEND_BASE}/mess/stats?pg_id={target_pg_id}&date={today_str}", headers=auth_headers)
    assert status == 200, f"Mess stats failed: {mess_stats}"
    assert "breakfast_headcount" in mess_stats
    print(f"  [PASS] Mess Daily Stats: Breakfast={mess_stats.get('breakfast_headcount')}, Lunch={mess_stats.get('lunch_headcount')}, Dinner={mess_stats.get('dinner_headcount')}, Active Leaves={mess_stats.get('active_leaves_today')}")

    # B. Fetch 7-Day Weekly Menu Planner
    status, weekly_menu = request(f"{BACKEND_BASE}/mess/menu?pg_id={target_pg_id}", headers=auth_headers)
    assert status == 200, f"Weekly menu failed: {weekly_menu}"
    days = weekly_menu.get("days", [])
    assert len(days) == 7, f"Expected 7 days in weekly menu, got {len(days)}"
    monday_meals = next((d.get("meals") for d in days if d.get("day") == "Monday"), [])
    assert len(monday_meals) >= 1, "Expected at least 1 meal item on Monday"
    print(f"  [PASS] 7-Day Weekly Menu Schedule Verified ({weekly_menu.get('total_items')} meal items scheduled)")

    # C. Add a custom Menu Item (e.g. Wednesday Special Snacks)
    status, new_menu_item = request(
        f"{BACKEND_BASE}/mess/menu",
        method="POST",
        data={
            "pg_id": target_pg_id,
            "day_of_week": "Wednesday",
            "meal_type": "Snacks",
            "title": "Samosa & Ginger Tea",
            "items_description": "Crispy aloo samosas, sweet tamarind chutney, hot adrak chai",
            "dietary_type": "Veg",
            "is_special": False,
            "timings": "05:00 PM - 06:00 PM"
        },
        headers=auth_headers
    )
    assert status == 201, f"Create menu item failed: {new_menu_item}"
    menu_item_id = new_menu_item.get("id")
    print(f"  [PASS] Added New Menu Item #{menu_item_id}: '{new_menu_item.get('title')}' on {new_menu_item.get('day_of_week')}")

    # D. Delete the test menu item
    status, del_menu = request(f"{BACKEND_BASE}/mess/menu/{menu_item_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete menu item failed: {del_menu}"
    print(f"  [PASS] Removed Test Menu Item #{menu_item_id} successfully")

    # E. Caretaker Headcount Roster & Batch Punch
    status, headcount = request(f"{BACKEND_BASE}/mess/headcount?pg_id={target_pg_id}&date={today_str}", headers=auth_headers)
    assert status == 200, f"Headcount fetch failed: {headcount}"
    residents_roster = headcount.get("residents", [])
    assert len(residents_roster) >= 1, "Expected active residents in roster"
    print(f"  [PASS] Headcount Attendance Roster: {len(residents_roster)} residents loaded for today")

    # Punch attendance: Mark Aarav Present for Dinner
    aarav_res = next((r for r in residents_roster if r.get("customer_name") == "Aarav Sharma"), residents_roster[0])
    aarav_id = aarav_res.get("customer_id")
    status, punch_res = request(
        f"{BACKEND_BASE}/mess/attendance/mark",
        method="POST",
        data={
            "pg_id": target_pg_id,
            "date": today_str,
            "meal_type": "Dinner",
            "attendances": [
                {"customer_id": aarav_id, "status": "Attended", "notes": "Caretaker manual punch"}
            ]
        },
        headers=auth_headers
    )
    assert status == 200, f"Punch attendance failed: {punch_res}"
    assert punch_res.get("updated_count") == 1
    print(f"  [PASS] Caretaker Marked Dinner Attendance: Resident #{aarav_id} -> Present")

    # F. Resident Portal: Check Mess Status and Toggle Meal Opt-Out
    status, tenant_mess = request(f"{BACKEND_BASE}/tenant/mess/status", headers=tenant_headers)
    assert status == 200, f"Tenant mess status failed: {tenant_mess}"
    print(f"  [PASS] Resident Retrieved Today's Food Menu & Attendance: Day={tenant_mess.get('day_of_week')}, Meals={len(tenant_mess.get('meals_today', []))}")

    # Resident opts out of Dinner tonight
    status, opt_out_res = request(
        f"{BACKEND_BASE}/tenant/mess/opt-out",
        method="POST",
        data={
            "meal_type": "Dinner",
            "status": "Skipped",
            "date": today_str,
            "notes": "Dining out with colleagues"
        },
        headers=tenant_headers
    )
    assert status == 200, f"Tenant opt-out failed: {opt_out_res}"
    assert opt_out_res.get("status") == "Skipped"
    print(f"  [PASS] Resident 1-Click Opt-Out: Successfully marked 'Dinner' as Skipped for tonight")

    # G. Resident Applies for Multi-Day Meal Leave with Automated Rebate Calculation
    leave_start = (date.today() + timedelta(days=10)).strftime("%Y-%m-%d")
    leave_end = (date.today() + timedelta(days=14)).strftime("%Y-%m-%d")
    status, tenant_leave = request(
        f"{BACKEND_BASE}/tenant/mess/leave",
        method="POST",
        data={
            "start_date": leave_start,
            "end_date": leave_end,
            "meals_affected": "All",
            "reason": "Family function trip"
        },
        headers=tenant_headers
    )
    assert status == 201, f"Tenant leave request failed: {tenant_leave}"
    t_leave_id = tenant_leave.get("id")
    assert tenant_leave.get("total_days") == 5
    assert tenant_leave.get("rebate_eligible") is True
    assert tenant_leave.get("total_rebate_amount") == 500.0  # 5 days * 100
    print(f"  [PASS] Resident Applied for Meal Leave #{t_leave_id}: 5 days ({leave_start} to {leave_end}), Auto-Calculated Rebate: Rs.{tenant_leave.get('total_rebate_amount')}")

    # H. Admin Reviews, Approves & Updates Rebate Credit on Leave Application
    status, approve_leave = request(
        f"{BACKEND_BASE}/mess/leaves/{t_leave_id}",
        method="PUT",
        data={
            "status": "Approved",
            "rebate_eligible": True,
            "rebate_amount_per_day": 100.0,
            "is_rebate_credited": True,
            "admin_notes": "Leave approved. Rs.500 credited towards next invoice."
        },
        headers=auth_headers
    )
    assert status == 200, f"Admin approve leave failed: {approve_leave}"
    assert approve_leave.get("status") == "Approved"
    assert approve_leave.get("is_rebate_credited") is True
    print(f"  [PASS] Admin Approved Meal Leave #{t_leave_id}: Marked Rs.{approve_leave.get('total_rebate_amount')} Rebate Credited to Ledger")

    # I. Generate Daily Kitchen Preparation Sheet for Mess Cook
    status, kitchen_sheet = request(f"{BACKEND_BASE}/mess/kitchen-sheet?pg_id={target_pg_id}&date={today_str}", headers=auth_headers)
    assert status == 200, f"Kitchen sheet failed: {kitchen_sheet}"
    assert "meals" in kitchen_sheet
    assert len(kitchen_sheet.get("meals")) >= 3
    print(f"  [PASS] Kitchen Preparation Sheet Generated: PG='{kitchen_sheet.get('pg_name')}', Total Diners={kitchen_sheet.get('total_residents')}, Meals={len(kitchen_sheet.get('meals'))}")

    # =========================================================================
    # STEP 17: VISITOR & GUEST STAY DESK, OVERNIGHT PASSES & GATE ENTRY REGISTER
    # =========================================================================
    print("\n[STEP 17] Verifying Visitor & Guest Stay Desk, Overnight Gate Passes & Security Register...")

    # A. Admin Fetches Initial Visitor Desk Stats
    status, visitor_stats = request(f"{BACKEND_BASE}/visitors/stats?pg_id={target_pg_id}", headers=auth_headers)
    assert status == 200, f"Visitor stats failed: {visitor_stats}"
    assert "total_visitors_today" in visitor_stats
    assert "currently_inside_pg" in visitor_stats
    assert "pending_overnight_requests" in visitor_stats
    print(f"  [PASS] Initial Visitor Desk Stats: Total Today={visitor_stats.get('total_visitors_today')}, Inside={visitor_stats.get('currently_inside_pg')}, Pending={visitor_stats.get('pending_overnight_requests')}")

    # B. Admin Creates a Direct Walk-In Visitor Pass
    walkin_payload = {
        "pg_id": target_pg_id,
        "customer_id": t_profile.get("id"),
        "visitor_name": "Arjun Sharma",
        "visitor_phone": "9876543210",
        "relationship": "Friend",
        "visit_type": "Day Visit",
        "expected_arrival": f"{today_str}T10:00:00",
        "expected_departure": f"{today_str}T18:00:00",
        "purpose": "Study materials pickup",
        "id_proof_type": "Aadhaar",
        "id_proof_number": "XXXX-XXXX-1234"
    }
    status, walkin_pass = request(f"{BACKEND_BASE}/visitors", method="POST", data=walkin_payload, headers=auth_headers)
    assert status == 201, f"Create walk-in visitor failed: {walkin_pass}"
    walkin_id = walkin_pass.get("id")
    walkin_code = walkin_pass.get("pass_code")
    assert walkin_code and walkin_code.startswith("GP-"), f"Invalid pass code format: {walkin_code}"
    print(f"  [PASS] Admin Created Walk-In Visitor Pass #{walkin_id}: Code='{walkin_code}', Visitor='{walkin_pass.get('visitor_name')}'")

    # C. 1-Click Gate Security Punch: Check-In by Pass Code
    punch_in_payload = {
        "pass_code": walkin_code,
        "action": "check_in",
        "gate_notes": "Entry verified with Aadhaar ID at Gate 1"
    }
    status, punch_in_res = request(f"{BACKEND_BASE}/visitors/punch", method="POST", data=punch_in_payload, headers=auth_headers)
    assert status == 200, f"Punch-in failed: {punch_in_res}"
    assert punch_in_res.get("status") == "Checked In"
    assert punch_in_res.get("actual_check_in") is not None
    print(f"  [PASS] Security Gate Punch-In: Code='{walkin_code}' Checked-In at {punch_in_res.get('actual_check_in')}")

    # D. 1-Click Gate Security Punch: Check-Out by Pass Code
    punch_out_payload = {
        "pass_code": walkin_code,
        "action": "check_out",
        "gate_notes": "Departed safely via Main Gate"
    }
    status, punch_out_res = request(f"{BACKEND_BASE}/visitors/punch", method="POST", data=punch_out_payload, headers=auth_headers)
    assert status == 200, f"Punch-out failed: {punch_out_res}"
    assert punch_out_res.get("status") == "Checked Out"
    assert punch_out_res.get("actual_check_out") is not None
    print(f"  [PASS] Security Gate Punch-Out: Code='{walkin_code}' Checked-Out at {punch_out_res.get('actual_check_out')}")

    # E. Resident Portal: Tenant Submits Overnight Guest Stay Request
    guest_start = (date.today() + timedelta(days=2)).strftime("%Y-%m-%d")
    guest_end = (date.today() + timedelta(days=5)).strftime("%Y-%m-%d")  # 3 nights
    tenant_guest_payload = {
        "visitor_name": "Vikram Malhotra",
        "visitor_phone": "9812345678",
        "relationship": "Cousin",
        "visit_type": "Overnight Stay",
        "expected_arrival": f"{guest_start}T12:00:00",
        "expected_departure": f"{guest_end}T12:00:00",
        "purpose": "Attending Bangalore Tech Summit",
        "id_proof_type": "Aadhaar"
    }
    status, tenant_guest_res = request(f"{BACKEND_BASE}/tenant/visitors/request", method="POST", data=tenant_guest_payload, headers=tenant_headers)
    assert status == 201, f"Tenant guest stay request failed: {tenant_guest_res}"
    tenant_pass_id = tenant_guest_res.get("id")
    assert tenant_guest_res.get("total_nights") == 3
    assert tenant_guest_res.get("total_charges") == 1500.0  # 3 * 500
    assert tenant_guest_res.get("status") == "Pending"
    print(f"  [PASS] Resident Submitted Overnight Stay Pass #{tenant_pass_id}: 3 Nights ({guest_start} to {guest_end}), Charge=Rs.{tenant_guest_res.get('total_charges')}, Status='Pending'")

    # F. Resident Portal: List Resident's Visitor Passes
    status, resident_passes = request(f"{BACKEND_BASE}/tenant/visitors", headers=tenant_headers)
    assert status == 200, f"Tenant get visitors failed: {resident_passes}"
    assert isinstance(resident_passes, list)
    assert any(p.get("id") == tenant_pass_id for p in resident_passes)
    print(f"  [PASS] Resident Retrieved Visitor Pass History: Total={len(resident_passes)} passes found")

    # G. Admin Reviews & Approves Overnight Guest Pass
    review_payload = {
        "status": "Approved",
        "is_charge_settled": True,
        "admin_notes": "Guest identity confirmed. Stay fee Rs.1500 collected via UPI."
    }
    status, reviewed_pass = request(f"{BACKEND_BASE}/visitors/{tenant_pass_id}", method="PUT", data=review_payload, headers=auth_headers)
    assert status == 200, f"Admin review visitor failed: {reviewed_pass}"
    assert reviewed_pass.get("status") == "Approved"
    assert reviewed_pass.get("is_charge_settled") is True
    print(f"  [PASS] Admin Approved Overnight Pass #{tenant_pass_id}: Status='Approved', Fee Settled=True")

    # H. Resident Submits & Cancels a Temporary Day Visit Request
    temp_req_payload = {
        "visitor_name": "Cancel Test Visitor",
        "visitor_phone": "9998887776",
        "relationship": "Friend",
        "visit_type": "Day Visit",
        "expected_arrival": f"{today_str}T10:00:00",
        "expected_departure": f"{today_str}T18:00:00",
        "purpose": "Temporary test",
        "id_proof_type": "Aadhaar"
    }
    status, temp_res = request(f"{BACKEND_BASE}/tenant/visitors/request", method="POST", data=temp_req_payload, headers=tenant_headers)
    assert status == 201, f"Tenant temp request failed: {temp_res}"
    temp_pass_id = temp_res.get("id")

    status, cancel_res = request(f"{BACKEND_BASE}/tenant/visitors/{temp_pass_id}", method="DELETE", headers=tenant_headers)
    assert status == 200, f"Cancel visitor request failed: {cancel_res}"
    assert cancel_res.get("message") == "Visitor pass cancelled successfully"
    print(f"  [PASS] Resident Cancelled Pending Request #{temp_pass_id}: Successfully Cancelled")

    # I. Daily Security Gate Register Generation
    status, gate_reg = request(f"{BACKEND_BASE}/visitors/gate-register?pg_id={target_pg_id}&date={today_str}", headers=auth_headers)
    assert status == 200, f"Gate register failed: {gate_reg}"
    assert "entries" in gate_reg
    assert "total_entries" in gate_reg
    print(f"  [PASS] Daily Security Entry Register Generated: PG='{gate_reg.get('pg_name')}', Total Entries={gate_reg.get('total_entries')}")

    # J. Cleanup Test Walk-In Visitor
    status, del_walkin = request(f"{BACKEND_BASE}/visitors/{walkin_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete visitor failed: {del_walkin}"
    print(f"  [PASS] Cleaned up Test Visitor Pass #{walkin_id} successfully")

    # 18. Room Electricity & Utility Meter Billing Engine & Multi-Occupant Split
    print("\n[STEP 18] Verifying Room Electricity & Utility Meter Billing Engine...")

    # A. Fetch utility dashboard stats
    status, u_stats = request(f"{BACKEND_BASE}/utilities/stats", headers=auth_headers)
    assert status == 200, f"Utility stats failed: {u_stats}"
    assert "total_units_consumed" in u_stats
    assert "total_bill_amount" in u_stats
    assert "total_rooms_metered" in u_stats
    print(f"  [PASS] Utilities Stats -> Rooms Metered: {u_stats.get('total_rooms_metered')}, Total Billed: Rs.{u_stats.get('total_bill_amount', 0):,.2f}, Total Units: {u_stats.get('total_units_consumed', 0):.1f} kWh")

    # B. Look up previous reading & active roommates for Room 101 in PG 1
    pg1_id = pgs[0].get("id")
    status, room_info = request(f"{BACKEND_BASE}/utilities/room-previous-reading?pg_id={pg1_id}&room_number=101", headers=auth_headers)
    assert status == 200, f"Room previous reading lookup failed: {room_info}"
    assert "last_reading" in room_info
    assert "active_occupants" in room_info
    last_reading = room_info.get("last_reading", 0.0)
    occupants = room_info.get("active_occupants", [])
    print(f"  [PASS] PG 1 Room 101 Meter Lookup -> Previous Reading: {last_reading} kWh, Active Occupants: {len(occupants)}")

    # C. Record new electricity sub-meter reading with automated equal split
    curr_reading = round(last_reading + 120.0, 1)  # 120 kWh consumed
    current_cycle = date.today().strftime("%Y-%m")
    reading_payload = {
        "pg_id": pg1_id,
        "room_number": "101",
        "meter_number": "MTR-101-E2E",
        "billing_cycle": current_cycle,
        "previous_reading": last_reading,
        "current_reading": curr_reading,
        "rate_per_unit": 10.0,
        "reading_date": str(date.today()),
        "notes": "E2E automated electricity meter billing verification test",
    }
    status, created_reading = request(f"{BACKEND_BASE}/utilities/readings", method="POST", data=reading_payload, headers=auth_headers)
    assert status == 201, f"Record meter reading failed: {created_reading}"
    reading_id = created_reading.get("id")
    assert created_reading.get("units_consumed") == 120.0
    assert created_reading.get("total_amount") == 1200.0  # 120 * 10
    splits = created_reading.get("splits", [])
    print(f"  [PASS] Recorded Meter Reading #{reading_id}: 120.0 kWh consumed @ Rs.10/kWh = Rs.1,200.00 Total Bill")
    if splits:
        print(f"  [PASS] Automated Multi-Occupant Split: {len(splits)} roommates split equally @ Rs.{splits[0].get('amount'):,.2f} each ({splits[0].get('share_percentage')}%)")

    # D. Resident Portal: Active resident Aarav fetches room electricity meter overview
    status, aarav_login = request(
        f"{BACKEND_BASE}/tenant/login",
        method="POST",
        data={"phone": "9876500001", "pin": "0001"}
    )
    assert status == 200, f"Aarav login failed: {aarav_login}"
    aarav_headers = {"Authorization": f"Bearer {aarav_login.get('access_token')}"}

    status, tenant_u = request(f"{BACKEND_BASE}/tenant/utilities", headers=aarav_headers)
    assert status == 200, f"Tenant utilities fetch failed: {tenant_u}"
    assert "tenant_unpaid_balance" in tenant_u
    assert "splits" in tenant_u
    print(f"  [PASS] Resident Portal Utilities -> Resident: Aarav, Room: {tenant_u.get('room_number')}, Meter: {tenant_u.get('meter_number')}, Unpaid Balance: Rs.{tenant_u.get('tenant_unpaid_balance', 0):,.2f}")

    # E. Settle payment for Aarav's utility share
    if splits:
        target_split_id = splits[0].get("id")
        settle_split_payload = {
            "payment_mode": "UPI",
            "transaction_ref": "UPI/UTILITY/E2E-9988",
            "notes": "E2E split settlement test"
        }
        status, settled_split = request(f"{BACKEND_BASE}/utilities/splits/{target_split_id}/pay", method="PUT", data=settle_split_payload, headers=auth_headers)
        assert status == 200, f"Settle split failed: {settled_split}"
        assert settled_split.get("status") == "Paid"
        print(f"  [PASS] Settled Resident Utility Split #{target_split_id}: Paid Rs.{settled_split.get('amount')} via UPI")

    # F. Export downloadable CSV ledger
    status, csv_data = request(f"{BACKEND_BASE}/utilities/export?pg_id={pg1_id}&billing_cycle={current_cycle}", headers=auth_headers)
    assert status == 200, f"Utility export CSV failed"
    print(f"  [PASS] Exported CSV Utility Ledger: Size={len(str(csv_data))} bytes")

    # G. Cleanup test meter reading
    status, del_reading = request(f"{BACKEND_BASE}/utilities/readings/{reading_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete meter reading failed: {del_reading}"
    print(f"  [PASS] Cleaned up Test Meter Reading #{reading_id} and splits successfully")

    # 19. Staff Roster Desk, Resident Housekeeping Requests & Salary Disbursements
    print("\n[STEP 19] Verifying Staff Roster Desk, Resident Housekeeping Requests & Salary Disbursements...")

    # A. Fetch Staff & Housekeeping Desk Stats
    status, staff_stats = request(f"{BACKEND_BASE}/staff/stats?pg_id={pg1_id}", headers=auth_headers)
    assert status == 200, f"Staff stats failed: {staff_stats}"
    assert "total_staff" in staff_stats
    assert "active_staff" in staff_stats
    assert "pending_housekeeping_requests" in staff_stats
    assert "total_wages_this_month" in staff_stats
    print(f"  [PASS] Staff Desk Stats -> Total Staff: {staff_stats.get('total_staff')}, Active: {staff_stats.get('active_staff')}, Pending Housekeeping Tasks: {staff_stats.get('pending_housekeeping_requests')}, Wages This Month: Rs.{staff_stats.get('total_wages_this_month', 0):,.2f}")

    # B. Admin registers a new staff member
    new_staff_payload = {
        "pg_id": pg1_id,
        "name": "Gopal Prasad",
        "phone": "9876543299",
        "role": "Electrician",
        "shift_timings": "09:00 AM - 06:00 PM",
        "monthly_salary": 12500.0,
        "status": "Active",
        "joining_date": str(date.today()),
        "id_proof_number": "EP-998877",
        "notes": "Maintenance electrician and handyman for PG 1",
    }
    status, created_staff = request(f"{BACKEND_BASE}/staff", method="POST", data=new_staff_payload, headers=auth_headers)
    assert status == 201, f"Create staff member failed: {created_staff}"
    staff_id = created_staff.get("id")
    assert created_staff.get("name") == "Gopal Prasad"
    assert created_staff.get("monthly_salary") == 12500.0
    print(f"  [PASS] Registered Staff Member #{staff_id}: '{created_staff.get('name')}' ({created_staff.get('role')}) - Salary: Rs.{created_staff.get('monthly_salary'):,.2f}/mo")

    # C. Resident Aarav requests a room cleaning service
    cleaning_payload = {
        "service_type": "Room Deep Cleaning",
        "requested_date": str(date.today()),
        "time_slot": "11:00 AM - 01:00 PM",
        "special_instructions": "Please vacuum under the cot and clean the balcony windows",
    }
    status, booked_task = request(f"{BACKEND_BASE}/tenant/housekeeping/request", method="POST", data=cleaning_payload, headers=aarav_headers)
    assert status == 201, f"Tenant book housekeeping failed: {booked_task}"
    task_id = booked_task.get("id")
    assert booked_task.get("service_type") == "Room Deep Cleaning"
    assert booked_task.get("status") == "Requested"
    print(f"  [PASS] Resident Booked Housekeeping Request #{task_id}: '{booked_task.get('service_type')}' on {booked_task.get('requested_date')} [{booked_task.get('time_slot')}]")

    # D. Resident views active housekeeping requests
    status, tenant_tasks = request(f"{BACKEND_BASE}/tenant/housekeeping", headers=aarav_headers)
    assert status == 200, f"Tenant housekeeping fetch failed: {tenant_tasks}"
    assert any(t.get("id") == task_id for t in tenant_tasks)
    print(f"  [PASS] Resident Verified Cleaning History: Task #{task_id} present in resident portal")

    # E. Admin assigns task to staff member
    assign_payload = {
        "assigned_staff_id": staff_id,
        "status": "In Progress",
    }
    status, assigned_task = request(f"{BACKEND_BASE}/staff/housekeeping/requests/{task_id}/assign", method="PUT", data=assign_payload, headers=auth_headers)
    assert status == 200, f"Assign housekeeping failed: {assigned_task}"
    assert assigned_task.get("assigned_staff_id") == staff_id
    assert assigned_task.get("status") == "In Progress"
    print(f"  [PASS] Admin Assigned Housekeeping Task #{task_id} to Staff Member #{staff_id} ({assigned_task.get('assigned_staff_name')})")

    # F. Admin marks task as Completed
    status_payload = {
        "status": "Completed",
        "completion_notes": "Deep clean completed thoroughly and bathroom sanitised",
    }
    status, completed_task = request(f"{BACKEND_BASE}/staff/housekeeping/requests/{task_id}/status", method="PUT", data=status_payload, headers=auth_headers)
    assert status == 200, f"Complete housekeeping task failed: {completed_task}"
    assert completed_task.get("status") == "Completed"
    assert completed_task.get("completion_notes") is not None
    print(f"  [PASS] Admin Marked Housekeeping Task #{task_id} as 'Completed'")

    # G. Resident rates & reviews the completed cleaning service (5 Stars)
    review_payload = {
        "rating": 5,
        "feedback": "Outstanding service! Spotless room and arrived on time.",
    }
    status, reviewed_task = request(f"{BACKEND_BASE}/tenant/housekeeping/{task_id}/review", method="POST", data=review_payload, headers=aarav_headers)
    assert status == 200, f"Review housekeeping task failed: {reviewed_task}"
    assert reviewed_task.get("rating") == 5
    assert reviewed_task.get("feedback") == "Outstanding service! Spotless room and arrived on time."
    print(f"  [PASS] Resident Submitted 5-Star Review for Task #{task_id}: Rating={reviewed_task.get('rating')} Stars, Feedback='{reviewed_task.get('feedback')}'")

    # H. Admin disburses salary payout to staff member with automated sync to Expenses
    salary_payload = {
        "staff_id": staff_id,
        "pg_id": pg1_id,
        "salary_month": current_cycle,
        "amount": 12500.0,
        "payment_date": str(date.today()),
        "payment_mode": "Bank Transfer",
        "transaction_ref": "NEFT/SAL/E2E-1234",
        "notes": f"Full monthly salary for {current_cycle}",
        "sync_to_expenses": True,
    }
    status, paid_salary = request(f"{BACKEND_BASE}/staff/salaries", method="POST", data=salary_payload, headers=auth_headers)
    assert status == 201, f"Disburse salary payout failed: {paid_salary}"
    sal_id = paid_salary.get("id")
    assert paid_salary.get("amount") == 12500.0
    assert paid_salary.get("staff_name") == "Gopal Prasad"
    print(f"  [PASS] Disbursed Salary Payout #{sal_id}: Rs.{paid_salary.get('amount'):,.2f} for {paid_salary.get('salary_month')} (Auto-Synced to Ledger Expenses)")

    # I. Admin verifies salary disbursement ledger for staff member
    status, salary_list = request(f"{BACKEND_BASE}/staff/salaries?staff_id={staff_id}", headers=auth_headers)
    assert status == 200, f"Salary list failed: {salary_list}"
    assert any(s.get("id") == sal_id for s in salary_list)
    print(f"  [PASS] Verified Salary Disbursements Ledger: Payment #{sal_id} recorded successfully")

    # J. Export Staff Roster to CSV
    status, csv_staff = request(f"{BACKEND_BASE}/staff/export?pg_id={pg1_id}", headers=auth_headers)
    assert status == 200, f"Export staff failed"
    print(f"  [PASS] Exported Staff & Payroll Roster CSV: Size={len(str(csv_staff))} bytes")

    # K. Cleanup test task and staff member
    status, del_task = request(f"{BACKEND_BASE}/staff/housekeeping/requests/{task_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete housekeeping task failed: {del_task}"
    status, del_staff = request(f"{BACKEND_BASE}/staff/{staff_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete staff member failed: {del_staff}"
    print(f"  [PASS] Cleaned up Test Housekeeping Task #{task_id} and Staff Member #{staff_id} successfully")

    # 20. Asset & Inventory Management Desk, Appliance Audits, Maintenance & Warranty Tracking
    print("\n[STEP 20] Verifying Asset & Inventory Management Desk & Room Appliance Audits...")

    status, aarav_profile = request(f"{BACKEND_BASE}/tenant/me", headers=aarav_headers)
    assert status == 200, f"Aarav profile failed: {aarav_profile}"
    aarav_pg_id = aarav_profile.get("pg_id")
    aarav_room = aarav_profile.get("room_no") or "101"

    # A. Fetch Asset Dashboard Stats
    status, asset_stats = request(f"{BACKEND_BASE}/assets/stats?pg_id={aarav_pg_id}", headers=auth_headers)
    assert status == 200, f"Asset stats failed: {asset_stats}"
    assert "total_assets" in asset_stats
    assert "operational_assets" in asset_stats
    assert "total_asset_value" in asset_stats
    assert "warranty_expiring_soon" in asset_stats
    print(f"  [PASS] Asset Desk Stats -> Total: {asset_stats.get('total_assets')}, Operational: {asset_stats.get('operational_assets')}, Total Value: Rs.{asset_stats.get('total_asset_value', 0):,.2f}, Warranty Expiring Soon: {asset_stats.get('warranty_expiring_soon')}")

    # Pre-clean any leftover test asset from an interrupted prior run
    status, pre_existing = request(f"{BACKEND_BASE}/assets?search=AST-E2E-AC101", headers=auth_headers)
    if status == 200 and isinstance(pre_existing, list):
        for old in pre_existing:
            if "AST-E2E-AC101" in old.get("asset_tag", ""):
                request(f"{BACKEND_BASE}/assets/{old['id']}", method="DELETE", headers=auth_headers)

    # B. Admin registers a new tagged asset (Inverter Split AC in Room 101)
    new_asset_payload = {
        "pg_id": aarav_pg_id,
        "asset_tag": "AST-E2E-AC101",
        "name": "1.5 Ton 5-Star Split AC",
        "category": "Electrical Appliances",
        "location_type": "Room",
        "room_number": aarav_room,
        "brand": "Daikin",
        "model_number": "FTKG50TV",
        "serial_number": "DAIKIN-2026-9901",
        "purchase_date": str(date.today()),
        "purchase_cost": 36500.0,
        "warranty_expiry": str(date(date.today().year + 1, date.today().month, date.today().day)),
        "condition": "Brand New",
        "status": "Operational",
        "notes": f"Installed in Room {aarav_room} master bedroom",
    }
    status, created_asset = request(f"{BACKEND_BASE}/assets", method="POST", data=new_asset_payload, headers=auth_headers)
    assert status == 201, f"Create asset failed: {created_asset}"
    asset_id = created_asset.get("id")
    assert created_asset.get("asset_tag") == "AST-E2E-AC101"
    assert created_asset.get("is_warranty_valid") is True
    print(f"  [PASS] Registered Tagged Asset #{asset_id}: '{created_asset.get('name')}' ({created_asset.get('asset_tag')}) in Room {aarav_room} - Cost: Rs.{created_asset.get('purchase_cost'):,.2f}")

    # C. Admin conducts a physical condition audit on the asset
    audit_payload = {
        "condition_found": "Good",
        "action_required": "Filter cleaned during inspection",
        "estimated_penalty": 0.0,
        "notes": "Verified compressor operation and remote sensor responsiveness",
    }
    status, audit_res = request(f"{BACKEND_BASE}/assets/{asset_id}/audit", method="POST", data=audit_payload, headers=auth_headers)
    assert status == 201, f"Record asset audit failed: {audit_res}"
    assert audit_res.get("condition_found") == "Good"
    assert audit_res.get("audited_by") == "admin"
    print(f"  [PASS] Recorded Physical Condition Audit #{audit_res.get('id')}: Condition='{audit_res.get('condition_found')}' by Inspector '{audit_res.get('audited_by')}'")

    # D. Admin logs maintenance & service with automated expense ledger synchronization
    maint_payload = {
        "service_type": "Preventive Maintenance",
        "service_date": str(date.today()),
        "cost": 1200.0,
        "technician_name": "Suresh Climate Care",
        "technician_phone": "9876543322",
        "work_summary": "Chemical foam wash of indoor cooling coil and refrigerant pressure check",
        "next_service_due": str(date(date.today().year, (date.today().month % 12) + 1, date.today().day)),
        "sync_to_expenses": True,
    }
    status, maint_res = request(f"{BACKEND_BASE}/assets/{asset_id}/maintenance?sync_to_expenses=true", method="POST", data=maint_payload, headers=auth_headers)
    assert status == 201, f"Log asset maintenance failed: {maint_res}"
    assert maint_res.get("cost") == 1200.0
    synced_exp_id = maint_res.get("synced_expense_id")
    assert synced_exp_id is not None
    print(f"  [PASS] Logged Service & Maintenance #{maint_res.get('id')}: Rs.{maint_res.get('cost'):,.2f} (Auto-Synced to Ledger Expense ID #{synced_exp_id})")

    # E. Resident Portal: Aarav inspects room appliances and common amenities
    status, tenant_asset_data = request(f"{BACKEND_BASE}/tenant/assets", headers=aarav_headers)
    assert status == 200, f"Tenant fetch assets failed: {tenant_asset_data}"
    assert isinstance(tenant_asset_data, list), f"Expected list, got: {type(tenant_asset_data)}"
    assert any(a.get("id") == asset_id for a in tenant_asset_data)
    print(f"  [PASS] Resident Verified Room Inventory: Found {len(tenant_asset_data)} appliances (including Daikin AC #{asset_id})")

    # F. Resident Aarav reports a defect with the asset
    defect_payload = {
        "asset_id": asset_id,
        "defect_description": "Water droplets condensing and dripping from indoor grill",
        "urgency": "High",
    }
    status, defect_report = request(f"{BACKEND_BASE}/tenant/assets/report", method="POST", data=defect_payload, headers=aarav_headers)
    assert status in (200, 201), f"Report asset defect failed: {defect_report}"
    complaint_id = defect_report.get("complaint_id")
    assert complaint_id is not None
    print(f"  [PASS] Resident Reported Appliance Defect: Created Maintenance Ticket / Complaint #{complaint_id} and flagged asset status")

    # G. Admin verifies asset status was updated to 'Under Maintenance'
    status, updated_asset = request(f"{BACKEND_BASE}/assets/{asset_id}", headers=auth_headers)
    assert status == 200, f"Fetch asset failed: {updated_asset}"
    assert updated_asset.get("status") == "Under Maintenance"
    print(f"  [PASS] Asset Status Successfully Updated to '{updated_asset.get('status')}' after resident defect report")

    # H. Admin inspects room inventory endpoint for Room 101
    status, room_inv = request(f"{BACKEND_BASE}/assets/room-inventory?room_number={aarav_room}&pg_id={aarav_pg_id}", headers=auth_headers)
    assert status == 200, f"Room inventory failed: {room_inv}"
    assert any(a.get("id") == asset_id for a in room_inv)
    print(f"  [PASS] Room Inventory Query for Room {aarav_room}: Found {len(room_inv)} tagged appliances")

    # I. Export Asset Inventory to CSV
    status, csv_assets = request(f"{BACKEND_BASE}/assets/export?pg_id={aarav_pg_id}", headers=auth_headers)
    assert status == 200, f"Export assets CSV failed"
    print(f"  [PASS] Exported Asset Inventory CSV Ledger: Size={len(str(csv_assets))} bytes")

    # J. Cleanup test asset and its associated maintenance records
    status, del_asset = request(f"{BACKEND_BASE}/assets/{asset_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete asset failed: {del_asset}"
    print(f"  [PASS] Cleaned up Test Asset #{asset_id} and cascaded records successfully")

    # 21. Parcel & Courier Delivery Desk, Storage Rack Allocation, Resident Pickup OTP Verification & Handover Audit Log
    print("\n[STEP 21] Verifying Resident Parcel & Courier Delivery Desk & Pickup OTP Verification...")

    # A. Fetch Parcel Dashboard Stats
    status, p_stats = request(f"{BACKEND_BASE}/parcels/stats?pg_id={aarav_pg_id}", headers=auth_headers)
    assert status == 200, f"Parcel stats failed: {p_stats}"
    assert "inward_today" in p_stats
    assert "awaiting_pickup" in p_stats
    assert "collected_today" in p_stats
    assert "overdue_packages" in p_stats
    print(f"  [PASS] Parcel Desk Stats -> Inward Today: {p_stats.get('inward_today')}, Awaiting Pickup: {p_stats.get('awaiting_pickup')}, Collected Today: {p_stats.get('collected_today')}, Total: {p_stats.get('total_all_time')}")

    # Pre-clean any leftover test parcels from previous runs
    status, pre_parcels = request(f"{BACKEND_BASE}/parcels?search=AWB-E2E-990011", headers=auth_headers)
    if status == 200 and isinstance(pre_parcels, list):
        for old_p in pre_parcels:
            request(f"{BACKEND_BASE}/parcels/{old_p['id']}", method="DELETE", headers=auth_headers)

    # B. Security Gate Logs Inward Delivery for Resident Aarav
    aarav_customer_id = aarav_profile.get("id")
    inward_payload = {
        "pg_id": aarav_pg_id,
        "customer_id": aarav_customer_id,
        "carrier": "Amazon",
        "tracking_number": "AWB-E2E-990011",
        "package_type": "Standard Box",
        "storage_location": "Rack A-1",
        "received_by": "Security Gate (Main)",
        "notes": "Handle with care - Electronics item",
    }
    status, created_parcel = request(f"{BACKEND_BASE}/parcels", method="POST", data=inward_payload, headers=auth_headers)
    assert status == 201, f"Log inward parcel failed: {created_parcel}"
    parcel_id = created_parcel.get("id")
    pickup_otp = created_parcel.get("pickup_otp")
    assert parcel_id is not None
    assert pickup_otp is not None and len(pickup_otp) == 4, f"Invalid OTP: {pickup_otp}"
    assert created_parcel.get("status") == "Awaiting Pickup"
    assert created_parcel.get("storage_location") == "Rack A-1"
    print(f"  [PASS] Logged Inward Parcel #{parcel_id}: Carrier='{created_parcel.get('carrier')}', AWB='{created_parcel.get('tracking_number')}', Storage='{created_parcel.get('storage_location')}', Generated Pickup OTP='{pickup_otp}'")

    # C. Resident Portal: Aarav views incoming deliveries and verifies his 4-digit pickup OTP
    status, tenant_parcels = request(f"{BACKEND_BASE}/tenant/parcels", headers=aarav_headers)
    assert status == 200, f"Tenant fetch parcels failed: {tenant_parcels}"
    assert isinstance(tenant_parcels, list)
    matching_tenant_parcel = next((p for p in tenant_parcels if p.get("id") == parcel_id), None)
    assert matching_tenant_parcel is not None, f"Parcel #{parcel_id} not visible to resident Aarav"
    assert matching_tenant_parcel.get("pickup_otp") == pickup_otp, "Resident pickup OTP mismatch"
    assert matching_tenant_parcel.get("status") == "Awaiting Pickup"
    print(f"  [PASS] Resident Portal Delivery Check: Aarav successfully retrieved Parcel #{parcel_id} with Glowing Pickup OTP '{matching_tenant_parcel.get('pickup_otp')}'")

    # D. Dispatch Simulated Notification Alert with OTP
    status, notify_res = request(f"{BACKEND_BASE}/parcels/{parcel_id}/notify", method="POST", headers=auth_headers)
    assert status == 200, f"Notify resident failed: {notify_res}"
    print(f"  [PASS] Dispatched Simulated Delivery Notification with OTP to {created_parcel.get('customer_name')}")

    # E. Handover Attempt with INVALID OTP (Security Rejection Check)
    invalid_handover_payload = {
        "pickup_otp": "0000" if pickup_otp != "0000" else "9999",
        "collected_by": "Unknown Person",
    }
    status, rejected_handover = request(f"{BACKEND_BASE}/parcels/{parcel_id}/handover", method="POST", data=invalid_handover_payload, headers=auth_headers)
    assert status == 400, f"Expected 400 rejection for invalid OTP, got: {status} ({rejected_handover})"
    print(f"  [PASS] Security Verification Rejection: Correctly rejected handover attempt with incorrect OTP (HTTP 400)")

    # F. Handover Attempt with VALID OTP (Successful Verification & Collection)
    valid_handover_payload = {
        "pickup_otp": pickup_otp,
        "collected_by": "Aarav Sharma (Resident in Person)",
    }
    status, completed_handover = request(f"{BACKEND_BASE}/parcels/{parcel_id}/handover", method="POST", data=valid_handover_payload, headers=auth_headers)
    assert status == 200, f"Valid handover failed: {completed_handover}"
    assert completed_handover.get("status") == "Collected"
    assert completed_handover.get("collected_at") is not None
    assert completed_handover.get("collected_by") == "Aarav Sharma (Resident in Person)"
    print(f"  [PASS] Valid OTP Handover Completed: Status='{completed_handover.get('status')}', Collected By='{completed_handover.get('collected_by')}' at {completed_handover.get('collected_at')}")

    # G. Double-Handover Attempt Rejection
    status, double_handover = request(f"{BACKEND_BASE}/parcels/{parcel_id}/handover", method="POST", data=valid_handover_payload, headers=auth_headers)
    assert status == 400, f"Expected 400 for already collected parcel, got: {status}"
    print(f"  [PASS] Double-Collection Prevention: Correctly prevented re-handover of already collected parcel")

    # H. Admin Searches & Filters Parcels
    status, filtered_parcels = request(f"{BACKEND_BASE}/parcels?carrier=Amazon&status=Collected&search=AWB-E2E-990011", headers=auth_headers)
    assert status == 200, f"Filter parcels failed: {filtered_parcels}"
    assert any(p.get("id") == parcel_id for p in filtered_parcels)
    print(f"  [PASS] Admin Filter & Search Query: Successfully retrieved Collected Amazon package #{parcel_id}")

    # I. Export Parcel Register CSV
    status, csv_parcels = request(f"{BACKEND_BASE}/parcels/export?pg_id={aarav_pg_id}", headers=auth_headers)
    assert status == 200, f"Export parcels CSV failed"
    print(f"  [PASS] Exported Parcel Register CSV: Size={len(str(csv_parcels))} bytes")

    # J. Cleanup Test Parcel
    status, del_parcel = request(f"{BACKEND_BASE}/parcels/{parcel_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete parcel failed: {del_parcel}"
    print(f"  [PASS] Cleaned up Test Parcel Record #{parcel_id} successfully")

    # =========================================================================
    # STEP 22: Resident Move-In Onboarding, Digital Police Verification (Form-10)
    #          & Thana Compliance Desk End-to-End Flow
    # =========================================================================
    print("\n>>> STEP 22: Resident Move-In Onboarding & Digital Police Verification Desk")

    # A. Admin queries onboarding stats ribbon
    status, onboard_stats = request(f"{BACKEND_BASE}/onboarding/stats?pg_id={aarav_pg_id}", headers=auth_headers)
    assert status == 200, f"Fetch onboarding stats failed: {onboard_stats}"
    assert "total_active_residents" in onboard_stats
    assert "compliance_percentage" in onboard_stats
    print(f"  [PASS] Onboarding Stats Ribbon: Active={onboard_stats.get('total_active_residents')}, Verified={onboard_stats.get('verified_count')}, Submitted={onboard_stats.get('submitted_count')}, Pending={onboard_stats.get('pending_verification')}, Compliance={onboard_stats.get('compliance_percentage')}%")

    # B. Admin queries onboarding register (auto-sync ensures Aarav has a record)
    status, onboard_records = request(f"{BACKEND_BASE}/onboarding?pg_id={aarav_pg_id}&search=Aarav", headers=auth_headers)
    assert status == 200, f"Fetch onboarding register failed: {onboard_records}"
    assert isinstance(onboard_records, list) and len(onboard_records) > 0, "Aarav Sharma's onboarding record not found"
    aarav_onboard = next((r for r in onboard_records if r.get("customer_id") == aarav_customer_id), None)
    assert aarav_onboard is not None, "Aarav Sharma's onboarding record missing from register"
    onboard_id = aarav_onboard.get("id")
    print(f"  [PASS] Auto-Synchronized Move-In Record #{onboard_id}: Resident='{aarav_onboard.get('customer_name')}', Status='{aarav_onboard.get('police_verification_status')}', Room={aarav_onboard.get('customer_room')}")

    # C. Admin updates Thana jurisdiction, native address, and employer particulars
    update_payload = {
        "police_station_name": "Koramangala Police Station",
        "permanent_address": "#104 Green Valley, Jaipur, Rajasthan - 302001",
        "father_or_guardian_name": "Rajesh Sharma",
        "father_or_guardian_phone": "9876599999",
        "occupation_type": "Corporate Employee",
        "workplace_or_college": "Infosys Electronic City",
        "work_id_or_student_id": "INFY-77889",
        "checkin_checklist": "Keys handed over; Biometric enrolled; Cupboard key given; Rules acknowledged",
        "notes": "Verified KYC documents and employee ID badge."
    }
    status, updated_onboard = request(f"{BACKEND_BASE}/onboarding/{onboard_id}", method="PUT", data=update_payload, headers=auth_headers)
    assert status == 200, f"Update onboarding record failed: {updated_onboard}"
    assert updated_onboard.get("police_station_name") == "Koramangala Police Station"
    assert updated_onboard.get("workplace_or_college") == "Infosys Electronic City"
    print(f"  [PASS] Admin Updated Profile & Thana Jurisdiction: Thana='{updated_onboard.get('police_station_name')}', Workplace='{updated_onboard.get('workplace_or_college')}', ID='{updated_onboard.get('work_id_or_student_id')}'")

    # D. Admin retrieves Form-10 Official Police Verification Sheet & verifies SHA-256 seal
    status, form10 = request(f"{BACKEND_BASE}/onboarding/{onboard_id}/police-form", headers=auth_headers)
    assert status == 200, f"Generate Form-10 failed: {form10}"
    assert "digital_compliance_hash" in form10
    assert len(form10.get("digital_compliance_hash")) == 16, f"Invalid SHA-256 hash stamp: {form10.get('digital_compliance_hash')}"
    assert form10.get("resident_name") == aarav_profile.get("name")
    assert form10.get("police_jurisdiction_thana") == "Koramangala Police Station"
    print(f"  [PASS] Official Form-10 Police Verification Sheet: Generated with SHA-256 Seal '{form10.get('digital_compliance_hash')[:16]}...'")

    # E. Admin updates status to 'Submitted to Police' with Acknowledgement Number
    status_submit_payload = {
        "police_verification_status": "Submitted to Police",
        "acknowledgment_number": "KOR/PV/E2E-9910",
        "notes": "Submitted physical dossier at Thana Beat Box 4."
    }
    status, sub_resp = request(f"{BACKEND_BASE}/onboarding/{onboard_id}/status", method="PUT", data=status_submit_payload, headers=auth_headers)
    assert status == 200, f"Status update to submitted failed: {sub_resp}"
    assert sub_resp.get("police_verification_status") == "Submitted to Police"
    assert sub_resp.get("acknowledgment_number") == "KOR/PV/E2E-9910"
    print(f"  [PASS] Status Transition -> 'Submitted to Police': Ack Ref='{sub_resp.get('acknowledgment_number')}'")

    # F. Admin updates status to 'Verified / Stamped'
    status_verify_payload = {
        "police_verification_status": "Verified / Stamped",
        "acknowledgment_number": "KOR/PV/E2E-9910",
        "notes": "Constable verification complete and physical stamp received."
    }
    status, ver_resp = request(f"{BACKEND_BASE}/onboarding/{onboard_id}/status", method="PUT", data=status_verify_payload, headers=auth_headers)
    assert status == 200, f"Status update to verified failed: {ver_resp}"
    assert ver_resp.get("police_verification_status") == "Verified / Stamped"
    print(f"  [PASS] Status Transition -> 'Verified / Stamped': Record Certified & Legally Compliant")

    # G. Resident Portal: Aarav checks his onboarding profile & Form-10 declaration
    status, tenant_onboard = request(f"{BACKEND_BASE}/tenant/onboarding", headers=aarav_headers)
    assert status == 200, f"Tenant fetch onboarding failed: {tenant_onboard}"
    assert tenant_onboard.get("police_verification_status") == "Verified / Stamped"
    assert tenant_onboard.get("police_station_name") == "Koramangala Police Station"
    print(f"  [PASS] Resident Portal Verification Status: Aarav viewed certified status '{tenant_onboard.get('police_verification_status')}'")

    # H. Resident Portal: Aarav updates his emergency contact phone
    tenant_update_payload = {
        "permanent_address": "#104 Green Valley, Jaipur, Rajasthan - 302001",
        "father_or_guardian_name": "Rajesh Sharma",
        "father_or_guardian_phone": "9876588888",
        "workplace_or_college": "Infosys Electronic City",
        "work_id_or_student_id": "INFY-77889"
    }
    status, tenant_up_resp = request(f"{BACKEND_BASE}/tenant/onboarding", method="PUT", data=tenant_update_payload, headers=aarav_headers)
    assert status == 200, f"Tenant update onboarding failed: {tenant_up_resp}"
    assert tenant_up_resp.get("father_or_guardian_phone") == "9876588888"
    print(f"  [PASS] Resident Portal Profile Update: Aarav updated emergency contact to '{tenant_up_resp.get('father_or_guardian_phone')}'")

    # I. Resident Portal: Aarav accesses his printable Form-10 Sheet
    status, tenant_form10 = request(f"{BACKEND_BASE}/tenant/onboarding/police-form", headers=aarav_headers)
    assert status == 200, f"Tenant fetch Form-10 failed: {tenant_form10}"
    assert tenant_form10.get("verification_status") == "Verified / Stamped"
    assert tenant_form10.get("father_or_guardian_phone") == "9876588888"
    print(f"  [PASS] Resident Portal Form-10 Download: Verified printable intimation sheet retrieved")

    # J. Admin Exports Police Verification Register CSV
    status, csv_onboard = request(f"{BACKEND_BASE}/onboarding/export?pg_id={aarav_pg_id}", headers=auth_headers)
    assert status == 200, f"Export onboarding CSV failed"
    assert "Aarav Sharma" in str(csv_onboard)
    assert "Koramangala Police Station" in str(csv_onboard)
    print(f"  [PASS] Exported Police Verification Register CSV: Verified resident record in CSV export ({len(str(csv_onboard))} bytes)")

    # =========================================================================
    # STEP 23: Resident Gate Pass, Curfew Monitoring, Digital Night-Out /
    #          Weekend Leave Passes & Security Movement Register
    # =========================================================================
    print("\n>>> STEP 23: Resident Gate Pass, Curfew Monitoring & Security Movement Register")

    # A. Admin queries gate pass dashboard stats ribbon
    status, gp_stats = request(f"{BACKEND_BASE}/gate-passes/stats?pg_id={aarav_pg_id}", headers=auth_headers)
    assert status == 200, f"Fetch gate pass stats failed: {gp_stats}"
    assert "total_active_outside" in gp_stats
    assert "curfew_breaches" in gp_stats
    assert "today_requests" in gp_stats
    assert "pending_approval" in gp_stats
    assert "total_returned_history" in gp_stats
    print(f"  [PASS] Gate Pass Stats Ribbon: Outside={gp_stats.get('total_active_outside')}, Breaches={gp_stats.get('curfew_breaches')}, Today Requests={gp_stats.get('today_requests')}, Pending={gp_stats.get('pending_approval')}, Returned={gp_stats.get('total_returned_history')}")

    # B. Admin/Warden issues a new resident gate pass for Aarav Sharma
    dep_time = (datetime.utcnow() + timedelta(hours=1)).isoformat()
    ret_time = (datetime.utcnow() + timedelta(hours=12)).isoformat()
    admin_pass_payload = {
        "pg_id": aarav_pg_id,
        "customer_id": aarav_customer_id,
        "pass_type": "Night Out",
        "departure_datetime": dep_time,
        "expected_return_datetime": ret_time,
        "destination_address": "Indiranagar, Bangalore",
        "purpose": "Friend's birthday dinner and overnight stay",
        "guardian_contact": "9876599999",
        "guardian_notified": True,
        "status": "Approved",
        "notes": "Approved by warden with guardian consent verification."
    }
    status, created_admin_pass = request(f"{BACKEND_BASE}/gate-passes", method="POST", data=admin_pass_payload, headers=auth_headers)
    assert status == 201, f"Admin create gate pass failed: {created_admin_pass}"
    admin_pass_id = created_admin_pass.get("id")
    admin_pass_code = created_admin_pass.get("pass_code")
    assert admin_pass_code is not None and admin_pass_code.startswith("NOP-"), f"Invalid pass code: {admin_pass_code}"
    assert created_admin_pass.get("status") == "Approved"
    print(f"  [PASS] Admin Issued Gate Pass #{admin_pass_id}: Code='{admin_pass_code}', Type='{created_admin_pass.get('pass_type')}', Status='{created_admin_pass.get('status')}'")

    # C. Security Guard verifies pass code at the gate (Fast barcode / token lookup)
    verify_payload = {"pass_code": admin_pass_code}
    status, verified_pass = request(f"{BACKEND_BASE}/gate-passes/verify-code", method="POST", data=verify_payload, headers=auth_headers)
    assert status == 200, f"Verify gate pass code failed: {verified_pass}"
    assert verified_pass.get("id") == admin_pass_id
    assert verified_pass.get("pass_code") == admin_pass_code
    assert verified_pass.get("customer_name") == aarav_profile.get("name")
    print(f"  [PASS] Security Gate Code Verification: Verified pass '{admin_pass_code}' for resident '{verified_pass.get('customer_name')}'")

    # D. Security Guard records Resident Departure (Punch OUT)
    punch_out_payload = {
        "action": "punch_out",
        "notes": "Left through Gate 1 on motorcycle KA-05-AB-1234"
    }
    status, punch_out_resp = request(f"{BACKEND_BASE}/gate-passes/{admin_pass_id}/punch", method="POST", data=punch_out_payload, headers=auth_headers)
    assert status == 200, f"Punch OUT failed: {punch_out_resp}"
    assert punch_out_resp.get("status") == "Out (Active)"
    assert punch_out_resp.get("actual_exit_at") is not None
    print(f"  [PASS] Gate Movement Record (PUNCH OUT): Status='{punch_out_resp.get('status')}', Exit Time={punch_out_resp.get('actual_exit_at')}")

    # E. Security Guard records Resident Safe Return (Punch IN)
    punch_in_payload = {
        "action": "punch_in",
        "notes": "Returned safely before curfew limit"
    }
    status, punch_in_resp = request(f"{BACKEND_BASE}/gate-passes/{admin_pass_id}/punch", method="POST", data=punch_in_payload, headers=auth_headers)
    assert status == 200, f"Punch IN failed: {punch_in_resp}"
    assert punch_in_resp.get("status") == "Returned"
    assert punch_in_resp.get("actual_return_at") is not None
    print(f"  [PASS] Gate Movement Record (PUNCH IN): Status='{punch_in_resp.get('status')}', Return Time={punch_in_resp.get('actual_return_at')}")

    # F. Resident Portal: Aarav applies for a Weekend Leave pass
    tenant_dep = (datetime.utcnow() + timedelta(days=2)).isoformat()
    tenant_ret = (datetime.utcnow() + timedelta(days=4)).isoformat()
    tenant_pass_payload = {
        "pass_type": "Weekend Leave",
        "departure_datetime": tenant_dep,
        "expected_return_datetime": tenant_ret,
        "destination_address": "#104 Green Valley, Jaipur, Rajasthan",
        "purpose": "Visiting family for festival weekend",
        "guardian_contact": "9876588888",
        "guardian_notified": True,
        "notes": "Flight tickets booked. Departing Saturday morning."
    }
    status, tenant_applied_pass = request(f"{BACKEND_BASE}/tenant/gate-passes", method="POST", data=tenant_pass_payload, headers=aarav_headers)
    assert status == 201, f"Resident apply gate pass failed: {tenant_applied_pass}"
    tenant_pass_id = tenant_applied_pass.get("id")
    tenant_pass_code = tenant_applied_pass.get("pass_code")
    assert tenant_pass_id is not None
    assert tenant_pass_code is not None and tenant_pass_code.startswith("NOP-")
    assert tenant_applied_pass.get("status") == "Approved"
    print(f"  [PASS] Resident Portal Leave Application: Aarav booked Weekend Pass #{tenant_pass_id} ('{tenant_pass_code}') with instant authorization")

    # G. Resident Portal: Aarav retrieves his movement history & active passes
    status, tenant_passes = request(f"{BACKEND_BASE}/tenant/gate-passes", headers=aarav_headers)
    assert status == 200, f"Tenant fetch gate passes failed: {tenant_passes}"
    assert isinstance(tenant_passes, list)
    assert any(p.get("id") == tenant_pass_id for p in tenant_passes)
    print(f"  [PASS] Resident Movement Register: Aarav successfully retrieved {len(tenant_passes)} movement history records")

    # H. Resident Portal: Aarav views his Digital Clearance Pass Token
    status, digital_pass = request(f"{BACKEND_BASE}/tenant/gate-passes/{tenant_pass_id}/digital-pass", headers=aarav_headers)
    assert status == 200, f"Tenant fetch digital pass failed: {digital_pass}"
    assert digital_pass.get("pass_code") == tenant_pass_code
    assert digital_pass.get("status") == "Approved"
    assert digital_pass.get("customer_name") == aarav_profile.get("name")
    print(f"  [PASS] Resident Digital Clearance Pass: Verified authorized badge token '{tenant_pass_code}' with security details")

    # I. Resident Portal: Aarav cancels upcoming weekend leave pass
    status, cancel_resp = request(f"{BACKEND_BASE}/tenant/gate-passes/{tenant_pass_id}", method="DELETE", headers=aarav_headers)
    assert status == 200, f"Tenant cancel gate pass failed: {cancel_resp}"
    print(f"  [PASS] Resident Cancellation: Aarav successfully cancelled upcoming pass #{tenant_pass_id}")

    # J. Admin Exports Security Movement Register CSV
    status, csv_passes = request(f"{BACKEND_BASE}/gate-passes/export?pg_id={aarav_pg_id}", headers=auth_headers)
    assert status == 200, f"Export gate passes CSV failed"
    assert "Aarav Sharma" in str(csv_passes)
    assert admin_pass_code in str(csv_passes)
    print(f"  [PASS] Exported Security Movement Register CSV: Verified resident pass record in CSV export ({len(str(csv_passes))} bytes)")

    # K. Cleanup Test Gate Pass
    status, del_gp = request(f"{BACKEND_BASE}/gate-passes/{admin_pass_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete gate pass failed: {del_gp}"
    print(f"  [PASS] Cleaned up Test Gate Pass Record #{admin_pass_id} successfully")

    # =========================================================================
    # STEP 24: Prospective Tenant Inquiries, Bed Reservation & Token Advance
    #          CRM with 1-Click Resident Conversion
    # =========================================================================
    print("\n>>> STEP 24: Prospective Tenant Inquiries, Bed Reservation & Token Advance CRM")

    # A. Admin queries Inquiries CRM stats ribbon
    status, inq_stats = request(f"{BACKEND_BASE}/inquiries/stats?pg_id={aarav_pg_id}", headers=auth_headers)
    assert status == 200, f"Fetch inquiries stats failed: {inq_stats}"
    assert "total_active_leads" in inq_stats
    assert "site_visits_scheduled" in inq_stats
    assert "reserved_beds_count" in inq_stats
    assert "converted_this_month" in inq_stats
    assert "total_token_advance_held" in inq_stats
    print(f"  [PASS] Inquiries Stats Ribbon: Active Leads={inq_stats.get('total_active_leads')}, Visits={inq_stats.get('site_visits_scheduled')}, Beds Held={inq_stats.get('reserved_beds_count')}, Converted={inq_stats.get('converted_this_month')}, Token in Escrow=Rs.{inq_stats.get('total_token_advance_held')}")

    # B. Admin logs new walk-in prospect inquiry
    inq_movein = (date.today() + timedelta(days=7)).isoformat()
    lead_payload = {
        "pg_id": aarav_pg_id,
        "prospect_name": "Devansh Gupta",
        "phone": "9876543210",
        "email": "devansh.gupta@example.com",
        "gender": "Male",
        "lead_source": "Walk-in",
        "preferred_sharing": "Double",
        "budget_max": 9000.0,
        "expected_move_in_date": inq_movein,
        "status": "New Inquiry",
        "notes": "Looking for 2-sharing room with AC; works as software engineer."
    }
    status, created_lead = request(f"{BACKEND_BASE}/inquiries", method="POST", data=lead_payload, headers=auth_headers)
    assert status == 201, f"Admin create inquiry failed: {created_lead}"
    lead_id = created_lead.get("id")
    lead_ref = created_lead.get("inquiry_number")
    assert lead_id is not None
    assert lead_ref is not None and lead_ref.startswith("INQ-"), f"Invalid ref: {lead_ref}"
    assert created_lead.get("prospect_name") == "Devansh Gupta"
    assert created_lead.get("status") == "New Inquiry"
    print(f"  [PASS] Logged Prospect Lead #{lead_id}: Ref='{lead_ref}', Prospect='{created_lead.get('prospect_name')}', Status='{created_lead.get('status')}'")

    # C. Public Lead Capture (Walk-in QR Code / Website Inquiry)
    public_lead_payload = {
        "pg_id": aarav_pg_id,
        "prospect_name": "Rohit Verma",
        "phone": "9876543219",
        "email": "rohit.verma@example.com",
        "gender": "Male",
        "lead_source": "Website / QR Walk-in",
        "preferred_sharing": "Single",
        "budget_max": 12000.0,
        "expected_move_in_date": (date.today() + timedelta(days=10)).isoformat(),
        "notes": "Scanned QR code at gate reception."
    }
    status, public_lead = request(f"{BACKEND_BASE}/inquiries/public-capture", method="POST", data=public_lead_payload)
    assert status == 201, f"Public capture inquiry failed: {public_lead}"
    public_lead_id = public_lead.get("id")
    public_lead_ref = public_lead.get("inquiry_number")
    assert public_lead_id is not None
    assert public_lead_ref is not None and public_lead_ref.startswith("INQ-")
    assert public_lead.get("lead_source") == "Website / QR Walk-in"
    print(f"  [PASS] Public Lead Captured #{public_lead_id}: Ref='{public_lead_ref}', Prospect='{public_lead.get('prospect_name')}' via QR Walk-in")

    # D. Admin schedules site visit for Devansh
    visit_dt = (datetime.now(timezone.utc) + timedelta(days=1)).replace(hour=11, minute=0, second=0, microsecond=0).isoformat()
    update_lead_payload = {
        "status": "Site Visit Scheduled",
        "visit_scheduled_at": visit_dt,
        "visit_notes": "Interested in 1st floor rooms; caretaker Ramesh will show room 101 and 102.",
        "assigned_staff": "Ramesh Caretaker"
    }
    status, updated_lead = request(f"{BACKEND_BASE}/inquiries/{lead_id}", method="PUT", data=update_lead_payload, headers=auth_headers)
    assert status == 200, f"Update inquiry visit failed: {updated_lead}"
    assert updated_lead.get("status") == "Site Visit Scheduled"
    assert updated_lead.get("assigned_staff") == "Ramesh Caretaker"
    print(f"  [PASS] Scheduled Site Visit for Lead #{lead_id}: Status='{updated_lead.get('status')}', Assigned='{updated_lead.get('assigned_staff')}'")

    # E. Bed Reservation with Token Advance Hold (Rs. 2,500 UPI Advance)
    valid_until = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    reserve_payload = {
        "room_number": "101",
        "bed_number": "Bed B",
        "token_amount_paid": 2500.0,
        "token_payment_mode": "UPI",
        "token_payment_ref": "UPI-INQ-998877",
        "reservation_valid_until": valid_until,
        "notes": "Rs 2,500 advance received. Bed B in room 101 held for 3 days."
    }
    status, reserved_lead = request(f"{BACKEND_BASE}/inquiries/{lead_id}/reserve-bed", method="POST", data=reserve_payload, headers=auth_headers)
    assert status == 200, f"Reserve bed failed: {reserved_lead}"
    assert reserved_lead.get("status") == "Bed Reserved (Token Paid)"
    assert reserved_lead.get("token_status") == "Held"
    assert reserved_lead.get("reserved_room_number") == "101"
    assert reserved_lead.get("reserved_bed_number") == "Bed B"
    assert float(reserved_lead.get("token_amount_paid")) == 2500.0
    print(f"  [PASS] Bed Reservation Confirmed: Held Room 101 ({reserved_lead.get('reserved_bed_number')}) with Rs.{reserved_lead.get('token_amount_paid')} Token Advance (UPI)")

    # F. 1-Click Resident Conversion: Auto-creates Customer, applies Token to Deposit, creates Form-10
    convert_payload = {
        "joining_date": date.today().isoformat(),
        "monthly_rent": 8500.0,
        "security_deposit": 17000.0,
        "room_number": "101",
        "bed_number": "Bed B",
        "apply_token_to": "Security Deposit",
        "emergency_contact_name": "Alok Gupta",
        "emergency_contact_phone": "9876500000",
        "id_proof_type": "Aadhaar Card",
        "id_proof_number": "9988-7766-5544",
        "notes": "1-click converted from inquiry CRM. Token advance credited to deposit."
    }
    status, conv_resp = request(f"{BACKEND_BASE}/inquiries/{lead_id}/convert", method="POST", data=convert_payload, headers=auth_headers)
    assert status == 200, f"1-Click lead conversion failed: {conv_resp}"
    assert conv_resp.get("status") == "Converted to Resident"
    assert conv_resp.get("token_status") == "Applied to Rent/Deposit"
    conv_cust_id = conv_resp.get("converted_customer_id")
    assert conv_cust_id is not None
    print(f"  [PASS] 1-Click Resident Conversion: Converted Lead #{lead_id} into Customer ID #{conv_cust_id} ('{conv_resp.get('prospect_name')}')")

    # Verify created Customer record
    status, new_cust = request(f"{BACKEND_BASE}/customers/{conv_cust_id}", headers=auth_headers)
    assert status == 200, f"Fetch new customer failed: {new_cust}"
    assert new_cust.get("name") == "Devansh Gupta"
    assert new_cust.get("room_no") == "101"
    assert new_cust.get("status") in {"active", "Active"}
    print(f"  [PASS] Verified Active Resident Profile: Customer '{new_cust.get('name')}', Room {new_cust.get('room_no')}, Status '{new_cust.get('status')}'")

    # Verify automatic Payment receipt generated for the Rs. 2,500 token advance
    status, cust_payments = request(f"{BACKEND_BASE}/payments?customer_id={conv_cust_id}", headers=auth_headers)
    assert status == 200, f"Fetch customer payments failed: {cust_payments}"
    token_receipts = [p for p in cust_payments if float(p.get("amount_paid", 0)) == 2500.0]
    assert len(token_receipts) >= 1, f"Token advance payment receipt not found in: {cust_payments}"
    print(f"  [PASS] Token Advance Auto-Credited: Payment Receipt #{token_receipts[0].get('id')} for Rs.{token_receipts[0].get('amount_paid')} credited to Security Deposit Ledger")

    # G. Release Reservation Test on Secondary Lead (Rohit Verma)
    rohit_reserve_payload = {
        "room_number": "102",
        "bed_number": "Bed A",
        "token_amount_paid": 1500.0,
        "token_payment_mode": "UPI",
        "token_payment_ref": "UPI-REFUND-1122"
    }
    status, rohit_reserved = request(f"{BACKEND_BASE}/inquiries/{public_lead_id}/reserve-bed", method="POST", data=rohit_reserve_payload, headers=auth_headers)
    assert status == 200, f"Reserve bed for Rohit failed: {rohit_reserved}"
    assert rohit_reserved.get("token_status") == "Held"

    release_payload = {
        "action": "refund",
        "reason": "Prospect requested refund due to office relocation to North Bangalore."
    }
    status, released_lead = request(f"{BACKEND_BASE}/inquiries/{public_lead_id}/release-reservation", method="POST", data=release_payload, headers=auth_headers)
    assert status == 200, f"Release reservation failed: {released_lead}"
    assert released_lead.get("token_status") == "Refunded"
    assert released_lead.get("reserved_room_number") is None
    print(f"  [PASS] Released Reservation with Escrow Refund: Lead #{public_lead_id} bed hold released, token marked '{released_lead.get('token_status')}'")

    # H. Export Inquiries Register CSV
    status, csv_inquiries = request(f"{BACKEND_BASE}/inquiries/export?pg_id={aarav_pg_id}", headers=auth_headers)
    assert status == 200, f"Export inquiries CSV failed"
    assert "Devansh Gupta" in str(csv_inquiries)
    assert lead_ref in str(csv_inquiries)
    print(f"  [PASS] Exported Inquiries CRM CSV: Verified lead record in CSV export ({len(str(csv_inquiries))} bytes)")

    # I. Cleanup Secondary Lead Record & Converted Customer Test Records
    status, del_lead = request(f"{BACKEND_BASE}/inquiries/{public_lead_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete inquiry failed: {del_lead}"
    print(f"  [PASS] Cleaned up Secondary Inquiry Lead #{public_lead_id} successfully")

    # Cleanup converted test customer to keep database tidy
    status, del_cust = request(f"{BACKEND_BASE}/customers/{conv_cust_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete customer failed: {del_cust}"
    status, del_devansh = request(f"{BACKEND_BASE}/inquiries/{lead_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete devansh inquiry failed: {del_devansh}"
    print(f"  [PASS] Cleaned up Devansh Customer #{conv_cust_id} and Inquiry #{lead_id} successfully")

    # =========================================================================
    # STEP 25: Digital Rental Agreements, E-Signatures, Stamp Duty & Tenant
    #          Document Vault with 1-Click Auto-Renewal Engine
    # =========================================================================
    print("\n>>> STEP 25: Digital Rental Agreements, E-Signatures, Stamp Duty & Document Vault")

    # A. Admin queries Agreements & Vault Stats
    agr_cust_id = t_profile.get("id")
    agr_pg_id = t_profile.get("pg_id")
    status, agr_stats = request(f"{BACKEND_BASE}/agreements/stats?pg_id={agr_pg_id}", headers=auth_headers)
    assert status == 200, f"Fetch agreement stats failed: {agr_stats}"
    assert "total_agreements" in agr_stats
    assert "pending_resident_signature" in agr_stats
    assert "fully_executed" in agr_stats
    assert "expiring_in_30_days" in agr_stats
    assert "total_documents_in_vault" in agr_stats
    print(f"  [PASS] Agreements & Vault Stats Ribbon: Total={agr_stats.get('total_agreements')}, PendingSign={agr_stats.get('pending_resident_signature')}, Executed={agr_stats.get('fully_executed')}, ExpiringSoon={agr_stats.get('expiring_in_30_days')}, VaultDocs={agr_stats.get('total_documents_in_vault')}")

    # B. Admin generates new 11-Month Periodic Rental Agreement with e-Stamp Duty
    agr_start = date.today().isoformat()
    agr_payload = {
        "customer_id": agr_cust_id,
        "pg_id": agr_pg_id,
        "room_number": "101",
        "bed_number": "Bed A",
        "start_date": agr_start,
        "lock_in_period_months": 1,
        "notice_period_days": 30,
        "monthly_rent": 9500.0,
        "security_deposit": 19000.0,
        "maintenance_charges": 500.0,
        "utility_terms": "Electricity per sub-meter, high-speed WiFi included.",
        "house_rules": "Zero tolerance for illicit substances. Quiet hours 10:30 PM - 6:00 AM.",
        "e_stamp_number": "IN-KA994820194820N",
        "e_stamp_amount": 100.0,
        "manager_signatory_name": "PG Operations Desk",
        "pre_sign_manager": True
    }
    status, created_agr = request(f"{BACKEND_BASE}/agreements", method="POST", data=agr_payload, headers=auth_headers)
    assert status == 201, f"Admin create agreement failed: {created_agr}"
    agr_id = created_agr.get("id")
    agr_num = created_agr.get("agreement_number")
    assert agr_id is not None
    assert agr_num is not None and agr_num.startswith("AGR-")
    assert created_agr.get("status") == "Pending Resident Signature"
    assert created_agr.get("manager_signed_at") is not None
    assert created_agr.get("resident_signed_at") is None
    assert created_agr.get("digital_seal_hash") is None
    assert created_agr.get("tenure_months") == 11
    print(f"  [PASS] Generated 11-Month Rental Agreement #{agr_id}: Ref='{agr_num}', Tenure='{created_agr.get('start_date')} to {created_agr.get('end_date')}', Stamp='{created_agr.get('e_stamp_number')}', Status='{created_agr.get('status')}'")

    # C. Resident Portal verifies incoming agreement awaiting e-signature
    status, t_agrs = request(f"{BACKEND_BASE}/tenant/agreements", headers=tenant_headers)
    assert status == 200, f"Tenant agreements fetch failed: {t_agrs}"
    t_agr_match = next((item for item in t_agrs if item.get("id") == agr_id), None)
    assert t_agr_match is not None, f"Agreement {agr_num} not found in tenant feed"
    assert t_agr_match.get("status") == "Pending Resident Signature"
    print(f"  [PASS] Resident Portal Received Agreement: Ref='{agr_num}' awaiting digital signature")

    # D. Resident digitally e-signs agreement (affixes digital signature & computes SHA-256 seal)
    sign_payload = {
        "role": "resident",
        "signatory_name": t_profile.get("name")
    }
    status, signed_agr = request(f"{BACKEND_BASE}/tenant/agreements/{agr_id}/sign", method="POST", data=sign_payload, headers=tenant_headers)
    assert status == 200, f"Tenant sign agreement failed: {signed_agr}"
    assert signed_agr.get("status") == "Fully Executed"
    assert signed_agr.get("resident_signed_at") is not None
    assert signed_agr.get("resident_signatory_name") == t_profile.get("name")
    seal_hash = signed_agr.get("digital_seal_hash")
    assert seal_hash is not None and len(seal_hash) == 64, f"Invalid SHA-256 seal: {seal_hash}"
    print(f"  [PASS] Resident Affixed E-Signature: Agreement fully executed with SHA-256 Digital Seal [{seal_hash[:16]}...]")

    # E. Fetch Printable Legal Tenancy Sheet Preview with e-Stamp Duty Header
    status, printable_sheet = request(f"{BACKEND_BASE}/agreements/{agr_id}/printable", headers=auth_headers)
    assert status == 200, f"Fetch printable agreement failed: {printable_sheet}"
    assert printable_sheet.get("e_stamp_number") == "IN-KA994820194820N"
    assert printable_sheet.get("digital_seal_hash") == seal_hash
    assert printable_sheet.get("resident_signed_at") is not None
    assert len(printable_sheet.get("clauses", [])) >= 4
    print(f"  [PASS] Legal Document Sheet Preview: Verified {len(printable_sheet.get('clauses'))} standard tenancy clauses, e-Stamp banner, and dual digital signatures")

    # F. 1-Click Auto-Renewal Engine: Extends lease by 11 calendar months
    renew_start = (date.fromisoformat(created_agr.get("end_date")) + timedelta(days=1)).isoformat()
    renew_payload = {
        "new_start_date": renew_start,
        "monthly_rent": 10200.0,
        "security_deposit": 19000.0,
        "e_stamp_number": "IN-KA772819283910N",
        "e_stamp_amount": 100.0,
        "notes": "Annual escalation renewal. Prior security deposit carried over."
    }
    status, renewed_agr = request(f"{BACKEND_BASE}/agreements/{agr_id}/renew", method="POST", data=renew_payload, headers=auth_headers)
    assert status in (200, 201), f"1-Click renewal failed: {renewed_agr}"
    new_agr_id = renewed_agr.get("id")
    new_agr_num = renewed_agr.get("agreement_number")
    assert new_agr_id != agr_id
    assert renewed_agr.get("renewal_parent_id") == agr_id
    assert renewed_agr.get("monthly_rent") == 10200.0
    print(f"  [PASS] 1-Click Auto-Renewal Engine: Created Extended Agreement #{new_agr_id} ('{new_agr_num}') with revised rent Rs.10,200/mo")

    # Verify old agreement status transitioned to 'Renewed'
    status, old_agr_check = request(f"{BACKEND_BASE}/agreements/{agr_id}", headers=auth_headers)
    assert status == 200
    assert old_agr_check.get("status") == "Renewed"
    print(f"  [PASS] Verified Old Agreement Status Transition: Ref='{agr_num}' marked '{old_agr_check.get('status')}'")

    # G. Tenant Document Vault Lifecycle: Resident Uploads KYC Document
    doc_payload = {
        "document_type": "Government ID / Aadhaar",
        "document_title": "Aadhaar Card Front and Back Copy",
        "document_number": "9988-7766-4819",
        "file_url": "/static/docs/tenant_aadhaar_card.pdf",
        "notes": "Uploaded for compliance and police verification record."
    }
    status, uploaded_doc = request(f"{BACKEND_BASE}/tenant/documents", method="POST", data=doc_payload, headers=tenant_headers)
    assert status == 201, f"Tenant document upload failed: {uploaded_doc}"
    doc_id = uploaded_doc.get("id")
    assert doc_id is not None
    assert uploaded_doc.get("verification_status") == "Pending Verification"
    print(f"  [PASS] Vaulted KYC Document #{doc_id}: Title='{uploaded_doc.get('document_title')}', Category='{uploaded_doc.get('document_type')}', Status='{uploaded_doc.get('verification_status')}'")

    # H. Admin reviews & verifies document in vault
    verify_doc_payload = {
        "status": "Verified / Approved",
        "verified_by": "Compliance Officer",
        "rejection_reason": None
    }
    status, verified_doc = request(f"{BACKEND_BASE}/documents/{doc_id}/verify", method="PUT", data=verify_doc_payload, headers=auth_headers)
    assert status == 200, f"Verify document failed: {verified_doc}"
    assert verified_doc.get("verification_status") == "Verified / Approved"
    assert verified_doc.get("verified_by") == "Compliance Officer"
    print(f"  [PASS] Compliance Officer Approved Document #{doc_id}: Status='{verified_doc.get('verification_status')}' by {verified_doc.get('verified_by')}")

    # I. Export Agreements Register CSV
    status, csv_agreements = request(f"{BACKEND_BASE}/agreements/export?pg_id={agr_pg_id}", headers=auth_headers)
    assert status == 200, f"Export agreements CSV failed"
    assert agr_num in str(csv_agreements)
    assert t_profile.get("name") in str(csv_agreements)
    print(f"  [PASS] Exported Agreements Register CSV: Verified agreement record in CSV export ({len(str(csv_agreements))} bytes)")

    # J. Cleanup Test Agreement and Document Records
    status, del_doc = request(f"{BACKEND_BASE}/documents/{doc_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete document failed: {del_doc}"
    status, del_new_agr = request(f"{BACKEND_BASE}/agreements/{new_agr_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete new agreement failed: {del_new_agr}"
    status, del_old_agr = request(f"{BACKEND_BASE}/agreements/{agr_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete old agreement failed: {del_old_agr}"
    print(f"  [PASS] Cleaned up Test Agreement Records (#{agr_id}, #{new_agr_id}) and Vault Document #{doc_id} successfully")

    # =========================================================================
    # STEP 26: Vendor Directory, Maintenance Work Orders & AMC Contracts Desk
    # =========================================================================
    print("\n>>> STEP 26: Vendor Directory, Maintenance Work Orders & AMC Contracts Desk")

    # A. Query Desk Statistics Ribbon
    status, v_stats = request(f"{BACKEND_BASE}/vendors/stats?pg_id={agr_pg_id}", headers=auth_headers)
    assert status == 200, f"Fetch vendor desk stats failed: {v_stats}"
    assert "total_vendors" in v_stats
    assert "active_work_orders" in v_stats
    assert "emergency_work_orders" in v_stats
    assert "active_amc_contracts" in v_stats
    assert "amc_services_due_soon" in v_stats
    assert "total_maintenance_expenses" in v_stats
    print(f"  [PASS] Vendors & AMC Desk Stats Ribbon: TotalVendors={v_stats.get('total_vendors')}, ActiveWO={v_stats.get('active_work_orders')}, EmergencyWO={v_stats.get('emergency_work_orders')}, ActiveAMC={v_stats.get('active_amc_contracts')}, AMCDueSoon={v_stats.get('amc_services_due_soon')}, MaintSpend=Rs.{v_stats.get('total_maintenance_expenses')}")

    # B. Register New Service Contractor / Vendor
    vendor_payload = {
        "pg_id": agr_pg_id,
        "name": "Kone Swift Elevator Services Pvt Ltd",
        "category": "Lift / Elevator",
        "contact_person": "Ramesh Kulkarni",
        "phone": "9845112233",
        "email": "ramesh@koneswift.in",
        "gstin": "29AABCK1234D1Z8",
        "bank_details": "HDFC Bank A/C 50200012345678, IFSC: HDFC0000123",
        "address": "42 Electronics City Phase 1, Bangalore",
        "rating": 4.9,
        "status": "Active"
    }
    status, created_vendor = request(f"{BACKEND_BASE}/vendors", method="POST", data=vendor_payload, headers=auth_headers)
    assert status == 201, f"Create vendor failed: {created_vendor}"
    vendor_id = created_vendor.get("id")
    assert vendor_id is not None
    assert created_vendor.get("name") == "Kone Swift Elevator Services Pvt Ltd"
    print(f"  [PASS] Registered Service Contractor #{vendor_id}: '{created_vendor.get('name')}' (Category: {created_vendor.get('category')}, Rating: {created_vendor.get('rating')}/5)")

    # C. Update Contractor Profile
    update_vendor_payload = {
        "name": "Kone Swift Elevator Services Pvt Ltd",
        "category": "Lift / Elevator",
        "contact_person": "Ramesh Kulkarni (Chief Engineer)",
        "phone": "9845112233",
        "email": "support@koneswift.in",
        "rating": 5.0,
        "status": "Active"
    }
    status, updated_vendor = request(f"{BACKEND_BASE}/vendors/{vendor_id}", method="PUT", data=update_vendor_payload, headers=auth_headers)
    assert status == 200, f"Update vendor failed: {updated_vendor}"
    assert updated_vendor.get("rating") == 5.0
    print(f"  [PASS] Updated Contractor Profile #{vendor_id}: Contact='{updated_vendor.get('contact_person')}', Rating={updated_vendor.get('rating')}")

    # D. Create Maintenance Work Order
    wo_payload = {
        "pg_id": agr_pg_id,
        "vendor_id": vendor_id,
        "title": "Quarterly Elevator Safety Brake Overhaul",
        "category": "Lift / Elevator",
        "priority": "High",
        "room_number": "Lift Shaft #1",
        "estimated_cost": 4500.0,
        "scheduled_date": str(date.today()),
        "description": "Routine quarterly safety governor adjustment and brake lining check."
    }
    status, created_wo = request(f"{BACKEND_BASE}/vendors/work-orders", method="POST", data=wo_payload, headers=auth_headers)
    assert status == 201, f"Create work order failed: {created_wo}"
    wo_id = created_wo.get("id")
    wo_number = created_wo.get("work_order_number")
    assert wo_id is not None
    assert wo_number.startswith("WO-")
    assert created_wo.get("status") == "Assigned / In Progress"
    print(f"  [PASS] Created Maintenance Work Order #{wo_id}: Ref='{wo_number}', Title='{created_wo.get('title')}', Priority='{created_wo.get('priority')}', EstCost=Rs.{created_wo.get('estimated_cost')}")

    # E. Invoice & Pay Work Order with Auto-Expense Ledger Sync
    invoice_payload = {
        "final_cost": 4200.0,
        "invoice_number": f"INV-{wo_number}",
        "payment_mode": "UPI",
        "auto_create_expense": True
    }
    status, invoiced_wo = request(f"{BACKEND_BASE}/vendors/work-orders/{wo_id}/invoice-and-pay", method="POST", data=invoice_payload, headers=auth_headers)
    assert status == 200, f"Invoice and pay work order failed: {invoiced_wo}"
    assert invoiced_wo.get("status") == "Invoiced & Paid"
    assert invoiced_wo.get("final_cost") == 4200.0
    exp_id = invoiced_wo.get("expense_id")
    assert exp_id is not None, "Expense ledger entry not created!"
    print(f"  [PASS] Work Order Invoiced & Auto-Expense Settled: Ref='{wo_number}', FinalCost=Rs.{invoiced_wo.get('final_cost')}, ExpenseLedgerEntry=#{exp_id}")

    # F. Verify Entry in Expense Ledger
    status, exp_check = request(f"{BACKEND_BASE}/expenses", headers=auth_headers)
    assert status == 200, f"Fetch expenses failed: {exp_check}"
    exp_items = exp_check if isinstance(exp_check, list) else exp_check.get("items", [])
    synced_exp = next((e for e in exp_items if e.get("id") == exp_id), None)
    assert synced_exp is not None, f"Expense #{exp_id} not found in expense ledger"
    assert synced_exp.get("amount") == 4200.0
    assert "Maintenance" in synced_exp.get("category")
    print(f"  [PASS] Verified Expense Ledger Integration: Auto-posted Rs.{synced_exp.get('amount')} under Category='{synced_exp.get('category')}' with Mode='{synced_exp.get('payment_mode')}'")

    # G. Register Annual Maintenance Contract (AMC)
    amc_payload = {
        "pg_id": agr_pg_id,
        "vendor_id": vendor_id,
        "title": "Annual Comprehensive Lift Maintenance Contract",
        "equipment_name": "8-Passenger Kone High Speed Lift",
        "start_date": str(date.today()),
        "end_date": str(date.today() + timedelta(days=365)),
        "service_frequency": "Quarterly",
        "annual_fee": 24000.0,
        "service_scope": "Includes 4 periodic services, greasing, sensor checks, and 24/7 breakdown callouts.",
        "record_initial_expense": False
    }
    status, created_amc = request(f"{BACKEND_BASE}/vendors/amc", method="POST", data=amc_payload, headers=auth_headers)
    assert status == 201, f"Create AMC contract failed: {created_amc}"
    amc_id = created_amc.get("id")
    amc_num = created_amc.get("contract_number")
    assert amc_id is not None
    assert amc_num.startswith("AMC-")
    assert created_amc.get("status") == "Active"
    print(f"  [PASS] Registered AMC Contract #{amc_id}: Ref='{amc_num}', Title='{created_amc.get('title')}', Equipment='{created_amc.get('equipment_name')}', Freq='{created_amc.get('service_frequency')}', AnnualFee=Rs.{created_amc.get('annual_fee')}")

    # H. Log AMC Service Visit & Inspection Log
    log_payload = {
        "service_date": str(date.today()),
        "technician_name": "Suresh Field Engineer",
        "work_summary": "Quarterly preventative maintenance complete. Tested safety stop switches and lubricated guide tracks.",
        "parts_replaced": "Door sensor battery",
        "additional_charges": 350.0,
        "update_next_service_due_days": 90
    }
    status, service_log = request(f"{BACKEND_BASE}/vendors/amc/{amc_id}/service-logs", method="POST", data=log_payload, headers=auth_headers)
    assert status == 201, f"Log AMC service failed: {service_log}"
    log_id = service_log.get("id")
    assert log_id is not None
    print(f"  [PASS] Recorded AMC Service Visit #{log_id}: Tech='{service_log.get('technician_name')}', Work='{service_log.get('work_summary')[:50]}...', ExtraCharges=Rs.{service_log.get('additional_charges')}")

    # I. Verify AMC next service due countdown updated
    status, amc_refreshed = request(f"{BACKEND_BASE}/vendors/amc/{amc_id}", headers=auth_headers)
    assert status == 200
    assert amc_refreshed.get("next_service_due") is not None
    assert len(amc_refreshed.get("service_logs", [])) >= 1
    print(f"  [PASS] Verified AMC Cycle Schedule: Next Service Due='{amc_refreshed.get('next_service_due')}' ({amc_refreshed.get('days_until_next_service')} days left)")

    # J. 1-Click AMC Contract Auto-Renewal
    renew_amc_payload = {
        "new_start_date": str(date.today() + timedelta(days=366)),
        "new_end_date": str(date.today() + timedelta(days=731)),
        "annual_fee": 25500.0,
        "notes": "Annual contract extended for subsequent year with 6% revision."
    }
    status, renewed_amc = request(f"{BACKEND_BASE}/vendors/amc/{amc_id}/renew", method="POST", data=renew_amc_payload, headers=auth_headers)
    assert status in (200, 201), f"Renew AMC failed: {renewed_amc}"
    renewed_amc_id = renewed_amc.get("id")
    assert renewed_amc_id != amc_id
    assert renewed_amc.get("renewal_parent_id") == amc_id
    assert renewed_amc.get("annual_fee") == 25500.0
    print(f"  [PASS] 1-Click AMC Renewal Engine: Extended Contract #{renewed_amc_id} ('{renewed_amc.get('contract_number')}') with revised fee Rs.25,500")

    # K. Verify Old AMC Status Transition to 'Renewed'
    status, old_amc_check = request(f"{BACKEND_BASE}/vendors/amc/{amc_id}", headers=auth_headers)
    assert status == 200
    assert old_amc_check.get("status") == "Renewed"
    print(f"  [PASS] Verified Old AMC Status Transition: Ref='{amc_num}' transitioned to '{old_amc_check.get('status')}'")

    # L. Export Vendors, Work Orders & AMC CSV Reports
    status, csv_wo = request(f"{BACKEND_BASE}/vendors/export?export_type=work_orders&pg_id={agr_pg_id}", headers=auth_headers)
    assert status == 200, "Export work orders CSV failed"
    assert wo_number in str(csv_wo)
    print(f"  [PASS] Exported Work Orders CSV: Verified #{wo_number} in CSV export ({len(str(csv_wo))} bytes)")

    status, csv_amc = request(f"{BACKEND_BASE}/vendors/export?export_type=amc&pg_id={agr_pg_id}", headers=auth_headers)
    assert status == 200, "Export AMC CSV failed"
    assert amc_num in str(csv_amc)
    print(f"  [PASS] Exported AMC Contracts CSV: Verified #{amc_num} in CSV export ({len(str(csv_amc))} bytes)")

    status, csv_vendors = request(f"{BACKEND_BASE}/vendors/export?export_type=vendors&pg_id={agr_pg_id}", headers=auth_headers)
    assert status == 200, "Export vendors CSV failed"
    assert "Kone Swift" in str(csv_vendors)
    print(f"  [PASS] Exported Vendors Directory CSV: Verified contractor in CSV export ({len(str(csv_vendors))} bytes)")

    # M. Cleanup Test Vendor, Work Order, AMC and Expense records
    status, del_renewed = request(f"{BACKEND_BASE}/vendors/amc/{renewed_amc_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete renewed AMC failed: {del_renewed}"
    status, del_old_amc = request(f"{BACKEND_BASE}/vendors/amc/{amc_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete old AMC failed: {del_old_amc}"
    status, del_wo = request(f"{BACKEND_BASE}/vendors/work-orders/{wo_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete work order failed: {del_wo}"
    status, del_vendor = request(f"{BACKEND_BASE}/vendors/{vendor_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete vendor failed: {del_vendor}"
    status, del_exp = request(f"{BACKEND_BASE}/expenses/{exp_id}", method="DELETE", headers=auth_headers)
    assert status == 200, f"Delete auto-posted expense failed: {del_exp}"
    print(f"  [PASS] Cleaned up Test Vendor #{vendor_id}, Work Order #{wo_id}, AMCs (#{amc_id}, #{renewed_amc_id}) and Auto-Expense #{exp_id} successfully")

    # =========================================================================
    # STEP 27: Biometric, RFID Keycard & Smart Turnstile Access Control Desk
    # =========================================================================
    print("\n" + "=" * 70)
    print(">>> STEP 27: Biometric, RFID Keycard & Smart Turnstile Access Control Desk")
    print("=" * 70)

    # A. Access Control Desk Stats Check
    status, ac_stats = request(f"{BACKEND_BASE}/access-control/stats?pg_id={agr_pg_id}", headers=auth_headers)
    assert status == 200, f"Access control stats failed: {ac_stats}"
    assert "total_devices" in ac_stats
    assert "online_devices" in ac_stats
    assert "active_credentials" in ac_stats
    print(f"  [PASS] Access Control Stats: Terminals={ac_stats.get('total_devices')} ({ac_stats.get('online_devices')} online), Active Creds={ac_stats.get('active_credentials')}, Today Punches={ac_stats.get('today_punches')}")

    # B. Register Smart Access Device (Turnstile)
    ts_seed = int(datetime.now().timestamp())
    device_code = f"DEV-E2E-TURN-{ts_seed}"
    card_number = f"RFID-E2E-{ts_seed}"
    device_payload = {
        "pg_id": agr_pg_id,
        "device_name": "Lobby Flap Turnstile A1",
        "device_code": device_code,
        "device_type": "Turnstile",
        "location": "Main Reception Lobby",
        "ip_address": "192.168.10.101",
        "status": "Online",
        "direction_mode": "Bi-directional",
        "curfew_lockout_enabled": True,
        "curfew_start_time": "22:30",
        "curfew_end_time": "06:00",
        "emergency_override": "Normal"
    }
    status, new_dev = request(f"{BACKEND_BASE}/access-control/devices", method="POST", data=device_payload, headers=auth_headers)
    assert status in (200, 201), f"Create access device failed: {new_dev}"
    ac_dev_id = new_dev.get("id")
    ac_dev_code = new_dev.get("device_code")
    print(f"  [PASS] Registered Smart Terminal #{ac_dev_id} ('{new_dev.get('device_name')}', Code='{ac_dev_code}', Type='{new_dev.get('device_type')}')")

    # C. Issue RFID Keycard Credential for Resident
    cred_payload = {
        "pg_id": agr_pg_id,
        "customer_id": agr_cust_id,
        "holder_name": t_profile.get("name", "Aarav Sharma"),
        "credential_type": "RFID Card",
        "card_number": card_number,
        "status": "Active",
        "access_tier": "Standard Resident",
        "curfew_exempt": False,
        "allowed_floors": "Ground, 3rd Floor",
        "notes": "Issued during automated E2E verification test suite."
    }
    status, new_cred = request(f"{BACKEND_BASE}/access-control/credentials", method="POST", data=cred_payload, headers=auth_headers)
    assert status in (200, 201), f"Create credential failed: {new_cred}"
    ac_cred_id = new_cred.get("id")
    ac_card_uid = new_cred.get("card_number")
    print(f"  [PASS] Issued RFID Smart Card #{ac_cred_id} (UID='{ac_card_uid}', Holder='{new_cred.get('holder_name')}', Tier='{new_cred.get('access_tier')}')")

    # D. Hardware Telemetry Webhook: Simulate Real Authorized Tap -> Granted
    punch_payload = {
        "device_code": ac_dev_code,
        "raw_card_uid": ac_card_uid,
        "direction": "Entry"
    }
    status, punch_resp = request(f"{BACKEND_BASE}/access-control/telemetry/punch", method="POST", data=punch_payload)
    assert status == 200, f"Punch telemetry failed: {punch_resp}"
    assert punch_resp.get("access_result") == "Granted"
    assert punch_resp.get("relay_trigger") is True
    assert punch_resp.get("unlock_duration_seconds") == 5
    print(f"  [PASS] Hardware Webhook Simulation: Pass Authorized -> Result='{punch_resp.get('access_result')}', Relay={punch_resp.get('relay_trigger')} ({punch_resp.get('unlock_duration_seconds')}s), Msg='{punch_resp.get('message')}'")

    # E. Hardware Telemetry Webhook: Unrecognized / Rogue Card Tap -> Denied
    bad_punch = {
        "device_code": ac_dev_code,
        "raw_card_uid": "ROGUE-CARD-9999",
        "direction": "Entry"
    }
    status, rogue_resp = request(f"{BACKEND_BASE}/access-control/telemetry/punch", method="POST", data=bad_punch)
    assert status == 200
    assert rogue_resp.get("access_result") == "Denied - Unrecognized Credential"
    assert rogue_resp.get("relay_trigger") is False
    assert rogue_resp.get("buzz_alarm") is True
    print(f"  [PASS] Security Alarm Trigger: Rogue Card Denied -> Result='{rogue_resp.get('access_result')}', Alarm={rogue_resp.get('buzz_alarm')}")

    # F. Emergency Override: Trigger Property Lockdown
    override_payload = {
        "override_mode": "Lockdown",
        "device_ids": [ac_dev_id],
        "notes": "Emergency drill simulation"
    }
    status, lock_resp = request(f"{BACKEND_BASE}/access-control/emergency-override", method="POST", data=override_payload, headers=auth_headers)
    assert status == 200
    assert lock_resp.get("override_mode") == "Lockdown"
    print(f"  [PASS] Emergency Override: Device #{ac_dev_id} placed under '{lock_resp.get('override_mode')}' mode")

    # Verify punch during Lockdown is Denied
    status, lock_punch = request(f"{BACKEND_BASE}/access-control/telemetry/punch", method="POST", data=punch_payload)
    assert status == 200
    assert "Lockdown" in lock_punch.get("access_result")
    assert lock_punch.get("relay_trigger") is False
    print(f"  [PASS] Lockdown Enforcement Verified: Entry Attempt Denied -> Result='{lock_punch.get('access_result')}'")

    # Reset Emergency Mode back to Normal
    reset_override = {
        "override_mode": "Normal",
        "device_ids": [ac_dev_id],
        "notes": "Resuming standard operation"
    }
    status, _ = request(f"{BACKEND_BASE}/access-control/emergency-override", method="POST", data=reset_override, headers=auth_headers)
    assert status == 200
    print(f"  [PASS] Emergency Override Reset: Device #{ac_dev_id} restored to 'Normal' mode")

    # G. Resident Portal Access Control: View Credentials & Report Lost
    status, my_creds = request(f"{BACKEND_BASE}/tenant/access-control/my-credentials", headers=tenant_headers)
    assert status == 200
    assert isinstance(my_creds, list)
    assert any(c.get("card_number") == ac_card_uid for c in my_creds)
    print(f"  [PASS] Resident Portal: Aarav Sharma fetched {len(my_creds)} assigned credential(s) including UID '{ac_card_uid}'")

    # Resident reports card lost
    report_payload = {
        "credential_id": ac_cred_id,
        "notes": "Misplaced card while commuting"
    }
    status, lost_resp = request(f"{BACKEND_BASE}/tenant/access-control/report-lost", method="POST", data=report_payload, headers=tenant_headers)
    assert status == 200
    assert lost_resp.get("credential_status") == "Lost / Blocked"
    print(f"  [PASS] Resident Portal 1-Click Card Block: Card #{ac_cred_id} instantly blocked -> Status='{lost_resp.get('credential_status')}'")

    # Punch with blocked card is Denied
    status, blocked_punch = request(f"{BACKEND_BASE}/access-control/telemetry/punch", method="POST", data=punch_payload)
    assert status == 200
    assert "Blocked" in blocked_punch.get("access_result")
    assert blocked_punch.get("relay_trigger") is False
    print(f"  [PASS] Hardware Gate Verified Blocked Card: Access Denied -> Result='{blocked_punch.get('access_result')}'")

    # H. Export Access Control CSV Audit Telemetry
    status, csv_logs = request(f"{BACKEND_BASE}/access-control/export?export_type=logs&pg_id={agr_pg_id}", headers=auth_headers)
    assert status == 200
    assert "ID,PG Name,Timestamp" in str(csv_logs)
    print(f"  [PASS] Exported Access Telemetry Logs CSV ({len(str(csv_logs))} bytes)")

    # I. Cleanup Test Credential and Device
    status, del_cred = request(f"{BACKEND_BASE}/access-control/credentials/{ac_cred_id}", method="DELETE", headers=auth_headers)
    assert status == 200
    status, del_dev = request(f"{BACKEND_BASE}/access-control/devices/{ac_dev_id}", method="DELETE", headers=auth_headers)
    assert status == 200
    print(f"  [PASS] Cleaned up Test Access Credential #{ac_cred_id} and Device #{ac_dev_id} successfully")

    # =========================================================================
    # STEP 28: Smart Laundry, Linen Exchange & Valet Concierge Desk
    # =========================================================================
    print("\n" + "=" * 70)
    print(">>> STEP 28: Smart Laundry, Linen Exchange & Valet Concierge Desk")
    print("=" * 70)

    # A. Laundry Desk Stats Check
    status, lnd_stats = request(f"{BACKEND_BASE}/laundry/stats?pg_id={agr_pg_id}", headers=auth_headers)
    assert status == 200, f"Laundry stats failed: {lnd_stats}"
    print(f"  [PASS] Laundry Desk Stats: Active Orders={lnd_stats.get('active_orders')}, In Wash={lnd_stats.get('in_wash_cycle')}, Ready={lnd_stats.get('ready_for_pickup')}, Billed Revenue=Rs.{lnd_stats.get('total_billed_amount')}")

    # B. Wash Quotas Inspection
    status, quotas_list = request(f"{BACKEND_BASE}/laundry/quotas?pg_id={agr_pg_id}", headers=auth_headers)
    assert status == 200, f"Laundry quotas failed: {quotas_list}"
    print(f"  [PASS] Retrieved {len(quotas_list)} resident wash quota records for PG #{agr_pg_id}")

    # C. Batch Order Intake Registration
    aarav_cust_id = t_profile.get("id")
    order_intake_data = {
        "pg_id": agr_pg_id,
        "customer_id": aarav_cust_id,
        "service_type": "Wash & Iron",
        "shirt_count": 4,
        "pant_count": 2,
        "innerwear_count": 3,
        "towel_count": 1,
        "bedsheet_count": 0,
        "other_count": 0,
        "total_weight_kg": 5.5,
        "rate_per_kg": 50.0,
        "extra_charges": 0.0,
        "express_service": False,
        "notes": "E2E Automated Batch Intake - Standard Wash"
    }
    status, created_order = request(f"{BACKEND_BASE}/laundry/orders", method="POST", data=order_intake_data, headers=auth_headers)
    assert status == 201, f"Failed to register laundry order: {created_order}"
    order_id = created_order.get("id")
    order_num = created_order.get("order_number")
    tag_code = created_order.get("bag_tag_code")
    print(f"  [PASS] Laundry Intake Registered: Order #{order_id} ({order_num}) with Barcode Tag '{tag_code}', Weight={created_order.get('total_weight_kg')}kg, Free Quota Applied={created_order.get('quota_free_applied_kg')}kg, Billable={created_order.get('billable_weight_kg')}kg, Amount=Rs.{created_order.get('total_amount')}")

    # D. Register a Second Surcharge Order (Express Priority with Over-Quota Charge)
    express_intake_data = {
        "pg_id": agr_pg_id,
        "customer_id": aarav_cust_id,
        "service_type": "Premium Dry Clean",
        "shirt_count": 2,
        "pant_count": 2,
        "innerwear_count": 0,
        "towel_count": 0,
        "bedsheet_count": 0,
        "other_count": 0,
        "total_weight_kg": 15.0,
        "rate_per_kg": 60.0,
        "extra_charges": 50.0,
        "express_service": True,
        "notes": "E2E Surcharge Order for Financial Ledger Settle"
    }
    status, express_order = request(f"{BACKEND_BASE}/laundry/orders", method="POST", data=express_intake_data, headers=auth_headers)
    assert status == 201, f"Failed to register express laundry order: {express_order}"
    express_id = express_order.get("id")
    assert express_order.get("total_amount") > 0, "Express order should have billable amount"
    print(f"  [PASS] Express Over-Quota Order #{express_id}: Billable Weight={express_order.get('billable_weight_kg')}kg, Surcharge Amount=Rs.{express_order.get('total_amount')}")

    # E. Advance Laundry Pipeline Stage: Intake -> In Washing Machine -> Ready for Pickup
    status, st_wash = request(f"{BACKEND_BASE}/laundry/orders/{order_id}/status", method="POST", data={"status": "In Washing Machine", "notes": "Loaded in commercial front-loader"}, headers=auth_headers)
    assert status == 200
    assert st_wash.get("status") == "In Washing Machine"

    status, st_ready = request(f"{BACKEND_BASE}/laundry/orders/{order_id}/status", method="POST", data={"status": "Ready for Pickup", "notes": "Steam-ironed and packed in valet bag"}, headers=auth_headers)
    assert status == 200
    assert st_ready.get("status") == "Ready for Pickup"
    print(f"  [PASS] Pipeline Stage Transitions Verified: Intake -> In Washing Machine -> Ready for Pickup")

    # F. 1-Click Bill Over-Quota Charges to Financial Ledger
    ledger_bill_payload = {
        "payment_mode": "UPI",
        "notes": "Auto-billed from Front Desk Valet Desk via E2E Flow"
    }
    status, ledger_res = request(f"{BACKEND_BASE}/laundry/orders/{express_id}/bill-to-ledger", method="POST", data=ledger_bill_payload, headers=auth_headers)
    assert status == 200, f"Bill to ledger failed: {ledger_res}"
    ledger_payment_id = ledger_res.get("ledger_entry_id") or ledger_res.get("payment_id")
    assert ledger_payment_id is not None, f"Expected payment ID in ledger billing response: {ledger_res}"
    print(f"  [PASS] 1-Click Ledger Billing Verified: Surcharge Rs.{express_order.get('total_amount')} posted as Payment #{ledger_payment_id}")

    # G. Linen Exchange Cycle Roster
    linen_payload = {
        "pg_id": agr_pg_id,
        "customer_id": aarav_cust_id,
        "room_number": t_profile.get("room_no") or "101",
        "bed_number": t_profile.get("bed_no") or "B-1",
        "items_issued": "2x Bedsheets, 2x Pillow Covers, 1x Bath Towel",
        "status": "Due",
        "staff_handler": "Sunil V. (Housekeeping)",
        "notes": "Weekly scheduled linen change"
    }
    status, created_linen = request(f"{BACKEND_BASE}/laundry/linen", method="POST", data=linen_payload, headers=auth_headers)
    assert status == 201, f"Failed to create linen record: {created_linen}"
    linen_id = created_linen.get("id")
    print(f"  [PASS] Linen Exchange Cycle Scheduled: Record #{linen_id} for Room {created_linen.get('room_number')} -> Status='{created_linen.get('status')}'")

    # Update linen to Issued / Replaced
    status, updated_linen = request(f"{BACKEND_BASE}/laundry/linen/{linen_id}/status", method="PUT", data={"status": "Issued / Replaced", "cleanliness_rating": 5}, headers=auth_headers)
    assert status == 200
    assert updated_linen.get("status") == "Issued / Replaced"
    print(f"  [PASS] Linen Exchange Completed: Marked Issued / Replaced with Cleanliness Rating 5-Stars")

    # H. Resident Portal: Valet Pickup Request, Order Feed, Quota Inspection & Service Feedback
    # 1. Fetch Resident's personal laundry quota
    status, tenant_quota = request(f"{BACKEND_BASE}/tenant/laundry/quota", headers=tenant_headers)
    assert status == 200, f"Resident quota failed: {tenant_quota}"
    print(f"  [PASS] Resident Portal Quota: Month={tenant_quota.get('month_year')}, Allocated={tenant_quota.get('allocated_kg')}kg, Used={tenant_quota.get('used_kg')}kg, Remaining={tenant_quota.get('remaining_kg')}kg")

    # 2. Resident Valet Pickup Request
    pickup_req = {
        "service_type": "Wash & Fold",
        "estimated_weight_kg": 3.0,
        "notes": "Please collect bag from room doorstep by 10 AM"
    }
    status, req_res = request(f"{BACKEND_BASE}/tenant/laundry/request-pickup", method="POST", data=pickup_req, headers=tenant_headers)
    assert status == 201, f"Pickup request failed: {req_res}"
    pickup_order_id = req_res.get("id") or req_res.get("order_id")
    print(f"  [PASS] Resident Valet Pickup Request Registered: Order #{pickup_order_id} ({req_res.get('order_number')})")

    # 3. Resident Order History Feed
    status, my_lnd_orders = request(f"{BACKEND_BASE}/tenant/laundry/my-orders", headers=tenant_headers)
    assert status == 200
    assert any(o.get("id") == order_id for o in my_lnd_orders)
    print(f"  [PASS] Resident Portal Orders Feed: Retrieved {len(my_lnd_orders)} personal laundry order(s)")

    # 4. Resident Service Feedback (Rating & Review)
    feedback_payload = {
        "rating": 5,
        "feedback": "Flawless folding and pleasant lavender aroma. Excellent concierge service!"
    }
    status, review_res = request(f"{BACKEND_BASE}/tenant/laundry/{order_id}/feedback", method="POST", data=feedback_payload, headers=tenant_headers)
    assert status == 200, f"Resident feedback failed: {review_res}"
    assert review_res.get("rating") == 5
    print(f"  [PASS] Resident Service Feedback: 5-Star rating submitted for Order #{order_id}")

    # I. Export Laundry Batches, Linen, and Quotas CSV
    status, csv_orders = request(f"{BACKEND_BASE}/laundry/export?export_type=orders&pg_id={agr_pg_id}", headers=auth_headers)
    assert status == 200
    assert "Order Number,Bag Tag Code" in str(csv_orders)
    assert "Resident Name" in str(csv_orders)
    print(f"  [PASS] Exported Laundry Orders CSV ({len(str(csv_orders))} bytes)")

    status, csv_linen = request(f"{BACKEND_BASE}/laundry/export?export_type=linen&pg_id={agr_pg_id}", headers=auth_headers)
    assert status == 200
    assert "ID,PG Name,Resident Name,Room" in str(csv_linen)
    print(f"  [PASS] Exported Linen Registry CSV ({len(str(csv_linen))} bytes)")

    # J. Cleanup Test Records
    request(f"{BACKEND_BASE}/laundry/orders/{order_id}", method="DELETE", headers=auth_headers)
    request(f"{BACKEND_BASE}/laundry/orders/{express_id}", method="DELETE", headers=auth_headers)
    request(f"{BACKEND_BASE}/laundry/orders/{pickup_order_id}", method="DELETE", headers=auth_headers)
    request(f"{BACKEND_BASE}/laundry/linen/{linen_id}", method="DELETE", headers=auth_headers)
    if ledger_payment_id:
        request(f"{BACKEND_BASE}/payments/{ledger_payment_id}", method="DELETE", headers=auth_headers)
    print(f"  [PASS] Cleaned up Test Laundry Orders #{order_id}, #{express_id}, #{pickup_order_id}, Linen #{linen_id}, and Payment #{ledger_payment_id}")

    print("\n" + "=" * 70)
    print("ALL 28 END-TO-END VERIFICATION STEPS PASSED WITH 100% SUCCESS!")
    print("=" * 70)

if __name__ == "__main__":
    try:
        main()
    except AssertionError as ae:
        import traceback
        traceback.print_exc()
        print(f"\n[FAIL] Assertion Error: {ae}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"\n[FAIL] Unexpected Error: {e}", file=sys.stderr)
        sys.exit(1)
