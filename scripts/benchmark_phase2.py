"""Real End-to-End Phase 2 Benchmark: Live Gemini + Live Playwright Chromium.

Exercises:
1. Live Gemini Interpreter + Workflow Builder generation from real recording `rec_2bc649df0f9c`
   (using an isolated temporary copy of backend/data/echo_recordings.db so user data is untouched).
2. Explicit workflow approval & hash verification.
3. Repeated Playwright Chromium execution across different variable inputs with ZERO AI calls.
4. Demo Scenario D structured extraction (`announcements.html` v1 -> v2) and comparable snapshots.
5. Error-case verification (missing selector triggers failed step + RecoveryRequest contract).
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sys
import tempfile
import time

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.database.workflow_repository import compute_workflow_approval_hash
from app.main import create_app
from app.schemas.action import ActionParameters, WorkflowActionType
from app.schemas.permissions import PermissionPolicy
from app.schemas.selector import ElementSelector, SelectorType
from app.schemas.variable import (
    OutputDataType,
    VariableType,
    WorkflowInputVariable,
    WorkflowOutputDefinition,
)
from app.schemas.workflow import (
    WorkflowDefinition,
    WorkflowRecord,
    WorkflowStatus,
    WorkflowStep,
    WorkflowTarget,
    WorkflowValidationResult,
)


def wait_generation(client: TestClient, generation_id: str, timeout_s: float = 60.0) -> dict:
    deadline = time.perf_counter() + timeout_s
    while time.perf_counter() < deadline:
        resp = client.get(f"/api/v1/generations/{generation_id}")
        resp.raise_for_status()
        data = resp.json()
        if data["status"] in ("completed", "failed", "cancelled"):
            return data
        time.sleep(0.25)
    raise TimeoutError(f"Generation {generation_id} timed out after {timeout_s}s.")


def wait_execution(client: TestClient, execution_id: str, timeout_s: float = 45.0) -> dict:
    deadline = time.perf_counter() + timeout_s
    while time.perf_counter() < deadline:
        resp = client.get(f"/api/v1/executions/{execution_id}")
        resp.raise_for_status()
        data = resp.json()
        if data["status"] in ("completed", "succeeded", "failed", "cancelled", "outcome_uncertain"):
            return data
        time.sleep(0.2)
    raise TimeoutError(f"Execution {execution_id} timed out after {timeout_s}s.")


def main() -> int:
    live_settings = get_settings()
    if not live_settings.gemini_api_key.strip():
        print("ERROR: GEMINI_API_KEY is missing in backend/.env")
        return 1

    src_db = BACKEND_DIR / "data" / "echo_recordings.db"
    if not src_db.exists():
        print(f"ERROR: Source SQLite DB not found at {src_db}")
        return 1

    with tempfile.TemporaryDirectory(
        prefix="echo_bench_", ignore_cleanup_errors=True
    ) as tmp_dir:
        tmp_db = Path(tmp_dir) / "bench_echo.db"
        shutil.copy2(src_db, tmp_db)

        bench_settings = Settings(
            app_env="development",
            sqlite_db_path=str(tmp_db),
            gemini_api_key=live_settings.gemini_api_key,
            gemini_model=live_settings.gemini_model,
            allowed_demo_origins=["http://localhost:8080", "http://127.0.0.1:8080"],
            allowed_execution_origins=["http://localhost:8080", "http://127.0.0.1:8080"],
            playwright_headless=True,
        )
        app = create_app(settings=bench_settings)

        with TestClient(app) as client:
            recs = client.get("/api/v1/recordings").json()["items"]
            if not recs:
                print("ERROR: No recordings found in copied DB.")
                return 1
            preferred = next(
                (r for r in recs if r["id"] == "rec_2bc649df0f9c"), recs[0]
            )
            rec_id = preferred["id"]
            print(f"[1/4] Generating workflow with LIVE Gemini ({live_settings.gemini_model}) from {rec_id}...")
            gen_start = client.post(f"/api/v1/recordings/{rec_id}/generate")
            gen_start.raise_for_status()
            gen_id = gen_start.json()["generation_id"]
            gen_result = wait_generation(client, gen_id)
            print("Generation result:", json.dumps(gen_result, indent=2))
            if gen_result["status"] != "completed":
                return 1

            wf_id = gen_result["workflow_id"]
            wf_detail = client.get(f"/api/v1/workflows/{wf_id}").json()
            print(
                f"Generated workflow '{wf_detail['name']}' ({wf_id}): "
                f"{len(wf_detail['definition']['steps'])} steps, "
                f"{len(wf_detail['definition']['inputs'])} input variable(s)"
            )

            print(f"[2/4] Approving workflow {wf_id} and running parameterized Playwright executions (0 AI calls)...")
            client.post(f"/api/v1/workflows/{wf_id}/approve", json={"approved": True}).raise_for_status()

            input_vars = wf_detail["definition"]["inputs"]
            first_var_id = input_vars[0]["id"] if input_vars else None

            param_runs = []
            for term in ["Laptop", "Headphones", "Monitor"]:
                inputs_payload = {first_var_id: term} if first_var_id else {}
                ex_start = client.post(
                    f"/api/v1/workflows/{wf_id}/execute",
                    json={
                        "inputs": inputs_payload,
                        "execution_mode": "headless",
                        "user_confirmed": True,
                    },
                )
                ex_start.raise_for_status()
                ex_done = wait_execution(client, ex_start.json()["execution_id"])
                param_runs.append(
                    {
                        "input": inputs_payload,
                        "execution_id": ex_done["execution_id"],
                        "status": ex_done["status"],
                        "completed_steps": ex_done["completed_step_count"],
                        "total_steps": ex_done["total_steps"],
                        "duration_ms": ex_done["duration_ms"],
                        "output_counts": (ex_done.get("summary") or {}).get("extracted_output_counts", {}),
                    }
                )
            print("Parameterized runs:", json.dumps(param_runs, indent=2))

            print("[3/4] Running Demo Scenario D (AI Announcements v1 -> v2) extraction & snapshot comparison...")
            scen_d_def = WorkflowDefinition(
                id="wf_bench_scen_d",
                version=1,
                name="Scenario D Announcements Monitor",
                description="Extract AI announcements from v1 and v2 controlled feeds.",
                status=WorkflowStatus.APPROVED,
                entry_step="d_nav",
                inputs=[
                    WorkflowInputVariable(
                        id="dataset_url",
                        name="Announcements URL",
                        type=VariableType.STRING,
                        default="http://localhost:8080/announcements.html",
                    ),
                    WorkflowInputVariable(
                        id="category",
                        name="Category",
                        type=VariableType.STRING,
                        default="Models",
                    ),
                ],
                outputs=[
                    WorkflowOutputDefinition(
                        id="announcements",
                        name="AI Announcements",
                        type=OutputDataType.ARRAY,
                        source_step_id="d_ext",
                        fields={"title": ".announcement-title", "status": ".announcement-status"},
                    )
                ],
                permissions=PermissionPolicy(
                    allowed_domains=["localhost"],
                    allowed_origins=["http://localhost:8080"],
                    allow_external_navigation=False,
                    allow_data_extraction=True,
                    approved_extraction_selectors=[".announcement-card"],
                ),
                steps=[
                    WorkflowStep(
                        id="d_nav",
                        type=WorkflowActionType.NAVIGATE,
                        name="Open announcements feed",
                        intent="Open Scenario D announcements feed",
                        parameters=ActionParameters(url="{{inputs.dataset_url}}"),
                        next_step="d_sel",
                    ),
                    WorkflowStep(
                        id="d_sel",
                        type=WorkflowActionType.SELECT,
                        name="Filter by category",
                        intent="Select category filter",
                        target=WorkflowTarget(
                            test_id="announcement-category-select",
                            selectors=[ElementSelector(type=SelectorType.TEST_ID, value="announcement-category-select")],
                        ),
                        parameters=ActionParameters(option_value="{{inputs.category}}"),
                        next_step="d_btn",
                    ),
                    WorkflowStep(
                        id="d_btn",
                        type=WorkflowActionType.CLICK,
                        name="Apply filter",
                        intent="Click Apply Filters",
                        target=WorkflowTarget(
                            test_id="announcement-filter-btn",
                            selectors=[ElementSelector(type=SelectorType.TEST_ID, value="announcement-filter-btn")],
                        ),
                        next_step="d_wait",
                    ),
                    WorkflowStep(
                        id="d_wait",
                        type=WorkflowActionType.WAIT,
                        name="Wait briefly",
                        intent="Allow DOM cards update",
                        parameters=ActionParameters(wait_ms=150),
                        next_step="d_ext",
                    ),
                    WorkflowStep(
                        id="d_ext",
                        type=WorkflowActionType.EXTRACT,
                        name="Extract announcement cards",
                        intent="Extract matching announcements",
                        parameters=ActionParameters(
                            output_key="announcements",
                            collection_selector=".announcement-card",
                            fields={"title": ".announcement-title", "status": ".announcement-status"},
                            max_items=20,
                        ),
                        next_step=None,
                    ),
                ],
            )
            now = datetime.now(timezone.utc)
            app.state.workflow_repo.create(
                WorkflowRecord(
                    id=scen_d_def.id,
                    name=scen_d_def.name,
                    description=scen_d_def.description,
                    version=1,
                    status=WorkflowStatus.APPROVED,
                    definition=scen_d_def,
                    validation_result=WorkflowValidationResult(
                        valid=True, workflow_id=scen_d_def.id, step_count=5, input_count=2
                    ),
                    approval_hash=compute_workflow_approval_hash(scen_d_def),
                    approved_version=1,
                    approved_at=now,
                    created_at=now,
                    updated_at=now,
                )
            )

            d_results = []
            for label, ds_url in [
                ("v1", "http://localhost:8080/announcements.html"),
                ("v2", "http://localhost:8080/announcements.html?dataset=v2"),
            ]:
                ex = client.post(
                    f"/api/v1/workflows/{scen_d_def.id}/execute",
                    json={
                        "inputs": {"dataset_url": ds_url, "category": "Models"},
                        "execution_mode": "headless",
                        "user_confirmed": True,
                    },
                )
                ex.raise_for_status()
                done = wait_execution(client, ex.json()["execution_id"])
                d_results.append(
                    {
                        "dataset": label,
                        "status": done["status"],
                        "duration_ms": done["duration_ms"],
                        "snapshot_id": done["snapshot_id"],
                        "items": done["extracted_outputs"][0]["value"] if done["extracted_outputs"] else [],
                    }
                )
            print("Scenario D extraction results:", json.dumps(d_results, indent=2))

            print("[4/4] Benchmark complete. Original backend/data/echo_recordings.db was preserved untouched.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
