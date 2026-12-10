"""Shared pytest fixtures for Echo backend tests."""

from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.main import create_app


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    """Create an isolated FastAPI TestClient backed by a temporary SQLite database."""
    db_file = tmp_path / "test_echo.db"
    settings = Settings(
        app_env="test",
        sqlite_db_path=str(db_file),
        allowed_demo_origins=["http://localhost:8080", "http://127.0.0.1:8080"],
        max_recording_payload_bytes=32_768,
        max_recording_events=50,
    )
    app = create_app(settings=settings)
    with TestClient(app) as test_client:
        yield test_client


def make_valid_recording_payload(recording_id: str = "rec_test_001") -> dict:
    """Build a valid RecordingCreateRequest payload for tests."""
    return {
        "schema_version": "1.0.0",
        "id": recording_id,
        "name": "Search Laptops",
        "description": "Demonstrates product catalog search",
        "authorized_origin": "http://localhost:8080",
        "start_url": "http://localhost:8080/",
        "started_at": "2026-12-10T10:00:00Z",
        "completed_at": "2026-12-10T10:00:12Z",
        "duration_ms": 12000,
        "user_confirmed_submission": True,
        "events": [
            {
                "id": "evt_1",
                "recording_id": recording_id,
                "sequence_number": 1,
                "timestamp": "2026-12-10T10:00:01Z",
                "type": "navigate",
                "page_url": "http://localhost:8080/",
                "page_title": "Catalog",
                "parameters": {"url": "http://localhost:8080/"},
            },
            {
                "id": "evt_2",
                "recording_id": recording_id,
                "sequence_number": 2,
                "timestamp": "2026-12-10T10:00:05Z",
                "type": "input",
                "page_url": "http://localhost:8080/",
                "element": {
                    "tag_name": "input",
                    "element_id": "product-search",
                    "role": "searchbox",
                    "accessible_name": "Search products",
                    "input_type": "search",
                    "test_id": "product-search-input",
                },
                "selectors": [
                    {"type": "test_id", "value": "product-search-input", "confidence": 0.98},
                    {"type": "css", "value": "#product-search", "confidence": 0.9},
                ],
                "parameters": {"value": "Laptop"},
            },
        ],
    }
