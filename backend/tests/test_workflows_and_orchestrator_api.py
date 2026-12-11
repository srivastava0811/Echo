"""Integration tests for Orchestrator, Workflow CRUD, approval invalidation, SSE replay, and Origin Guard."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
import time

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.providers.llm.base import LLMRequest
from app.providers.llm.mock_provider import MockLLMProvider
from tests.conftest import make_valid_recording_payload


def _wait_generation_done(client: TestClient, generation_id: str, timeout_s: float = 5.0) -> dict:
    deadline = time.perf_counter() + timeout_s
    while time.perf_counter() < deadline:
        resp = client.get(f"/api/v1/generations/{generation_id}")
        assert resp.status_code == 200
        data = resp.json()
        if data["status"] in ("completed", "failed", "cancelled"):
            return data
        time.sleep(0.05)
    raise AssertionError("Generation run did not complete in time.")


def _make_app_client(tmp_path: Path, provider=None) -> TestClient:
    db_file = tmp_path / "orch_test.db"
    settings = Settings(
        app_env="test",
        sqlite_db_path=str(db_file),
        frontend_origins=["http://localhost:3100"],
        allowed_demo_origins=["http://localhost:8080", "http://127.0.0.1:8080"],
        allowed_execution_origins=["http://localhost:8080", "http://127.0.0.1:8080"],
    )
    app = create_app(settings=settings, provider_override=provider or MockLLMProvider())
    return TestClient(app)


def test_generation_pipeline_sse_replay_and_workflow_approval_lifecycle(tmp_path: Path) -> None:
    with _make_app_client(tmp_path) as client:
        rec_resp = client.post(
            "/api/v1/recordings",
            json=make_valid_recording_payload("rec_gen_01"),
        )
        assert rec_resp.status_code == 201

        gen_resp = client.post("/api/v1/recordings/rec_gen_01/generate")
        assert gen_resp.status_code == 202
        gen_data = gen_resp.json()
        gen_id = gen_data["generation_id"]
        run_id = gen_data["run_id"]

        final_gen = _wait_generation_done(client, gen_id)
        assert final_gen["status"] == "completed"
        wf_id = final_gen["workflow_id"]
        assert wf_id

        # Verify persisted run events history & SSE replay
        hist_resp = client.get(f"/api/v1/runs/{run_id}/events/history")
        assert hist_resp.status_code == 200
        events = hist_resp.json()
        assert len(events) >= 8
        seqs = [e["sequence_number"] for e in events]
        assert seqs == sorted(seqs)
        node_ids = {e["node_id"] for e in events}
        assert {"recording_input", "interpreter_agent", "workflow_builder_agent", "user_approval"} <= node_ids

        # Test SSE stream with after_sequence replay
        with client.stream("GET", f"/api/v1/runs/{run_id}/events?after_sequence=3") as stream:
            assert stream.status_code == 200
            raw_sse = b"".join(stream.iter_bytes()).decode("utf-8")
            assert "data:" in raw_sse
            assert '"sequence_number":1,' not in raw_sse
            assert '"sequence_number":2,' not in raw_sse
            assert '"sequence_number":3,' not in raw_sse
            assert '"sequence_number":4,' in raw_sse

        # Draft workflow cannot execute before approval
        exec_blocked = client.post(
            f"/api/v1/workflows/{wf_id}/execute",
            json={"inputs": {"query": "Laptop"}, "user_confirmed": True},
        )
        assert exec_blocked.status_code == 403
        assert exec_blocked.json()["error"]["code"] == "WORKFLOW_NOT_APPROVED"

        # Approve workflow
        approve_resp = client.post(
            f"/api/v1/workflows/{wf_id}/approve",
            json={"approved": True},
        )
        assert approve_resp.status_code == 200
        approved_wf = approve_resp.json()
        assert approved_wf["status"] == "approved"
        assert approved_wf["approval_hash"]

        # Execution requires user_confirmed=True
        unconfirmed = client.post(
            f"/api/v1/workflows/{wf_id}/execute",
            json={"inputs": {}, "user_confirmed": False},
        )
        assert unconfirmed.status_code == 400
        assert unconfirmed.json()["error"]["code"] == "CONFIRMATION_REQUIRED"

        # Edit execution-relevant field -> invalidates prior approval automatically
        updated_inputs = list(approved_wf["definition"]["inputs"])
        if updated_inputs:
            updated_inputs[0]["default"] = "Tablet"
        patch_resp = client.patch(
            f"/api/v1/workflows/{wf_id}",
            json={"inputs": updated_inputs},
        )
        assert patch_resp.status_code == 200
        patched = patch_resp.json()
        assert patched["status"] == "draft"
        assert patched["approval_hash"] is None
        assert patched["version"] == approved_wf["version"] + 1

        # Re-attempt execute while invalidated -> 403
        exec_after_edit = client.post(
            f"/api/v1/workflows/{wf_id}/execute",
            json={"inputs": {}, "user_confirmed": True},
        )
        assert exec_after_edit.status_code == 403

        # Duplicate workflow -> creates independent draft
        dup_resp = client.post(f"/api/v1/workflows/{wf_id}/duplicate")
        assert dup_resp.status_code == 201
        dup_wf = dup_resp.json()
        assert dup_wf["id"] != wf_id
        assert dup_wf["status"] == "draft"

        # Reject duplicate
        rej_resp = client.post(f"/api/v1/workflows/{dup_wf['id']}/reject", json={})
        assert rej_resp.status_code == 200
        assert rej_resp.json()["status"] == "rejected"

        # List & delete
        list_resp = client.get("/api/v1/workflows")
        assert list_resp.status_code == 200
        assert list_resp.json()["total"] == 2

        del_resp = client.delete(f"/api/v1/workflows/{dup_wf['id']}")
        assert del_resp.status_code == 204
        assert client.get(f"/api/v1/workflows/{dup_wf['id']}").status_code == 404


def test_duplicate_concurrent_generation_prevented_and_cancellation(tmp_path: Path) -> None:
    class _DelayedProvider(MockLLMProvider):
        async def generate_structured(self, request: LLMRequest):
            await asyncio.sleep(0.4)
            return await super().generate_structured(request)

    with _make_app_client(tmp_path, provider=_DelayedProvider()) as client:
        client.post(
            "/api/v1/recordings",
            json=make_valid_recording_payload("rec_dup_01"),
        )
        first = client.post("/api/v1/recordings/rec_dup_01/generate")
        assert first.status_code == 202
        gen_id = first.json()["generation_id"]

        second = client.post("/api/v1/recordings/rec_dup_01/generate")
        assert second.status_code == 409
        assert second.json()["error"]["code"] == "GENERATION_ALREADY_ACTIVE"

        cancel_resp = client.post(f"/api/v1/generations/{gen_id}/cancel")
        assert cancel_resp.status_code == 200
        done = _wait_generation_done(client, gen_id)
        assert done["status"] == "cancelled"


def test_origin_guard_rejects_untrusted_state_changing_origin(tmp_path: Path) -> None:
    with _make_app_client(tmp_path) as client:
        resp = client.post(
            "/api/v1/recordings",
            json=make_valid_recording_payload("rec_csrf"),
            headers={"Origin": "https://attacker.example"},
        )
        assert resp.status_code == 403
        assert resp.json()["error"]["code"] == "UNAUTHORIZED_REQUEST_ORIGIN"
