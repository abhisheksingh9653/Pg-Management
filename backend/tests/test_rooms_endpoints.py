from datetime import date
import pytest
from app.models.customer import Customer
from app.models.room import Room


def test_rooms_crud_workflow(client, auth_headers, test_pg):
    pg_id = test_pg.id

    # 1. Create a Room
    payload = {
        "pg_id": pg_id,
        "room_number": "101-T",
        "floor": "1st Floor",
        "sharing_type": 2,
        "base_rent": 6500.0,
        "has_attached_bathroom": True,
        "has_ac": False,
        "has_balcony": True,
    }
    create_res = client.post("/api/rooms", json=payload, headers=auth_headers)
    assert create_res.status_code == 201
    room_data = create_res.json()
    assert room_data["room_number"] == "101-T"
    assert room_data["floor"] == "1st Floor"
    assert room_data["sharing_type"] == 2
    assert room_data["base_rent"] == 6500.0
    assert room_data["has_attached_bathroom"] is True
    assert room_data["has_balcony"] is True
    room_id = room_data["id"]

    # 2. Duplicate Room Number should fail
    dup_res = client.post("/api/rooms", json=payload, headers=auth_headers)
    assert dup_res.status_code == 400
    assert "already exists" in dup_res.json()["detail"]

    # 3. Retrieve specific room
    get_res = client.get(f"/api/rooms/{room_id}", headers=auth_headers)
    assert get_res.status_code == 200
    assert get_res.json()["room_number"] == "101-T"

    # 4. Update room details
    update_payload = {
        "base_rent": 7000.0,
        "has_ac": True,
    }
    put_res = client.put(f"/api/rooms/{room_id}", json=update_payload, headers=auth_headers)
    assert put_res.status_code == 200
    updated = put_res.json()
    assert updated["base_rent"] == 7000.0
    assert updated["has_ac"] is True
    assert updated["has_balcony"] is True  # preserved

    # 5. List rooms filtered by pg_id
    list_res = client.get(f"/api/rooms?pg_id={pg_id}", headers=auth_headers)
    assert list_res.status_code == 200
    rooms = list_res.json()
    assert any(r["id"] == room_id for r in rooms)

    # 6. Delete vacant room
    del_res = client.delete(f"/api/rooms/{room_id}", headers=auth_headers)
    assert del_res.status_code == 200
    assert "deleted successfully" in del_res.json()["message"]

    # Verify room is gone
    get_again = client.get(f"/api/rooms/{room_id}", headers=auth_headers)
    assert get_again.status_code == 404


def test_room_deletion_blocked_when_occupied(client, auth_headers, test_pg, db_session):
    pg_id = test_pg.id

    # Create room
    create_res = client.post(
        "/api/rooms",
        json={
            "pg_id": pg_id,
            "room_number": "999-OCC",
            "floor": "9th Floor",
            "sharing_type": 1,
            "base_rent": 9000.0,
        },
        headers=auth_headers,
    )
    assert create_res.status_code == 201
    room_id = create_res.json()["id"]

    # Assign an active customer to this room
    cust = Customer(
        name="Occupant Test",
        phone="9998887771",
        email="occupant@test.com",
        room_no="999-OCC",
        bed_no="Bed 1",
        joining_date=date.today(),
        monthly_rent=9000.0,
        security_deposit=18000.0,
        pg_id=pg_id,
        status="active",
    )
    db_session.add(cust)
    db_session.commit()

    # Attempt delete - should be rejected with 400
    del_res = client.delete(f"/api/rooms/{room_id}", headers=auth_headers)
    assert del_res.status_code == 400
    assert "Cannot delete Room" in del_res.json()["detail"]
    assert "active resident" in del_res.json()["detail"]


def test_bulk_generate_rooms(client, auth_headers, test_pg):
    pg_id = test_pg.id

    bulk_payload = {
        "pg_id": pg_id,
        "floor": "3rd Floor",
        "prefix": "30",
        "start_number": 1,
        "count": 4,
        "sharing_type": 2,
        "base_rent": 6200.0,
        "has_attached_bathroom": True,
        "has_ac": False,
        "has_balcony": True,
    }
    gen_res = client.post("/api/rooms/bulk-generate", json=bulk_payload, headers=auth_headers)
    assert gen_res.status_code == 201
    res_data = gen_res.json()
    assert res_data["created_count"] == 4
    assert res_data["skipped_count"] == 0

    # Running again should skip existing and return created_count == 0 without failing
    gen_again = client.post("/api/rooms/bulk-generate", json=bulk_payload, headers=auth_headers)
    assert gen_again.status_code == 201
    assert gen_again.json()["created_count"] == 0
    assert gen_again.json()["skipped_count"] == 4


def test_occupancy_matrix_and_vacancies(client, auth_headers, test_pg, db_session):
    pg_id = test_pg.id

    # Create two rooms: 1-sharing and 2-sharing
    r1_res = client.post(
        "/api/rooms",
        json={"pg_id": pg_id, "room_number": "M-101", "floor": "1st Floor", "sharing_type": 1, "base_rent": 8000.0},
        headers=auth_headers,
    )
    assert r1_res.status_code == 201

    r2_res = client.post(
        "/api/rooms",
        json={"pg_id": pg_id, "room_number": "M-102", "floor": "1st Floor", "sharing_type": 2, "base_rent": 5000.0},
        headers=auth_headers,
    )
    assert r2_res.status_code == 201

    # Add active customer in M-101
    cust = Customer(
        name="Matrix Resident",
        phone="9871112223",
        room_no="M-101",
        bed_no="Bed 1",
        joining_date=date.today(),
        monthly_rent=8000.0,
        security_deposit=16000.0,
        pg_id=pg_id,
        status="active",
    )
    db_session.add(cust)
    db_session.commit()

    # Query occupancy matrix
    matrix_res = client.get(f"/api/rooms/occupancy-matrix?pg_id={pg_id}", headers=auth_headers)
    assert matrix_res.status_code == 200
    matrix = matrix_res.json()

    assert "summary" in matrix
    assert "floors" in matrix
    summary = matrix["summary"]
    assert summary["total_rooms"] >= 2
    assert summary["occupied_beds"] >= 1
    assert summary["vacant_beds"] >= 2
    assert summary["occupancy_rate_percent"] > 0

    # Query vacancies
    vacancies_res = client.get(f"/api/rooms/vacancies?pg_id={pg_id}", headers=auth_headers)
    assert vacancies_res.status_code == 200
    vacancies = vacancies_res.json()
    assert len(vacancies) >= 2
    # Verify M-102 is present in vacancies
    assert any(v["room_number"] == "M-102" for v in vacancies)


def test_resident_room_transfer(client, auth_headers, test_pg, db_session):
    pg_id = test_pg.id

    # Setup Source Room (T-101) and Destination Room (T-102)
    client.post(
        "/api/rooms",
        json={"pg_id": pg_id, "room_number": "T-101", "floor": "Ground Floor", "sharing_type": 1, "base_rent": 7000.0},
        headers=auth_headers,
    )
    client.post(
        "/api/rooms",
        json={"pg_id": pg_id, "room_number": "T-102", "floor": "Ground Floor", "sharing_type": 2, "base_rent": 6000.0},
        headers=auth_headers,
    )

    # Register resident in T-101
    cust = Customer(
        name="Transfer Candidate",
        phone="9988776655",
        room_no="T-101",
        bed_no="Bed 1",
        joining_date=date.today(),
        monthly_rent=7000.0,
        security_deposit=14000.0,
        pg_id=pg_id,
        status="active",
    )
    db_session.add(cust)
    db_session.commit()
    db_session.refresh(cust)
    cust_id = cust.id

    # Execute transfer to T-102, Bed 2, adjusting rent to 6000
    transfer_payload = {
        "customer_id": cust_id,
        "new_pg_id": pg_id,
        "new_room_no": "T-102",
        "new_bed_no": "Bed 2",
        "new_monthly_rent": 6000.0,
        "reason": "Requested bed near window",
    }
    t_res = client.post("/api/rooms/transfer", json=transfer_payload, headers=auth_headers)
    assert t_res.status_code == 200
    t_data = t_res.json()
    assert t_data["new_room_no"] == "T-102"
    assert t_data["new_bed_no"] == "Bed 2"
    assert t_data["monthly_rent"] == 6000.0

    # Verify updated customer in DB
    db_session.refresh(cust)
    assert cust.room_no == "T-102"
    assert cust.bed_no == "Bed 2"
    assert cust.monthly_rent == 6000.0
    assert "Requested bed near window" in (cust.notes or "")

    # Check that T-101 is now vacant
    vacancies_res = client.get(f"/api/rooms/vacancies?pg_id={pg_id}", headers=auth_headers)
    vac_rooms = [v["room_number"] for v in vacancies_res.json()]
    assert "T-101" in vac_rooms
