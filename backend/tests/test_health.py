"""Tests for GET /api/v1/health."""

from fastapi.testclient import TestClient


def test_health_endpoint_returns_ok(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database_status"] == "connected"
    assert body["recording_count"] == 0
    assert "http://localhost:8080" in body["allowed_demo_origins"]
