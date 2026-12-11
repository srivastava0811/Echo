"""Unit & Playwright integration tests for VariableResolver, ElementResolver, WorkflowExecutor, and Snapshots."""

from __future__ import annotations

from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading
import time

import pytest

from app.core.config import Settings
from app.core.exceptions import AppError
from app.database.execution_repository import (
    SQLiteExecutionRepository,
    SQLiteRunEventRepository,
    SQLiteSnapshotRepository,
)
from app.database.workflow_repository import (
    SQLiteWorkflowRepository,
    compute_workflow_approval_hash,
)
from app.engine.action_registry import ActionRegistry
from app.engine.browser_manager import BrowserManager
from app.engine.executor import WorkflowExecutor
from app.engine.variable_resolver import VariableResolver
from app.main import create_app
from app.orchestrator.events import RunEventManager
from app.orchestrator.state import RunControlRegistry
from app.providers.llm.mock_provider import MockLLMProvider
from app.reporting.execution_summary import build_execution_summary
from app.reporting.snapshot_manager import maybe_create_snapshot
from app.schemas.action import (
    ActionParameters,
    ValidationCondition,
    ValidationConditionType,
    WorkflowActionType,
)
from app.schemas.execution import (
    ExecutionMode,
    ExecutionRequest,
    ExecutionStatus,
    OutcomeValidationStatus,
)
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
from fastapi.testclient import TestClient


def test_variable_resolver_validates_all_types_bounds_and_templates() -> None:
    declared = [
        WorkflowInputVariable(
            id="product",
            name="Product",
            type=VariableType.STRING,
            default="Laptop",
            min_length=2,
            max_length=40,
        ),
        WorkflowInputVariable(
            id="qty",
            name="Quantity",
            type=VariableType.INTEGER,
            required=True,
            min_value=1,
            max_value=10,
        ),
        WorkflowInputVariable(
            id="budget",
            name="Budget",
            type=VariableType.NUMBER,
            required=False,
            default=999.5,
        ),
        WorkflowInputVariable(
            id="in_stock",
            name="In Stock",
            type=VariableType.BOOLEAN,
            default=True,
        ),
        WorkflowInputVariable(
            id="category",
            name="Category",
            type=VariableType.ENUM,
            enum_values=["all", "Electronics", "Audio"],
            default="all",
        ),
    ]

    resolved = VariableResolver.validate_and_resolve_inputs(
        declared,
        {"qty": 3, "category": "Audio"},
    )
    assert resolved == {
        "product": "Laptop",
        "qty": 3,
        "budget": 999.5,
        "in_stock": True,
        "category": "Audio",
    }

    params = VariableResolver.resolve_parameters(
        ActionParameters(value="{{inputs.product}} ({{inputs.qty}})"),
        resolved,
    )
    assert params.value == "Laptop (3)"

    # Reject unknown input key
    with pytest.raises(AppError):
        VariableResolver.validate_and_resolve_inputs(declared, {"qty": 1, "unknown": "x"})

    # Reject bool masquerading as int
    with pytest.raises(AppError):
        VariableResolver.validate_and_resolve_inputs(declared, {"qty": True})

    # Reject invalid enum option
    with pytest.raises(AppError):
        VariableResolver.validate_and_resolve_inputs(declared, {"qty": 2, "category": "Clothing"})

    # Reject missing required
    with pytest.raises(AppError):
        VariableResolver.validate_and_resolve_inputs(declared, {})

    # Reject unresolved template reference
    with pytest.raises(AppError):
        VariableResolver.resolve_string("{{inputs.nonexistent}}", resolved)


@pytest.fixture()
def local_catalog_server(tmp_path: Path):
    site_dir = tmp_path / "site"
    site_dir.mkdir()
    (site_dir / "index.html").write_text(
        """<!doctype html>
<html>
<head><title>Mini Catalog</title></head>
<body>
  <input id="search-box" type="search" aria-label="Search products" data-testid="search-input" />
  <select id="cat-select" aria-label="Category">
    <option value="all">All</option>
    <option value="Electronics">Electronics</option>
    <option value="Audio">Audio</option>
  </select>
  <button id="search-btn" type="button">Search</button>
  <button class="dup-btn" type="button">Duplicate</button>
  <button class="dup-btn" type="button">Duplicate</button>
  <div id="results" data-testid="results">
    <article class="product-card">
      <h2 class="product-name">Alpha Laptop</h2>
      <span class="product-price">$999</span>
    </article>
  </div>
  <script>
    document.getElementById('search-btn').addEventListener('click', () => {
      const q = document.getElementById('search-box').value;
      const cat = document.getElementById('cat-select').value;
      const res = document.getElementById('results');
      if (q === 'Headphones') {
        res.innerHTML = '<article class="product-card"><h2 class="product-name">Studio Headphones</h2><span class="product-price">$199</span></article>' +
                        '<article class="product-card"><h2 class="product-name">Travel Earbuds</h2><span class="product-price">$89</span></article>';
      } else {
        res.innerHTML = '<article class="product-card"><h2 class="product-name">' + q + ' (' + cat + ')</h2><span class="product-price">$499</span></article>';
      }
    });
  </script>
</body>
</html>""",
        encoding="utf-8",
    )

    handler = partial(SimpleHTTPRequestHandler, directory=str(site_dir))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()


def _make_approved_extract_workflow(base_url: str) -> WorkflowRecord:
    wf_def = WorkflowDefinition(
        id="wf_playwright_extract",
        version=1,
        name="Mini Catalog Extract",
        description="Fill search, select category, click search, validate and extract.",
        status=WorkflowStatus.APPROVED,
        entry_step="step_1",
        inputs=[
            WorkflowInputVariable(
                id="query",
                name="Search Query",
                type=VariableType.STRING,
                required=True,
                default="Laptop",
            ),
            WorkflowInputVariable(
                id="category",
                name="Category",
                type=VariableType.ENUM,
                required=True,
                default="Electronics",
                enum_values=["all", "Electronics", "Audio"],
            ),
        ],
        outputs=[
            WorkflowOutputDefinition(
                id="products",
                name="Matching Products",
                type=OutputDataType.ARRAY,
                source_step_id="step_6",
                fields={"name": ".product-name", "price": ".product-price"},
            )
        ],
        permissions=PermissionPolicy(
            allowed_domains=["127.0.0.1"],
            allowed_origins=[base_url],
            allow_external_navigation=False,
            allow_data_extraction=True,
            approved_extraction_selectors=[".product-card"],
        ),
        steps=[
            WorkflowStep(
                id="step_1",
                type=WorkflowActionType.NAVIGATE,
                name="Open catalog",
                intent="Open mini catalog",
                parameters=ActionParameters(url=f"{base_url}/index.html"),
                next_step="step_2",
            ),
            WorkflowStep(
                id="step_2",
                type=WorkflowActionType.FILL,
                name="Enter query",
                intent="Type query",
                target=WorkflowTarget(
                    role="searchbox",
                    accessible_name="Search products",
                    test_id="search-input",
                    selectors=[
                        ElementSelector(type=SelectorType.TEST_ID, value="search-input"),
                        ElementSelector(type=SelectorType.CSS, value="#search-box"),
                    ],
                ),
                parameters=ActionParameters(value="{{inputs.query}}"),
                next_step="step_3",
            ),
            WorkflowStep(
                id="step_3",
                type=WorkflowActionType.SELECT,
                name="Select category",
                intent="Choose category",
                target=WorkflowTarget(
                    role="combobox",
                    accessible_name="Category",
                    selectors=[ElementSelector(type=SelectorType.CSS, value="#cat-select")],
                ),
                parameters=ActionParameters(option_value="{{inputs.category}}"),
                next_step="step_4",
            ),
            WorkflowStep(
                id="step_4",
                type=WorkflowActionType.CLICK,
                name="Click search",
                intent="Run search",
                target=WorkflowTarget(
                    role="button",
                    accessible_name="Search",
                    selectors=[ElementSelector(type=SelectorType.CSS, value="#search-btn")],
                ),
                expected_outcomes=[
                    ValidationCondition(
                        type=ValidationConditionType.RESULT_COUNT_AT_LEAST,
                        expected="1",
                        target_selector=ElementSelector(
                            type=SelectorType.CSS, value=".product-card"
                        ),
                    )
                ],
                next_step="step_5",
            ),
            WorkflowStep(
                id="step_5",
                type=WorkflowActionType.VALIDATE,
                name="Check results container",
                intent="Confirm results container is visible",
                target=WorkflowTarget(
                    selectors=[ElementSelector(type=SelectorType.CSS, value="#results")]
                ),
                parameters=ActionParameters(
                    condition=ValidationConditionType.ELEMENT_VISIBLE,
                    expected="visible",
                ),
                next_step="step_6",
            ),
            WorkflowStep(
                id="step_6",
                type=WorkflowActionType.EXTRACT,
                name="Extract product cards",
                intent="Extract matching product cards",
                parameters=ActionParameters(
                    output_key="products",
                    collection_selector=".product-card",
                    fields={"name": ".product-name", "price": ".product-price"},
                    max_items=10,
                ),
                next_step=None,
            ),
        ],
    )
    now = datetime.now(timezone.utc)
    return WorkflowRecord(
        id=wf_def.id,
        name=wf_def.name,
        description=wf_def.description,
        version=1,
        status=WorkflowStatus.APPROVED,
        definition=wf_def,
        validation_result=WorkflowValidationResult(valid=True, workflow_id=wf_def.id, step_count=6, input_count=2),
        approval_hash=compute_workflow_approval_hash(wf_def),
        approved_version=1,
        approved_at=now,
        created_at=now,
        updated_at=now,
    )


def _wait_exec_done(client: TestClient, execution_id: str, timeout_s: float = 20.0) -> dict:
    deadline = time.perf_counter() + timeout_s
    while time.perf_counter() < deadline:
        resp = client.get(f"/api/v1/executions/{execution_id}")
        assert resp.status_code == 200
        data = resp.json()
        if data["status"] in ("completed", "succeeded", "failed", "cancelled", "outcome_uncertain"):
            return data
        time.sleep(0.1)
    raise AssertionError("Playwright execution did not finish in time.")


def test_playwright_end_to_end_execution_inputs_outputs_and_snapshots(
    tmp_path: Path, local_catalog_server: str
) -> None:
    db_file = tmp_path / "pw_e2e.db"
    settings = Settings(
        app_env="test",
        sqlite_db_path=str(db_file),
        playwright_headless=True,
        allowed_demo_origins=[local_catalog_server],
        allowed_execution_origins=[local_catalog_server],
    )
    app = create_app(settings=settings, provider_override=MockLLMProvider())
    wf_rec = _make_approved_extract_workflow(local_catalog_server)

    with TestClient(app) as client:
        app.state.workflow_repo.create(wf_rec)

        # First execution with supplied inputs (Headphones -> 2 extracted items)
        exec_1 = client.post(
            f"/api/v1/workflows/{wf_rec.id}/execute",
            json={
                "inputs": {"query": "Headphones", "category": "Audio"},
                "execution_mode": "headless",
                "user_confirmed": True,
            },
        )
        assert exec_1.status_code == 202
        res_1 = _wait_exec_done(client, exec_1.json()["execution_id"])
        assert res_1["status"] == "completed"
        assert res_1["validation_status"] == "outcome_validated"
        assert res_1["completed_step_count"] == 6
        assert res_1["snapshot_id"] is not None
        assert res_1["extracted_outputs"][0]["value"] == [
            {"name": "Studio Headphones", "price": "$199"},
            {"name": "Travel Earbuds", "price": "$89"},
        ]
        assert res_1["summary"]["results_validated"] is True
        assert res_1["summary"]["extracted_output_counts"] == {"products": 2}

        # Second execution with SAME inputs creates second comparable snapshot linked to res_1
        exec_2 = client.post(
            f"/api/v1/workflows/{wf_rec.id}/execute",
            json={
                "inputs": {"query": "Headphones", "category": "Audio"},
                "execution_mode": "headless",
                "user_confirmed": True,
            },
        )
        assert exec_2.status_code == 202
        res_2 = _wait_exec_done(client, exec_2.json()["execution_id"])
        assert res_2["status"] == "completed"
        snap_2 = app.state.snapshot_repo.get_by_id(res_2["snapshot_id"])
        assert snap_2 is not None
        prev_snap = app.state.snapshot_repo.get_latest_comparable(
            workflow_id=wf_rec.id,
            workflow_version=1,
            input_fingerprint=snap_2.input_fingerprint,
            exclude_snapshot_id=snap_2.id,
        )
        assert prev_snap is not None
        assert prev_snap.id == res_1["snapshot_id"]


@pytest.mark.anyio
async def test_playwright_ambiguous_and_missing_selectors_prepare_recovery_without_guessing(
    tmp_path: Path, local_catalog_server: str
) -> None:
    db_file = tmp_path / "pw_err.db"
    event_repo = SQLiteRunEventRepository(db_file)
    event_repo.initialize()
    event_mgr = RunEventManager(event_repo)
    browser_mgr = BrowserManager(action_timeout_ms=1500, navigation_timeout_ms=5000)
    executor = WorkflowExecutor(
        browser_manager=browser_mgr,
        action_registry=ActionRegistry(),
        event_manager=event_mgr,
        run_control=RunControlRegistry(),
    )

    try:
        # 1. Ambiguous selector (.dup-btn matches 2 elements) must NOT click arbitrarily
        ambiguous_wf = WorkflowDefinition(
            id="wf_ambiguous",
            version=1,
            name="Ambiguous Test",
            status=WorkflowStatus.APPROVED,
            permissions=PermissionPolicy(
                allowed_domains=["127.0.0.1"],
                allowed_origins=[local_catalog_server],
                allow_external_navigation=False,
            ),
            steps=[
                WorkflowStep(
                    id="s1",
                    type=WorkflowActionType.NAVIGATE,
                    name="Open",
                    intent="Open page",
                    parameters=ActionParameters(url=f"{local_catalog_server}/index.html"),
                    next_step="s2",
                ),
                WorkflowStep(
                    id="s2",
                    type=WorkflowActionType.CLICK,
                    name="Click ambiguous",
                    intent="Click duplicate button",
                    target=WorkflowTarget(
                        selectors=[ElementSelector(type=SelectorType.CSS, value=".dup-btn")]
                    ),
                    next_step=None,
                ),
            ],
        )
        amb_out = await executor.execute_workflow(
            ambiguous_wf,
            execution_id="exec_amb",
            run_id="run_amb",
            sanitized_inputs={},
            execution_mode=ExecutionMode.HEADLESS,
            allowed_execution_origins=[local_catalog_server],
        )
        assert amb_out.status == ExecutionStatus.FAILED
        assert amb_out.failed_step_id == "s2"
        assert amb_out.recovery_request is not None
        assert amb_out.recovery_request.failure_category == "ambiguous_selector"

        # 2. Missing selector creates element_not_found RecoveryRequest
        missing_wf = WorkflowDefinition(
            id="wf_missing",
            version=1,
            name="Missing Test",
            status=WorkflowStatus.APPROVED,
            permissions=PermissionPolicy(
                allowed_domains=["127.0.0.1"],
                allowed_origins=[local_catalog_server],
                allow_external_navigation=False,
            ),
            steps=[
                WorkflowStep(
                    id="s1",
                    type=WorkflowActionType.NAVIGATE,
                    name="Open",
                    intent="Open page",
                    parameters=ActionParameters(url=f"{local_catalog_server}/index.html"),
                    next_step="s2",
                ),
                WorkflowStep(
                    id="s2",
                    type=WorkflowActionType.CLICK,
                    name="Click missing",
                    intent="Click nonexistent button",
                    target=WorkflowTarget(
                        selectors=[ElementSelector(type=SelectorType.CSS, value="#does-not-exist")]
                    ),
                    next_step=None,
                ),
            ],
        )
        miss_out = await executor.execute_workflow(
            missing_wf,
            execution_id="exec_miss",
            run_id="run_miss",
            sanitized_inputs={},
            execution_mode=ExecutionMode.HEADLESS,
            allowed_execution_origins=[local_catalog_server],
        )
        assert miss_out.status == ExecutionStatus.FAILED
        assert miss_out.recovery_request is not None
        assert miss_out.recovery_request.failure_category == "element_not_found"
    finally:
        await browser_mgr.shutdown()
