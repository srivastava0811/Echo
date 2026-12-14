"""Phase 3 tests for failure classification, 3-tier recovery, historical comparison, Reporter Agent, and APIs."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest

from app.agents.base_agent import AgentContext
from app.agents.recovery.agent import RecoveryAgent
from app.agents.recovery.schemas import RecoveryAgentInput, RecoveryAgentOutput
from app.agents.reporter.agent import ReporterAgent
from app.agents.reporter.schemas import ReporterInput, ReporterStructuredOutput
from app.core.config import Settings
from app.engine.recovery.scoring import score_candidates, select_unambiguous_semantic_match
from app.engine.recovery.validation import classify_failure, is_recoverable_failure
from app.main import create_app
from app.providers.llm.mock_provider import MockLLMProvider
from app.reporting.report_validator import validate_and_ground_report_output
from app.reporting.snapshot_comparator import compare_result_snapshots
from app.schemas.action import ActionParameters, WorkflowActionType
from app.schemas.execution import (
    ExecutionMode,
    ExecutionRecord,
    ExecutionStatus,
    ExecutionSummaryReport,
    ExtractedOutput,
    OutcomeValidationStatus,
    StepExecutionResult,
    TriggerType,
)
from app.schemas.future_contracts import ResultSnapshot
from app.schemas.recovery import (
    CandidateElement,
    FailureClass,
    RecoveryAttemptRecord,
    RecoveryProposalStatus,
    RecoveryTier,
    VerifiedRepairRecord,
)
from app.schemas.report import ReportFinding, ReportingStatus
from app.schemas.selector import ElementSelector, SelectorType
from app.schemas.workflow import WorkflowStep, WorkflowTarget


def test_failure_classification_blocks_security_bypass() -> None:
    assert classify_failure("element_not_found", "") == FailureClass.ELEMENT_NOT_FOUND
    assert classify_failure("ambiguous_selector", "") == FailureClass.AMBIGUOUS_ELEMENT
    assert is_recoverable_failure(FailureClass.ELEMENT_NOT_FOUND) is True

    unauth = classify_failure("unauthorized_navigation", "Origin denied")
    perm = classify_failure("permission_violation", "Forbidden")
    assert unauth == FailureClass.UNAUTHORIZED_NAVIGATION
    assert perm == FailureClass.PERMISSION_VIOLATION
    assert is_recoverable_failure(unauth) is False
    assert is_recoverable_failure(perm) is False


def test_semantic_scoring_hard_rejection_and_ambiguity_guard() -> None:
    step = WorkflowStep(
        id="step_003",
        type=WorkflowActionType.CLICK,
        name="Click Search",
        intent="Submit product catalog search",
        target=WorkflowTarget(
            role="button",
            accessible_name="Search",
            tag_name="button",
            selectors=[ElementSelector(type=SelectorType.CSS, value="#search-submit-btn", confidence=0.9)],
            semantic_context="Product catalog search form",
        ),
        parameters=ActionParameters(button="left"),
    )

    candidates = [
        CandidateElement(
            candidate_id="cand_pw",
            tag_name="input",
            input_type="password",
            role="textbox",
            accessible_name="Search",
            locator_strategy="css",
            locator_value="#secret",
        ),
        CandidateElement(
            candidate_id="cand_find",
            tag_name="button",
            role="button",
            accessible_name="Find Items",
            visible_text="Find Items",
            surrounding_context="Product catalog search form",
            locator_strategy="css",
            locator_value="#run-catalog-filter",
            relative_y=0.12,
        ),
        CandidateElement(
            candidate_id="cand_reset",
            tag_name="button",
            role="button",
            accessible_name="Reset Filters",
            visible_text="Reset Filters",
            locator_strategy="css",
            locator_value="#reset-filters-btn",
            relative_y=0.22,
        ),
    ]

    scored = score_candidates(step, candidates)
    pw_entry = next(s for s in scored if s.candidate.candidate_id == "cand_pw")
    assert pw_entry.rejection_reason is not None

    match, _ = select_unambiguous_semantic_match(scored)
    assert match is not None
    assert match.candidate.candidate_id == "cand_find"

    # Ambiguous near-identical buttons must be rejected cleanly
    ambiguous = [
        CandidateElement(
            candidate_id="c1",
            tag_name="button",
            role="button",
            accessible_name="Search",
            visible_text="Search",
            surrounding_context="Product catalog search form",
            locator_strategy="css",
            locator_value="#btn-a",
            relative_y=0.15,
        ),
        CandidateElement(
            candidate_id="c2",
            tag_name="button",
            role="button",
            accessible_name="Search",
            visible_text="Search",
            surrounding_context="Product catalog search form",
            locator_strategy="css",
            locator_value="#btn-b",
            relative_y=0.15,
        ),
    ]
    amb_match, reason = select_unambiguous_semantic_match(score_candidates(step, ambiguous))
    assert amb_match is None
    assert "Ambiguous" in reason


@pytest.mark.anyio
async def test_recovery_agent_rejects_unknown_candidate_id() -> None:
    bad_output = RecoveryAgentOutput(
        failed_step_id="step_003",
        proposal_status=RecoveryProposalStatus.CANDIDATE_FOUND,
        selected_candidate_id="cand_nonexistent",
        original_action_intent="Submit search",
        explanation="Picked nonexistent id",
    )
    valid_output = RecoveryAgentOutput(
        failed_step_id="step_003",
        proposal_status=RecoveryProposalStatus.HUMAN_REVIEW_RECOMMENDED,
        selected_candidate_id="cand_01",
        proposed_locator_strategy="css",
        proposed_locator_value="#run-catalog-filter",
        original_action_intent="Submit search",
        explanation="Selected Find Items button based on search form context.",
        uncertainty_indicators=["Button label changed from Search to Find Items."],
    )
    responses = iter([bad_output, valid_output])
    provider = MockLLMProvider(lambda _req: next(responses))
    agent = RecoveryAgent(provider)

    payload = RecoveryAgentInput(
        execution_id="exec_1",
        workflow_id="wf_1",
        workflow_name="Catalog Search",
        task_objective="Search catalog",
        failed_step_id="step_003",
        action_type="click",
        original_intent="Submit search",
        sanitized_page_url="http://localhost:8080/",
        failure_category="element_not_found",
        candidates=[
            CandidateElement(
                candidate_id="cand_01",
                tag_name="button",
                role="button",
                accessible_name="Find Items",
                locator_strategy="css",
                locator_value="#run-catalog-filter",
            )
        ],
    )

    res = await agent.run(payload, AgentContext(run_id="run_1", node_id="recovery_agent"))
    assert res.output.selected_candidate_id == "cand_01"
    assert res.output.proposal_status == RecoveryProposalStatus.HUMAN_REVIEW_RECOMMENDED
    assert res.metadata.attempts == 2


def _make_snapshot(
    snap_id: str,
    exec_id: str,
    *,
    products: list[dict],
    fp: str = "fp_laptop",
    version: int = 1,
    complete: bool = True,
) -> ResultSnapshot:
    return ResultSnapshot(
        id=snap_id,
        workflow_id="wf_1",
        workflow_version=version,
        execution_id=exec_id,
        input_fingerprint=fp,
        sanitized_inputs={"product": "Laptop"},
        created_at=datetime.now(timezone.utc),
        output_schema_version="1.0.0",
        outputs=[
            ExtractedOutput(
                output_id="products",
                name="Products",
                output_type="array",
                source_url="http://localhost:8080/",
                source_step_id="step_004",
                extracted_at=datetime.now(timezone.utc),
                value=products,
                valid=True,
            )
        ],
        sources=["http://localhost:8080/"],
        complete=complete,
    )


def test_historical_snapshot_comparator_accuracy_and_guards() -> None:
    snap1 = _make_snapshot(
        "snap_1",
        "exec_1",
        products=[
            {"id": "p1", "name": "AeroBook Pro", "price": "$1,200"},
            {"id": "p2", "name": "Studio Monitor", "price": "$400"},
        ],
    )
    # Formatting-only + reordered => zero false changes!
    snap_reordered = _make_snapshot(
        "snap_2",
        "exec_2",
        products=[
            {"id": "p2", "name": "Studio Monitor ", "price": "$400.00"},
            {"id": "p1", "name": "AeroBook Pro", "price": "$1200"},
        ],
    )
    no_diff = compare_result_snapshots(snap1, snap_reordered, current_execution_id="exec_2")
    assert no_diff.compatible is True
    assert not no_diff.added and not no_diff.removed and not no_diff.modified
    assert no_diff.unchanged_count == 2

    # Price modified + item added + item removed
    snap_changed = _make_snapshot(
        "snap_3",
        "exec_3",
        products=[
            {"id": "p1", "name": "AeroBook Pro", "price": "$1,100"},
            {"id": "p3", "name": "Echo Dock Pro", "price": "$149"},
        ],
    )
    diff = compare_result_snapshots(snap1, snap_changed, current_execution_id="exec_3")
    assert diff.compatible is True
    assert [a.record_key for a in diff.added] == ["p3"]
    assert [r.record_key for r in diff.removed] == ["p2"]
    assert len(diff.modified) == 1
    assert diff.modified[0].field_diffs[0].numeric_delta == -100.0

    # Incompatible inputs must not falsely compare Laptop vs Keyboard
    snap_other_input = _make_snapshot("snap_kb", "exec_kb", products=[], fp="fp_keyboard")
    incomp = compare_result_snapshots(snap1, snap_other_input, current_execution_id="exec_kb")
    assert incomp.compatible is False

    # Incomplete extraction must not report false removals
    snap_incomplete = _make_snapshot("snap_inc", "exec_inc", products=[], complete=False)
    inc_res = compare_result_snapshots(snap1, snap_incomplete, current_execution_id="exec_inc")
    assert inc_res.compatible is False


def test_reporter_source_attribution_and_prompt_injection_grounding() -> None:
    raw = ReporterStructuredOutput(
        title="Catalog Summary",
        executive_summary="Collected 1 item safely.",
        key_findings=[
            ReportFinding(
                id="f1",
                title="AeroBook price",
                description="AeroBook Pro listed at $1,100.",
                category="data",
                supporting_output_ids=["products", "invented_output"],
                source_urls=["http://localhost:8080/", "https://evil-injected.example.com/steal"],
            )
        ],
        source_references=["http://localhost:8080/", "https://evil-injected.example.com/steal"],
    )
    payload = ReporterInput(
        execution_id="exec_3",
        workflow_id="wf_1",
        workflow_name="Catalog Search",
        workflow_version=1,
        task_objective="Search products",
        execution_status="completed",
        duration_ms=1000,
        validated_outputs=[
            ExtractedOutput(
                output_id="products",
                name="Products",
                output_type="array",
                source_url="http://localhost:8080/",
                source_step_id="step_004",
                extracted_at=datetime.now(timezone.utc),
                value=[{"name": "AeroBook Pro", "price": "$1,100"}],
                valid=True,
            )
        ],
        source_references=["http://localhost:8080/"],
    )
    grounded = validate_and_ground_report_output(raw, payload)
    assert grounded.source_references == ["http://localhost:8080/"]
    assert grounded.key_findings[0].source_urls == ["http://localhost:8080/"]
    assert grounded.key_findings[0].supporting_output_ids == ["products"]


def test_phase3_execution_endpoints_and_ai_fallback(tmp_path: Path) -> None:
    class FailingLLMProvider(MockLLMProvider):
        async def generate_structured(self, request):
            raise RuntimeError("Simulated provider outage")

    db_file = tmp_path / "phase3_test.db"
    settings = Settings(
        app_env="test",
        sqlite_db_path=str(db_file),
        allowed_demo_origins=["http://localhost:8080"],
    )
    app = create_app(settings=settings, provider_override=FailingLLMProvider([]))

    with TestClient(app) as client:
        now = datetime.now(timezone.utc)
        exec_rec = ExecutionRecord(
            execution_id="exec_p3_01",
            run_id="exec_p3_01",
            workflow_id="wf_p3_01",
            workflow_name="Catalog Search",
            workflow_version=1,
            trigger_type=TriggerType.MANUAL,
            sanitized_inputs={"product": "Laptop"},
            execution_mode=ExecutionMode.HEADED,
            status=ExecutionStatus.COMPLETED,
            validation_status=OutcomeValidationStatus.OUTCOME_VALIDATED,
            started_at=now,
            completed_at=now,
            duration_ms=850,
            completed_step_count=2,
            total_steps=2,
            step_results=[
                StepExecutionResult(
                    step_id="step_001",
                    step_name="Click Search",
                    action_type="click",
                    status=ExecutionStatus.SUCCEEDED,
                    started_at=now,
                    completed_at=now,
                    duration_ms=200,
                    recovery_tier_used=2,
                    selector_used="css=#run-catalog-filter",
                )
            ],
            extracted_outputs=[
                ExtractedOutput(
                    output_id="products",
                    name="Products",
                    output_type="array",
                    source_url="http://localhost:8080/",
                    source_step_id="step_002",
                    extracted_at=now,
                    value=[{"id": "p1", "name": "AeroBook Pro", "price": "$1,200"}],
                    valid=True,
                )
            ],
            sources_checked=["http://localhost:8080/"],
            summary=ExecutionSummaryReport(
                workflow_id="wf_p3_01",
                workflow_name="Catalog Search",
                execution_id="exec_p3_01",
                status=ExecutionStatus.COMPLETED,
                trigger_type=TriggerType.MANUAL,
                started_at=now,
                completed_at=now,
                duration_ms=850,
                total_steps=2,
                completed_steps=2,
                failed_steps=0,
                results_validated=True,
                validation_status=OutcomeValidationStatus.OUTCOME_VALIDATED,
                extracted_output_counts={"products": 1},
                sources_checked=["http://localhost:8080/"],
                summary_text="Completed 2/2 steps",
            ),
        )
        app.state.execution_repo.create(exec_rec)
        app.state.recovery_repo.create_attempt(
            RecoveryAttemptRecord(
                id="recatt_1",
                execution_id="exec_p3_01",
                workflow_id="wf_p3_01",
                workflow_version=1,
                step_id="step_001",
                step_name="Click Search",
                failure_class=FailureClass.ELEMENT_NOT_FOUND,
                tier=RecoveryTier.TIER2_SEMANTIC,
                status="succeeded",
                original_selector="css=#search-submit-btn",
                proposed_locator="css=#run-catalog-filter",
                explanation="Matched Find Items semantically.",
                score=0.81,
                validation_passed=True,
                duration_ms=45,
                created_at=now,
            )
        )
        app.state.recovery_repo.save_verified_repair(
            VerifiedRepairRecord(
                id="rep_1",
                workflow_id="wf_p3_01",
                workflow_version=1,
                step_id="step_001",
                original_selector="css=#search-submit-btn",
                replacement_strategy="css",
                replacement_value="#run-catalog-filter",
                recovery_tier=RecoveryTier.TIER2_SEMANTIC,
                validation_evidence="Validated click",
                created_at=now,
                last_verified_at=now,
            )
        )

        rec_resp = client.get("/api/v1/executions/exec_p3_01/recovery")
        assert rec_resp.status_code == 200
        assert len(rec_resp.json()) == 1

        cmp_resp = client.get("/api/v1/executions/exec_p3_01/comparison")
        assert cmp_resp.status_code == 200
        assert cmp_resp.json()["compatible"] is False

        # Trigger AI report when LLM fails -> must gracefully return deterministic fallback!
        rpt_resp = client.post(
            "/api/v1/executions/exec_p3_01/report",
            json={"mode": "ai", "regenerate": True},
        )
        assert rpt_resp.status_code == 200
        rpt_body = rpt_resp.json()
        assert rpt_body["generation_mode"] == "deterministic"
        assert rpt_body["status"] == ReportingStatus.FAILED.value
        assert "AeroBook Pro" or "Products" in rpt_body["key_findings"][0]["title"]
        assert rpt_body["recovery_summary"] is not None

        # Pending recovery returns null cleanly when idle
        assert client.get("/api/v1/executions/exec_p3_01/recovery/pending").json() is None


@pytest.mark.anyio
async def test_reporting_service_upgrades_cached_deterministic_report_to_ai(tmp_path: Path) -> None:
    from app.database.execution_repository import (
        SQLiteRunEventRepository,
        SQLiteSnapshotRepository,
    )
    from app.database.phase3_repository import SQLiteRecoveryRepository, SQLiteReportRepository
    from app.orchestrator.events import RunEventManager
    from app.reporting.report_builder import build_deterministic_report
    from app.schemas.report import ReportMode
    from app.services.reporting_service import ReportingService

    db_path = tmp_path / "echo_upgrade.db"
    snap_repo = SQLiteSnapshotRepository(db_path)
    rec_repo = SQLiteRecoveryRepository(db_path)
    rpt_repo = SQLiteReportRepository(db_path)
    snap_repo.initialize()
    rec_repo.initialize()
    rpt_repo.initialize()
    events = RunEventManager(SQLiteRunEventRepository(db_path))

    now = datetime.now(timezone.utc)
    exec_rec = ExecutionRecord(
        execution_id="exec_upgrade_1",
        run_id="exec_upgrade_1",
        workflow_id="wf_u1",
        workflow_name="Catalog Search",
        workflow_version=1,
        trigger_type=TriggerType.MANUAL,
        execution_mode=ExecutionMode.HEADED,
        status=ExecutionStatus.COMPLETED,
        validation_status=OutcomeValidationStatus.OUTCOME_VALIDATED,
        started_at=now,
        completed_at=now,
        duration_ms=250,
        completed_step_count=1,
        total_steps=1,
        sources_checked=["http://localhost:8080/"],
    )
    det_report = build_deterministic_report(
        exec_rec,
        task_objective="Search catalog",
        comparison=None,
        recovery_attempts=[],
    )
    rpt_repo.save_report(det_report)

    ai_provider = MockLLMProvider(
        lambda _req: ReporterStructuredOutput(
            title="Catalog Search",
            executive_summary="AI summary confirmed catalog search completed.",
            accomplishments=["Searched catalog"],
            source_references=["http://localhost:8080/"],
        )
    )
    service = ReportingService(
        snapshot_repo=snap_repo,
        recovery_repo=rec_repo,
        report_repo=rpt_repo,
        event_manager=events,
        llm_resolver=lambda: ai_provider,
        model_name="gemini-2.5-flash",
    )

    upgraded = await service.generate_execution_report(
        exec_rec,
        task_objective="Search catalog",
        mode=ReportMode.AI,
        regenerate=False,
        emit_events=False,
    )
    assert upgraded.generation_mode == "ai"
    assert upgraded.executive_summary == "AI summary confirmed catalog search completed."
