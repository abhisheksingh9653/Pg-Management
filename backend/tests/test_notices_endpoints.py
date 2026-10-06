import pytest


def test_notices_crud_workflow(client, auth_headers):
    # 1. Create a PG for scoping
    pg_res = client.post(
        "/api/pgs",
        json={
            "name": "Notice Test PG",
            "city": "Bengaluru",
            "address": "Electronic City",
            "contact_number": "9887766554",
            "status": "active",
        },
        headers=auth_headers,
    )
    assert pg_res.status_code == 201
    pg_id = pg_res.json()["id"]

    # 2. Create a global notice (pg_id=None)
    global_notice = {
        "pg_id": None,
        "title": "Monthly General Maintenance Notice",
        "message": "Routine building maintenance scheduled for this coming Saturday.",
        "category": "Maintenance",
        "priority": "Important",
        "is_pinned": True,
    }
    create_res = client.post("/api/notices", json=global_notice, headers=auth_headers)
    assert create_res.status_code == 201
    notice_data = create_res.json()
    notice_id = notice_data["id"]
    assert notice_data["title"] == global_notice["title"]
    assert notice_data["pg_name"] == "All Properties"
    assert notice_data["is_pinned"] is True

    # 3. Create a property-specific notice
    prop_notice = {
        "pg_id": pg_id,
        "title": "Water Tank Cleaning Notice",
        "message": "Water supply will be suspended between 10am and 1pm.",
        "category": "Maintenance",
        "priority": "Urgent",
        "is_pinned": False,
    }
    prop_res = client.post("/api/notices", json=prop_notice, headers=auth_headers)
    assert prop_res.status_code == 201
    assert prop_res.json()["pg_id"] == pg_id

    # 4. List notices with filters
    list_res = client.get("/api/notices", headers=auth_headers)
    assert list_res.status_code == 200
    all_notices = list_res.json()
    assert len(all_notices) >= 2
    # Verify pinned notices appear first
    assert all_notices[0]["is_pinned"] is True

    # Filter by category
    filter_res = client.get("/api/notices?category=Maintenance", headers=auth_headers)
    assert filter_res.status_code == 200
    assert all(n["category"] == "Maintenance" for n in filter_res.json())

    # Filter by priority
    urgent_res = client.get("/api/notices?priority=Urgent", headers=auth_headers)
    assert urgent_res.status_code == 200
    assert any(n["priority"] == "Urgent" for n in urgent_res.json())

    # 5. Get notice by ID
    get_res = client.get(f"/api/notices/{notice_id}", headers=auth_headers)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == notice_id

    # 6. Update notice (unpin and update title)
    update_res = client.put(
        f"/api/notices/{notice_id}",
        json={"title": "Updated Maintenance Notice Title", "is_pinned": False},
        headers=auth_headers,
    )
    assert update_res.status_code == 200
    assert update_res.json()["title"] == "Updated Maintenance Notice Title"
    assert update_res.json()["is_pinned"] is False

    # 7. Delete notice
    del_res = client.delete(f"/api/notices/{notice_id}", headers=auth_headers)
    assert del_res.status_code == 200

    # 8. Verify notice is gone
    get_deleted = client.get(f"/api/notices/{notice_id}", headers=auth_headers)
    assert get_deleted.status_code == 404
