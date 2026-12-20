"""End-to-end API integration tests covering citizen, admin, RBAC, upload safety, and mock AI."""


def _login_admin(client) -> None:
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@test.local", "password": "TestPass123!"},
    )
    assert res.status_code == 200


def test_health_endpoints(client):
    assert client.get("/api/v1/health/live").status_code == 200
    assert client.get("/api/v1/health/ready").status_code == 200


def test_full_citizen_to_admin_lifecycle(client, sample_jpeg_bytes):
    # 1. Citizen submits valid report
    create = client.post(
        "/api/v1/reports",
        files={"photo": ("pothole.jpg", sample_jpeg_bytes, "image/jpeg")},
        data={
            "category": "pothole",
            "description": "Large pothole near college main gate",
            "latitude": "17.4435",
            "longitude": "78.3772",
            "location_label": "College Gate",
            "consent_accepted": "true",
        },
        headers={"Idempotency-Key": "idem-001"},
    )
    assert create.status_code == 201, create.text
    body = create.json()
    code = body["ticket_code"]
    token = body["tracking_token"]
    report_id = body["id"]

    # Idempotent replay returns same ticket code
    replay = client.post(
        "/api/v1/reports",
        files={"photo": ("pothole.jpg", sample_jpeg_bytes, "image/jpeg")},
        data={
            "category": "pothole",
            "description": "Large pothole near college main gate",
            "latitude": "17.4435",
            "longitude": "78.3772",
            "consent_accepted": "true",
        },
        headers={"Idempotency-Key": "idem-001"},
    )
    assert replay.status_code == 201
    assert replay.json()["ticket_code"] == code

    # 2. Unauthorized tracking denied
    assert client.get(f"/api/v1/reports/{code}").status_code == 401
    assert (
        client.get(f"/api/v1/reports/{code}", headers={"X-Tracking-Token": "wrong"}).status_code
        == 401
    )

    # 3. Authorized citizen tracking works + mock AI clearly labeled
    track = client.get(f"/api/v1/reports/{code}", headers={"X-Tracking-Token": token})
    assert track.status_code == 200
    t_body = track.json()
    assert t_body["latest_prediction"]["mode"] == "mock"
    assert t_body["latest_prediction"]["model_version"] == "mock-v0"

    # Signed media URL serves image safely
    media_url = t_body["media"][0]["url"]
    img_res = client.get(media_url)
    assert img_res.status_code == 200
    assert img_res.headers["content-type"] == "image/jpeg"
    assert client.get(media_url + "tampered").status_code == 403

    # 4. Admin endpoints blocked without auth
    assert client.get("/api/v1/admin/reports").status_code == 401

    # 5. Admin logs in, filters, edits category, transitions status
    _login_admin(client)
    queue = client.get("/api/v1/admin/reports?category=pothole")
    assert queue.status_code == 200
    assert queue.json()["total"] == 1

    # Invalid transition (submitted -> resolved) fails with 409
    bad_tx = client.patch(
        f"/api/v1/admin/reports/{report_id}/status",
        data={"new_status": "resolved", "note": "skipping steps"},
    )
    assert bad_tx.status_code == 409

    # Category override is audited while preserving user_category
    ov = client.patch(
        f"/api/v1/admin/reports/{report_id}",
        json={"category": "water_leak", "reason": "Confirmed drain collapse"},
    )
    assert ov.status_code == 200
    assert ov.json()["category"] == "water_leak"
    assert ov.json()["user_category"] == "pothole"
    assert len(ov.json()["audit_logs"]) >= 1

    # Valid transitions: submitted -> assigned -> in_progress -> resolved
    assert (
        client.patch(
            f"/api/v1/admin/reports/{report_id}/status",
            data={"new_status": "assigned", "note": "Sent to crew", "is_public": "true"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/admin/reports/{report_id}/status",
            data={"new_status": "in_progress", "note": "Internal prep", "is_public": "false"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/admin/reports/{report_id}/status",
            data={"new_status": "resolved", "note": "Repair completed", "is_public": "true"},
            files={"evidence": ("done.jpg", sample_jpeg_bytes, "image/jpeg")},
        ).status_code
        == 200
    )

    # Citizen (without admin session cookie) cannot see internal-only notes!
    client.post("/api/v1/auth/logout")
    events = client.get(f"/api/v1/reports/{code}/events", headers={"X-Tracking-Token": token})
    assert events.status_code == 200
    notes = [e["note"] for e in events.json()]
    assert "Internal prep" not in notes
    assert "Repair completed" in notes

    # Citizen requests reopening with reason
    reopen = client.post(
        f"/api/v1/reports/{code}/reopen-request",
        headers={"X-Tracking-Token": token},
        data={"reason": "Patch opened again after rain"},
    )
    assert reopen.status_code == 200
    assert reopen.json()["new_status"] == "reopened"


def test_invalid_file_upload_fails_safely(client):
    res = client.post(
        "/api/v1/reports",
        files={"photo": ("evil.jpg", b"not really a jpeg", "image/jpeg")},
        data={
            "category": "pothole",
            "latitude": "17.44",
            "longitude": "78.37",
            "consent_accepted": "true",
        },
    )
    assert res.status_code == 422


def test_duplicate_candidate_flagged_for_nearby_similar_report(client, sample_jpeg_bytes):
    common = {
        "category": "pothole",
        "description": "Large pothole near college entrance crossing",
        "consent_accepted": "true",
    }
    r1 = client.post(
        "/api/v1/reports",
        files={"photo": ("a.jpg", sample_jpeg_bytes, "image/jpeg")},
        data={**common, "latitude": "17.4435", "longitude": "78.3772"},
    )
    assert r1.status_code == 201

    r2 = client.post(
        "/api/v1/reports",
        files={"photo": ("b.jpg", sample_jpeg_bytes, "image/jpeg")},
        data={**common, "latitude": "17.4436", "longitude": "78.3773"},
    )
    assert r2.status_code == 201
    r2_id = r2.json()["id"]

    _login_admin(client)
    dups = client.get(f"/api/v1/admin/reports/{r2_id}/duplicates")
    assert dups.status_code == 200
    items = dups.json()
    assert len(items) == 1
    assert items[0]["review_state"] == "candidate"
    assert items[0]["distance_m"] < 50.0
