"""Integration tests for recording CRUD, validation, origin enforcement, and payload caps."""

import json

from fastapi.testclient import TestClient

from tests.conftest import make_valid_recording_payload


def test_create_list_get_delete_recording_lifecycle(client: TestClient) -> None:
    payload = make_valid_recording_payload("rec_lifecycle_01")

    create_resp = client.post("/api/v1/recordings", json=payload)
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["id"] == "rec_lifecycle_01"
    assert created["event_count"] == 2
    assert created["status"] == "completed"

    list_resp = client.get("/api/v1/recordings")
    assert list_resp.status_code == 200
    listed = list_resp.json()
    assert listed["total"] == 1
    assert listed["items"][0]["id"] == "rec_lifecycle_01"

    detail_resp = client.get("/api/v1/recordings/rec_lifecycle_01")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert len(detail["events"]) == 2
    assert detail["events"][1]["parameters"]["value"] == "Laptop"

    delete_resp = client.delete("/api/v1/recordings/rec_lifecycle_01")
    assert delete_resp.status_code == 204

    missing_resp = client.get("/api/v1/recordings/rec_lifecycle_01")
    assert missing_resp.status_code == 404
    assert missing_resp.json()["error"]["code"] == "RECORDING_NOT_FOUND"


def test_recording_requires_user_confirmation(client: TestClient) -> None:
    payload = make_valid_recording_payload("rec_unconfirmed")
    payload["user_confirmed_submission"] = False

    resp = client.post("/api/v1/recordings", json=payload)
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "CONFIRMATION_REQUIRED"


def test_recording_validate_endpoint_accepts_and_reports_stats(client: TestClient) -> None:
    payload = make_valid_recording_payload("rec_dry_run")
    payload["user_confirmed_submission"] = False

    resp = client.post("/api/v1/recordings/validate", json=payload)
    assert resp.status_code == 200
    result = resp.json()
    assert result["valid"] is True
    assert result["valid_event_count"] == 2
    assert result["processing_stats"]["received_events"] == 2


def test_rejects_unauthorized_origin(client: TestClient) -> None:
    payload = make_valid_recording_payload("rec_bad_origin")
    payload["authorized_origin"] = "https://evil.example.com"
    payload["start_url"] = "https://evil.example.com/"

    resp = client.post("/api/v1/recordings", json=payload)
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "UNAUTHORIZED_ORIGIN"


def test_rejects_invalid_event_type(client: TestClient) -> None:
    payload = make_valid_recording_payload("rec_bad_event")
    payload["events"][0]["type"] = "keylogger"

    resp = client.post("/api/v1/recordings", json=payload)
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


def test_rejects_oversized_payload_with_413(client: TestClient) -> None:
    payload = make_valid_recording_payload("rec_oversized")
    payload["description"] = "x" * 40_000
    raw = json.dumps(payload).encode("utf-8")

    resp = client.post(
        "/api/v1/recordings",
        content=raw,
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 413
    assert resp.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"
