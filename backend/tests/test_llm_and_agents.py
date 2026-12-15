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
from app.agents.reporter.schemas import ReporterInput, ReporterStructuredOutput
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
async def test_reporter_agent_generates_structured_output_in_phase3() -> None:
    expected = ReporterStructuredOutput(
        title="Test Execution Report",
        executive_summary="Completed test workflow successfully.",
        accomplishments=["Completed test action"],
        source_references=["http://localhost:8080/"],
    )
    reporter = ReporterAgent(MockLLMProvider(lambda _req: expected))
    res = await reporter.run(
        ReporterInput(
            execution_id="exec_1",
            workflow_id="wf_1",
            workflow_name="Test",
            workflow_version=1,
            task_objective="Test objective",
            execution_status="completed",
            duration_ms=420,
            validated_outputs=[],
            source_references=["http://localhost:8080/"],
        ),
        AgentContext(run_id="run_r", node_id="reporter_agent"),
    )
    assert res.output.title == "Test Execution Report"
    assert res.output.source_references == ["http://localhost:8080/"]


@pytest.mark.anyio
async def test_gemini_provider_falls_back_on_503_server_error(monkeypatch) -> None:
    from google.genai import errors as genai_errors
    from pydantic import BaseModel

    from app.providers.llm import gemini_provider as gp

    class _MiniOutput(BaseModel):
        message: str

    calls: list[tuple[str, object]] = []

    class _FakeModels:
        async def generate_content(self, *, model: str, contents: str, config):
            calls.append((model, getattr(config, "thinking_config", None)))
            if model == "gemini-3.5-flash":
                raise genai_errors.ServerError(503, {"error": {"message": "overloaded"}}, None)
            return type(
                "_Resp",
                (),
                {
                    "text": '{"message": "ok from fallback"}',
                    "usage_metadata": type(
                        "_Usage", (), {"prompt_token_count": 10, "candidates_token_count": 5}
                    )(),
                },
            )()

    class _FakeClient:
        aio = type("_Aio", (), {"models": _FakeModels()})()

    monkeypatch.setattr(gp, "_build_genai_client", lambda _key: _FakeClient())

    provider = gp.GeminiLLMProvider(
        api_key="test-key-1234",
        default_model="gemini-3.5-flash",
        fallback_models=["gemini-3.5-flash-lite"],
    )
    res = await provider.generate_structured(
        LLMRequest(
            system_prompt="Return JSON.",
            user_prompt="Hello",
            output_schema=_MiniOutput,
            max_retries=1,
            timeout_seconds=5,
        )
    )
    assert res.parsed.message == "ok from fallback"
    assert res.model == "gemini-3.5-flash-lite"
    assert [m for m, _ in calls] == [
        "gemini-3.5-flash",
        "gemini-3.5-flash",
        "gemini-3.5-flash-lite",
    ]
    assert calls[0][1] is not None
    assert calls[2][1] is None


@pytest.mark.anyio
async def test_gemini_provider_advances_past_404_model(monkeypatch) -> None:
    from google.genai import errors as genai_errors
    from pydantic import BaseModel

    from app.providers.llm import gemini_provider as gp

    class _MiniOutput(BaseModel):
        message: str

    calls: list[str] = []

    class _FakeModels:
        async def generate_content(self, *, model: str, contents: str, config):
            calls.append(model)
            if model in ("gemini-3.5-flash", "gemini-2.5-flash"):
                raise genai_errors.ClientError(404, {"error": {"message": "not found"}}, None)
            return type(
                "_Resp",
                (),
                {
                    "text": '{"message": "ok from 3.1 lite"}',
                    "usage_metadata": type(
                        "_Usage", (), {"prompt_token_count": 8, "candidates_token_count": 4}
                    )(),
                },
            )()

    class _FakeClient:
        aio = type("_Aio", (), {"models": _FakeModels()})()

    monkeypatch.setattr(gp, "_build_genai_client", lambda _key: _FakeClient())

    provider = gp.GeminiLLMProvider(
        api_key="test-key-1234",
        default_model="gemini-3.5-flash",
        fallback_models=["gemini-2.5-flash", "gemini-3.1-flash-lite"],
    )
    res = await provider.generate_structured(
        LLMRequest(
            system_prompt="Return JSON.",
            user_prompt="Hello",
            output_schema=_MiniOutput,
            max_retries=1,
            timeout_seconds=5,
        )
    )
    assert res.parsed.message == "ok from 3.1 lite"
    assert res.model == "gemini-3.1-flash-lite"
    assert calls == ["gemini-3.5-flash", "gemini-2.5-flash", "gemini-3.1-flash-lite"]
