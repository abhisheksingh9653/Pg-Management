"""
Automated End-to-End Simulation Script
Verifies all backend endpoints, authentication flows, and frontend static assets.
"""
import sys
import json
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
    pages = ["login.html", "dashboard.html", "css/style.css", "js/config.js", "js/api.js", "js/payments.js", "js/reports.js", "js/complaints.js", "js/notices.js"]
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

    print("\n" + "=" * 70)
    print("ALL 10 END-TO-END VERIFICATION STEPS PASSED WITH 100% SUCCESS!")
    print("=" * 70)

if __name__ == "__main__":
    try:
        main()
    except AssertionError as ae:
        print(f"\n[FAIL] Assertion Error: {ae}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"\n[FAIL] Unexpected Error: {e}", file=sys.stderr)
        sys.exit(1)
