"""
Tests for Milestone 27: Biometric, RFID Keycard & Smart Turnstile Access Control Desk
Verifies physical security devices, credential management, telemetry punch processing,
automated curfew lockout, emergency lockdowns, resident portal lost card reporting, and CSV exports.
"""

from datetime import datetime, date, timezone
import pytest
from starlette.testclient import TestClient

from app.models.customer import Customer
from app.models.pg import PG
from app.models.user import User
from app.models.access_control import AccessDevice, AccessCredential, AccessLog


@pytest.fixture
def access_control_setup(client: TestClient, db_session, auth_headers):
    # Create PG
    pg_res = client.post(
        "/api/pgs",
        json={
            "name": "Titan Security PG",
            "city": "Bengaluru",
            "address": "12 Tech Park Avenue, Electronic City",
            "contact_number": "9876500001",
            "status": "active",
        },
        headers=auth_headers,
    )
    assert pg_res.status_code == 201
    pg_id = pg_res.json()["id"]

    # Create Resident Customer
    cust_res = client.post(
        "/api/customers",
        json={
            "pg_id": pg_id,
            "name": "Rohan Deshmukh",
            "phone": "9988776655",
            "room_no": "204",
            "bed_no": "Bed-A",
            "joining_date": str(date.today()),
            "monthly_rent": 8500.0,
            "security_deposit": 10000.0,
        },
        headers=auth_headers,
    )
    assert cust_res.status_code == 201
    customer_id = cust_res.json()["id"]

    # Login as tenant
    t_login = client.post(
        "/api/tenant/login",
        json={"phone": "9988776655", "pin": "6655"},
    )
    assert t_login.status_code == 200
    tenant_token = t_login.json()["access_token"]
    tenant_headers = {"Authorization": f"Bearer {tenant_token}"}

    return {
        "pg_id": pg_id,
        "customer_id": customer_id,
        "tenant_headers": tenant_headers,
    }


def test_access_control_stats(client: TestClient, access_control_setup, auth_headers):
    pg_id = access_control_setup["pg_id"]

    res = client.get(f"/api/access-control/stats?pg_id={pg_id}", headers=auth_headers)
    assert res.status_code == 200
    data = res.json()
    assert "total_devices" in data
    assert "online_devices" in data
    assert "active_credentials" in data
    assert "today_punches" in data
    assert "today_entries" in data
    assert "today_exits" in data
    assert "security_alerts" in data
    assert "curfew_lockouts_today" in data


def test_access_devices_crud(client: TestClient, access_control_setup, auth_headers):
    pg_id = access_control_setup["pg_id"]

    # 1. Create Device
    create_payload = {
        "pg_id": pg_id,
        "device_name": "Main Gate North Turnstile",
        "device_code": "DEV-TEST-001",
        "device_type": "Turnstile",
        "location": "North Lobby Entrance",
        "ip_address": "192.168.1.101",
        "status": "Online",
        "direction_mode": "Bi-directional",
        "curfew_lockout_enabled": True,
        "curfew_start_time": "22:30",
        "curfew_end_time": "06:00",
        "emergency_override": "Normal",
    }
    create_res = client.post("/api/access-control/devices", json=create_payload, headers=auth_headers)
    assert create_res.status_code == 201
    dev = create_res.json()
    assert dev["device_name"] == "Main Gate North Turnstile"
    assert dev["device_code"] == "DEV-TEST-001"
    dev_id = dev["id"]

    # 2. List Devices with Filter
    list_res = client.get(f"/api/access-control/devices?pg_id={pg_id}&status=Online", headers=auth_headers)
    assert list_res.status_code == 200
    devices = list_res.json()
    assert any(d["id"] == dev_id for d in devices)

    # Search filter
    search_res = client.get(f"/api/access-control/devices?pg_id={pg_id}&search=North", headers=auth_headers)
    assert search_res.status_code == 200
    assert len(search_res.json()) >= 1

    # 3. Get Device By ID
    get_res = client.get(f"/api/access-control/devices/{dev_id}", headers=auth_headers)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == dev_id

    # 4. Update Device
    update_res = client.put(
        f"/api/access-control/devices/{dev_id}",
        json={"location": "North Lobby Gate B", "status": "Maintenance"},
        headers=auth_headers,
    )
    assert update_res.status_code == 200
    assert update_res.json()["location"] == "North Lobby Gate B"
    assert update_res.json()["status"] == "Maintenance"

    # 5. Delete Device
    del_res = client.delete(f"/api/access-control/devices/{dev_id}", headers=auth_headers)
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "success"

    # Confirm 404
    check_res = client.get(f"/api/access-control/devices/{dev_id}", headers=auth_headers)
    assert check_res.status_code == 404


def test_access_credentials_lifecycle(client: TestClient, access_control_setup, auth_headers):
    pg_id = access_control_setup["pg_id"]
    cust_id = access_control_setup["customer_id"]

    # 1. Create Credential
    cred_payload = {
        "pg_id": pg_id,
        "customer_id": cust_id,
        "holder_name": "Rohan Deshmukh",
        "credential_type": "RFID Card",
        "card_number": "RFID-TEST-88991",
        "status": "Active",
        "access_tier": "Standard Resident",
        "curfew_exempt": False,
        "allowed_floors": "2nd Floor, Ground",
        "notes": "Issued at onboarding",
    }
    create_res = client.post("/api/access-control/credentials", json=cred_payload, headers=auth_headers)
    assert create_res.status_code == 201
    cred = create_res.json()
    assert cred["card_number"] == "RFID-TEST-88991"
    assert cred["holder_name"] == "Rohan Deshmukh"
    cred_id = cred["id"]

    # 2. List Credentials with Filter
    list_res = client.get(f"/api/access-control/credentials?pg_id={pg_id}&status=Active", headers=auth_headers)
    assert list_res.status_code == 200
    assert any(c["id"] == cred_id for c in list_res.json())

    # 3. Get Credential
    get_res = client.get(f"/api/access-control/credentials/{cred_id}", headers=auth_headers)
    assert get_res.status_code == 200
    assert get_res.json()["card_number"] == "RFID-TEST-88991"

    # 4. Update Credential (mark lost/blocked)
    update_res = client.put(
        f"/api/access-control/credentials/{cred_id}",
        json={"status": "Lost / Blocked", "notes": "Reported lost by resident"},
        headers=auth_headers,
    )
    assert update_res.status_code == 200
    assert update_res.json()["status"] == "Lost / Blocked"

    # 5. Delete Credential
    del_res = client.delete(f"/api/access-control/credentials/{cred_id}", headers=auth_headers)
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "success"


def test_telemetry_punch_granted_and_denied(client: TestClient, access_control_setup, auth_headers):
    pg_id = access_control_setup["pg_id"]
    cust_id = access_control_setup["customer_id"]

    # 1. Setup online device with curfew that won't trigger (start=01:00, end=01:01, or curfew_lockout_enabled=False)
    dev_res = client.post(
        "/api/access-control/devices",
        json={
            "pg_id": pg_id,
            "device_name": "Lobby Turnstile Alpha",
            "device_code": "DEV-PUNCH-001",
            "device_type": "Turnstile",
            "location": "Main Entrance",
            "status": "Online",
            "direction_mode": "Bi-directional",
            "curfew_lockout_enabled": False,
        },
        headers=auth_headers,
    )
    assert dev_res.status_code == 201

    # 2. Create Active Credential
    cred_res = client.post(
        "/api/access-control/credentials",
        json={
            "pg_id": pg_id,
            "customer_id": cust_id,
            "holder_name": "Rohan Deshmukh",
            "credential_type": "RFID Card",
            "card_number": "RFID-PASS-1001",
            "status": "Active",
            "access_tier": "Standard Resident",
            "curfew_exempt": False,
        },
        headers=auth_headers,
    )
    assert cred_res.status_code == 201
    cred_id = cred_res.json()["id"]

    # 3. Punch with valid card -> Granted
    punch_res = client.post(
        "/api/access-control/telemetry/punch",
        json={
            "device_code": "DEV-PUNCH-001",
            "raw_card_uid": "RFID-PASS-1001",
            "direction": "Entry",
        },
    )
    assert punch_res.status_code == 200
    punch_data = punch_res.json()
    assert punch_data["access_result"] == "Granted"
    assert punch_data["relay_trigger"] is True
    assert punch_data["unlock_duration_seconds"] == 5
    assert punch_data["holder_name"] == "Rohan Deshmukh"

    # 4. Punch with unknown card -> Denied - Unrecognized Credential
    unknown_res = client.post(
        "/api/access-control/telemetry/punch",
        json={
            "device_code": "DEV-PUNCH-001",
            "raw_card_uid": "UNKNOWN-CARD-9999",
            "direction": "Entry",
        },
    )
    assert unknown_res.status_code == 200
    assert unknown_res.json()["access_result"] == "Denied - Unrecognized Credential"
    assert unknown_res.json()["relay_trigger"] is False

    # 5. Punch with blocked card -> Denied - Lost / Blocked Card
    client.put(
        f"/api/access-control/credentials/{cred_id}",
        json={"status": "Lost / Blocked"},
        headers=auth_headers,
    )
    blocked_res = client.post(
        "/api/access-control/telemetry/punch",
        json={
            "device_code": "DEV-PUNCH-001",
            "raw_card_uid": "RFID-PASS-1001",
            "direction": "Entry",
        },
    )
    assert blocked_res.status_code == 200
    assert "Blocked" in blocked_res.json()["access_result"]
    assert blocked_res.json()["relay_trigger"] is False


def test_telemetry_punch_curfew_lockout(client: TestClient, access_control_setup, auth_headers):
    pg_id = access_control_setup["pg_id"]
    cust_id = access_control_setup["customer_id"]

    # Setup device with 24h curfew: 00:00 to 23:59
    dev_res = client.post(
        "/api/access-control/devices",
        json={
            "pg_id": pg_id,
            "device_name": "Night Curfew Gate",
            "device_code": "DEV-CURFEW-001",
            "device_type": "RFID Door Lock",
            "location": "Rear Night Gate",
            "status": "Online",
            "direction_mode": "Bi-directional",
            "curfew_lockout_enabled": True,
            "curfew_start_time": "00:00",
            "curfew_end_time": "23:59",
        },
        headers=auth_headers,
    )
    assert dev_res.status_code == 201

    # Active non-exempt card
    cred_res = client.post(
        "/api/access-control/credentials",
        json={
            "pg_id": pg_id,
            "customer_id": cust_id,
            "holder_name": "Rohan Deshmukh",
            "credential_type": "Biometric Fingerprint",
            "card_number": "BIO-CURFEW-2002",
            "status": "Active",
            "access_tier": "Standard Resident",
            "curfew_exempt": False,
        },
        headers=auth_headers,
    )
    assert cred_res.status_code == 201
    cred_id = cred_res.json()["id"]

    # Entry punch during curfew -> Curfew Lockout
    curfew_punch = client.post(
        "/api/access-control/telemetry/punch",
        json={
            "device_code": "DEV-CURFEW-001",
            "raw_card_uid": "BIO-CURFEW-2002",
            "direction": "Entry",
        },
    )
    assert curfew_punch.status_code == 200
    curfew_data = curfew_punch.json()
    assert curfew_data["access_result"] == "Denied - Curfew Lockout"
    assert curfew_data["relay_trigger"] is False
    assert "curfew" in curfew_data["message"].lower()

    # Make credential curfew exempt -> Granted
    client.put(
        f"/api/access-control/credentials/{cred_id}",
        json={"curfew_exempt": True},
        headers=auth_headers,
    )
    exempt_punch = client.post(
        "/api/access-control/telemetry/punch",
        json={
            "device_code": "DEV-CURFEW-001",
            "raw_card_uid": "BIO-CURFEW-2002",
            "direction": "Entry",
        },
    )
    assert exempt_punch.status_code == 200
    assert exempt_punch.json()["access_result"] == "Granted"
    assert exempt_punch.json()["relay_trigger"] is True


def test_emergency_override_and_lockdown(client: TestClient, access_control_setup, auth_headers):
    pg_id = access_control_setup["pg_id"]
    cust_id = access_control_setup["customer_id"]

    dev_res = client.post(
        "/api/access-control/devices",
        json={
            "pg_id": pg_id,
            "device_name": "West Exit Turnstile",
            "device_code": "DEV-EMERGENCY-01",
            "device_type": "Turnstile",
            "location": "West Emergency Corridor",
            "status": "Online",
            "direction_mode": "Bi-directional",
            "curfew_lockout_enabled": False,
        },
        headers=auth_headers,
    )
    assert dev_res.status_code == 201
    dev_id = dev_res.json()["id"]

    cred_res = client.post(
        "/api/access-control/credentials",
        json={
            "pg_id": pg_id,
            "customer_id": cust_id,
            "holder_name": "Rohan Deshmukh",
            "credential_type": "RFID Card",
            "card_number": "RFID-EMERG-3003",
            "status": "Active",
            "access_tier": "Standard Resident",
        },
        headers=auth_headers,
    )
    assert cred_res.status_code == 201

    # 1. Trigger Lockdown
    lockdown_res = client.post(
        "/api/access-control/emergency-override",
        json={
            "override_mode": "Lockdown",
            "device_ids": [dev_id],
            "notes": "Security protocol alpha drill",
        },
        headers=auth_headers,
    )
    assert lockdown_res.status_code == 200
    assert "Lockdown" in lockdown_res.json()["message"]

    # Entry attempt during Lockdown -> Denied
    punch_lock = client.post(
        "/api/access-control/telemetry/punch",
        json={
            "device_code": "DEV-EMERGENCY-01",
            "raw_card_uid": "RFID-EMERG-3003",
            "direction": "Entry",
        },
    )
    assert punch_lock.status_code == 200
    assert "Lockdown" in punch_lock.json()["access_result"]
    assert punch_lock.json()["relay_trigger"] is False

    # 2. Trigger Fire Safety Free Exit
    fire_res = client.post(
        "/api/access-control/emergency-override",
        json={
            "override_mode": "Fire Safety Free Exit",
            "device_ids": [dev_id],
            "notes": "Evacuation test",
        },
        headers=auth_headers,
    )
    assert fire_res.status_code == 200

    # Exit during fire safety -> Granted unconditionally
    punch_fire = client.post(
        "/api/access-control/telemetry/punch",
        json={
            "device_code": "DEV-EMERGENCY-01",
            "raw_card_uid": "ANY-CARD-000",
            "direction": "Exit",
        },
    )
    assert punch_fire.status_code == 200
    assert punch_fire.json()["access_result"] == "Granted"
    assert punch_fire.json()["relay_trigger"] is True

    # 3. Reset to Normal
    reset_res = client.post(
        "/api/access-control/emergency-override",
        json={
            "override_mode": "Normal",
            "device_ids": [dev_id],
            "notes": "Drill concluded",
        },
        headers=auth_headers,
    )
    assert reset_res.status_code == 200


def test_access_control_csv_export_and_logs(client: TestClient, access_control_setup, auth_headers):
    pg_id = access_control_setup["pg_id"]

    # Fetch logs list
    logs_res = client.get(f"/api/access-control/logs?pg_id={pg_id}", headers=auth_headers)
    assert logs_res.status_code == 200
    assert isinstance(logs_res.json(), list)

    # Fetch CSV export
    csv_res = client.get(f"/api/access-control/export?pg_id={pg_id}", headers=auth_headers)
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers.get("content-type", "")
    assert "ID,PG Name,Timestamp" in csv_res.text


def test_tenant_access_control_workflow(client: TestClient, access_control_setup, auth_headers):
    pg_id = access_control_setup["pg_id"]
    cust_id = access_control_setup["customer_id"]
    tenant_headers = access_control_setup["tenant_headers"]

    # Create credential for this resident
    cred_res = client.post(
        "/api/access-control/credentials",
        json={
            "pg_id": pg_id,
            "customer_id": cust_id,
            "holder_name": "Rohan Deshmukh",
            "credential_type": "RFID Card",
            "card_number": "RFID-MYKEY-5555",
            "status": "Active",
            "access_tier": "Standard Resident",
        },
        headers=auth_headers,
    )
    assert cred_res.status_code == 201
    cred_id = cred_res.json()["id"]

    # 1. Resident views credentials
    my_creds = client.get("/api/tenant/access-control/my-credentials", headers=tenant_headers)
    assert my_creds.status_code == 200
    creds_list = my_creds.json()
    assert any(c["card_number"] == "RFID-MYKEY-5555" for c in creds_list)

    # 2. Resident views access logs
    my_logs = client.get("/api/tenant/access-control/my-logs", headers=tenant_headers)
    assert my_logs.status_code == 200
    assert isinstance(my_logs.json(), list)

    # 3. Resident reports card lost
    lost_res = client.post(
        "/api/tenant/access-control/report-lost",
        json={"credential_id": cred_id, "notes": "Left card in cafeteria"},
        headers=tenant_headers,
    )
    assert lost_res.status_code == 200
    assert lost_res.json()["credential_status"] == "Lost / Blocked"

    # Confirm status in admin list
    adm_get = client.get(f"/api/access-control/credentials/{cred_id}", headers=auth_headers)
    assert adm_get.status_code == 200
    assert adm_get.json()["status"] == "Lost / Blocked"
