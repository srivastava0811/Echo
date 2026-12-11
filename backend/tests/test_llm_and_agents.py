"""Unit tests for MockLLMProvider, InterpreterAgent, WorkflowBuilderAgent, and ReporterAgent."""

from __future__ import annotations

import asyncio

import pytest

from app.agents.base_agent import AgentContext
from app.agents.interpreter.agent import InterpreterAgent
from app.agents.interpreter.schemas import (
    ActionOrigin,
    InterpretationResult,
    InterpretedAction,
    InterpreterInput,
)
from app.agents.interpreter.tools import build_interpreter_input_dict
from app.agents.reporter.agent import ReporterAgent
from app.agents.reporter.schemas import ReporterAgentInput
from app.schemas.execution import ExecutionRecord, ExecutionStatus
from app.agents.workflow_builder.agent import WorkflowBuilderAgent
from app.agents.workflow_builder.schemas import WorkflowBuilderInput
from app.agents.workflow_builder.tools import assemble_trusted_workflow
from app.core.exceptions import AppError
from app.providers.llm.base import BaseLLMProvider, LLMProviderError, LLMRequest
from app.providers.llm.mock_provider import MockLLMProvider
from app.recording.event_processor import process_recording_request
from app.schemas.action import WorkflowActionType
from app.schemas.events import RunEventType
from app.schemas.recording import RecordingCreateRequest
from tests.conftest import make_valid_recording_payload


@pytest.mark.anyio
async def test_interpreter_and_workflow_builder_happy_path() -> None:
    req = RecordingCreateRequest.model_validate(make_valid_recording_payload("rec_agent_01"))
    session = process_recording_request(
        payload=req,
        allowed_demo_origins=["http://localhost:8080"],
        max_events=50,
    )

    events_emitted: list[tuple[RunEventType, str]] = []

    async def _emit(event_type, node_id, status, message, duration_ms, metadata):
        events_emitted.append((event_type, node_id))

    provider = MockLLMProvider()
    interpreter = InterpreterAgent(provider)
    interp_input = InterpreterInput.model_validate(build_interpreter_input_dict(session))
    interp_res = await interpreter.run(
        interp_input,
        AgentContext(run_id="run_test", node_id="interpreter_agent", emit_event=_emit),
    )

    assert interp_res.metadata.is_mock is True
    assert interp_res.output.actions
    assert len(interp_res.output.candidate_variables) >= 1

    builder = WorkflowBuilderAgent(provider)
    builder_res = await builder.run(
        WorkflowBuilderInput(
            recording_id=session.id,
            authorized_origin=session.authorized_origin,
            start_url=session.start_url,
            interpretation=interp_res.output,
            events=interp_input.events,
            supported_actions=interp_input.supported_actions,
        ),
        AgentContext(run_id="run_test", node_id="workflow_builder_agent", emit_event=_emit),
    )

    wf = assemble_trusted_workflow(
        builder_res.output,
        session,
        allowed_execution_origins=["http://localhost:8080"],
    )
    assert wf.source_recording_id == "rec_agent_01"
    assert wf.permissions.allowed_origins == ["http://localhost:8080"]
    assert wf.permissions.allow_external_navigation is False
    assert (RunEventType.AGENT_STARTED, "interpreter_agent") in events_emitted
    assert (RunEventType.AGENT_COMPLETED, "workflow_builder_agent") in events_emitted


@pytest.mark.anyio
async def test_interpreter_filters_hallucinated_event_ids_and_rejects_unknown_var() -> None:
    req = RecordingCreateRequest.model_validate(make_valid_recording_payload("rec_agent_02"))
    session = process_recording_request(
        payload=req,
        allowed_demo_origins=["http://localhost:8080"],
        max_events=50,
    )
    interp_input = InterpreterInput.model_validate(build_interpreter_input_dict(session))

    def _bad_var_responder(_request: LLMRequest) -> InterpretationResult:
        return InterpretationResult(
            task_objective="Search catalog",
            suggested_workflow_name="Bad Var Test",
            description="Test",
            actions=[
                InterpretedAction(
                    action_index=1,
                    action_type=WorkflowActionType.FILL,
                    intent="Enter term",
                    origin=ActionOrigin.DEMONSTRATED,
                    source_event_ids=["evt_does_not_exist"],
                    target_description="Search input",
                    variable_id="undeclared_var",
                )
            ],
        )

    interpreter = InterpreterAgent(MockLLMProvider(responder=_bad_var_responder), max_retries=0)
    with pytest.raises(LLMProviderError) as exc_info:
        await interpreter.run(
            interp_input,
            AgentContext(run_id="run_err", node_id="interpreter_agent"),
        )
    assert exc_info.value.code == "AGENT_EXECUTION_FAILED"


@pytest.mark.anyio
async def test_agent_retries_once_on_domain_error_and_normalizes_provider_error() -> None:
    req = RecordingCreateRequest.model_validate(make_valid_recording_payload("rec_retry"))
    session = process_recording_request(
        payload=req,
        allowed_demo_origins=["http://localhost:8080"],
        max_events=50,
    )
    interp_input = InterpreterInput.model_validate(build_interpreter_input_dict(session))

    provider = MockLLMProvider(
        fail_with=LLMProviderError(
            "RATE_LIMIT",
            "Upstream 429 rate limit",
            retryable=False,
        )
    )
    interpreter = InterpreterAgent(provider, max_retries=1)
    with pytest.raises(LLMProviderError) as exc_info:
        await interpreter.run(
            interp_input, AgentContext(run_id="run_fail", node_id="interpreter_agent")
        )
    assert exc_info.value.code == "AGENT_EXECUTION_FAILED"
    assert provider.call_count == 1


@pytest.mark.anyio
async def test_agent_timeout_handling() -> None:
    class _SlowProvider(BaseLLMProvider):
        provider_name = "slow-mock"
        is_mock = True

        async def generate_structured(self, request):
            try:
                await asyncio.wait_for(asyncio.sleep(2.0), timeout=0.05)
            except asyncio.TimeoutError as exc:
                raise LLMProviderError("TIMEOUT", "LLM request timed out", retryable=False) from exc
            raise AssertionError("Should have timed out")

    req = RecordingCreateRequest.model_validate(make_valid_recording_payload("rec_to"))
    session = process_recording_request(
        payload=req,
        allowed_demo_origins=["http://localhost:8080"],
        max_events=50,
    )
    interp_input = InterpreterInput.model_validate(build_interpreter_input_dict(session))
    interpreter = InterpreterAgent(_SlowProvider(), timeout_seconds=1, max_retries=0)  # type: ignore[arg-type]
    with pytest.raises(LLMProviderError) as exc_info:
        await interpreter.run(
            interp_input, AgentContext(run_id="run_to", node_id="interpreter_agent")
        )
    assert exc_info.value.code == "AGENT_EXECUTION_FAILED"


@pytest.mark.anyio
async def test_reporter_agent_raises_not_implemented_in_phase2() -> None:
    from datetime import datetime, timezone

    reporter = ReporterAgent(MockLLMProvider())
    dummy_exec = ExecutionRecord(
        execution_id="exec_1",
        run_id="run_r",
        workflow_id="wf_1",
        workflow_name="Test",
        workflow_version=1,
        status=ExecutionStatus.COMPLETED,
        started_at=datetime.now(timezone.utc),
    )
    with pytest.raises(NotImplementedError):
        await reporter.run(
            ReporterAgentInput(
                workflow_id="wf_1",
                workflow_name="Test",
                task_objective="Test objective",
                execution_record=dummy_exec,
                validated_outputs=[],
            ),
            AgentContext(run_id="run_r", node_id="reporter_agent"),
        )
