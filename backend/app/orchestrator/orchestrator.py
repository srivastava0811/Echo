"""Deterministic workflow generation & execution orchestrator."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
import time
from typing import Any
from uuid import uuid4

from app.agents.base_agent import AgentContext
from app.agents.interpreter.agent import InterpreterAgent
from app.agents.interpreter.schemas import InterpreterInput
from app.agents.interpreter.tools import build_interpreter_input_dict
from app.agents.workflow_builder.agent import WorkflowBuilderAgent
from app.agents.workflow_builder.schemas import WorkflowBuilderInput
from app.agents.workflow_builder.tools import assemble_trusted_workflow
from app.core.config import Settings
from app.core.exceptions import AppError
from app.core.logging import get_logger
from app.database.base import RecordingRepository
from app.database.execution_repository import (
    SQLiteExecutionRepository,
    SQLiteGenerationRepository,
    SQLiteSnapshotRepository,
)
from app.database.phase3_repository import (
    SQLiteRecoveryRepository,
    SQLiteReportRepository,
)
from app.database.workflow_repository import (
    SQLiteWorkflowRepository,
    compute_workflow_approval_hash,
)
from app.engine.action_registry import ActionRegistry
from app.engine.browser_manager import BrowserManager
from app.engine.executor import WorkflowExecutor
from app.engine.recovery.recovery_manager import RecoveryManager
from app.engine.variable_resolver import VariableResolver
from app.orchestrator.events import RunEventManager
from app.orchestrator.state import RunControlRegistry
from app.providers.llm.base import BaseLLMProvider
from app.providers.llm.gemini_provider import GeminiLLMProvider
from app.reporting.execution_summary import build_execution_summary
from app.reporting.snapshot_manager import maybe_create_snapshot
from app.schemas.events import (
    GenerationRunRecord,
    GenerationRunStatus,
    GenerationStartResponse,
    RunEventType,
)
from app.schemas.execution import (
    ExecutionMode,
    ExecutionRecord,
    ExecutionRequest,
    ExecutionStatus,
    OutcomeValidationStatus,
    TriggerType,
)
from app.schemas.recovery import PendingRecoveryApproval, RecoveryDecisionRequest
from app.schemas.monitor import ReportingPolicyMode, MonitorExecutionPolicy
from app.engine.execution_budget import ExecutionBudget, current_budget
from app.schemas.report import ExecutionReport, ReportMode, SnapshotComparisonResult
from app.schemas.workflow import WorkflowRecord, WorkflowStatus
from app.security.policy_validator import validate_workflow_security_policy
from app.services.reporting_service import ReportingService
from app.services.workflow_validation_service import validate_workflow_payload
from app.services.workflow_compiler import compile_workflow

logger = get_logger("echo.orchestrator")


class EchoOrchestrator:
    """Deterministic Python orchestrator coordinating agents, validators, persistence, and execution."""

    def __init__(
        self,
        *,
        settings: Settings,
        recording_repo: RecordingRepository,
        workflow_repo: SQLiteWorkflowRepository,
        generation_repo: SQLiteGenerationRepository,
        execution_repo: SQLiteExecutionRepository,
        snapshot_repo: SQLiteSnapshotRepository,
        recovery_repo: SQLiteRecoveryRepository,
        report_repo: SQLiteReportRepository,
        event_manager: RunEventManager,
        run_control: RunControlRegistry,
        browser_manager: BrowserManager,
        provider_override: BaseLLMProvider | None = None,
    ) -> None:
        self.settings = settings
        self.recording_repo = recording_repo
        self.workflow_repo = workflow_repo
        self.generation_repo = generation_repo
        self.execution_repo = execution_repo
        self.snapshot_repo = snapshot_repo
        self.recovery_repo = recovery_repo
        self.report_repo = report_repo
        self.event_manager = event_manager
        self.run_control = run_control
        self.browser_manager = browser_manager
        self.provider_override = provider_override
        self.recovery_manager = RecoveryManager(
            recovery_repo=recovery_repo,
            event_manager=event_manager,
            llm_resolver=self._try_resolve_llm_provider,
            model_name=settings.gemini_model,
        )
        self.reporting_service = ReportingService(
            snapshot_repo=snapshot_repo,
            recovery_repo=recovery_repo,
            report_repo=report_repo,
            event_manager=event_manager,
            llm_resolver=self._try_resolve_llm_provider,
            model_name=settings.gemini_model,
        )
        self.executor = WorkflowExecutor(
            browser_manager=browser_manager,
            action_registry=ActionRegistry(),
            event_manager=event_manager,
            run_control=run_control,
            recovery_manager=self.recovery_manager,
        )

    def _try_resolve_llm_provider(self) -> BaseLLMProvider | None:
        if self.provider_override is not None:
            return self.provider_override
        if self.settings.gemini_api_key.strip():
            return GeminiLLMProvider(
                api_key=self.settings.gemini_api_key,
                default_model=self.settings.gemini_model,
                fallback_models=self.settings.gemini_fallback_models,
            )
        return None

    def _resolve_llm_provider(self) -> BaseLLMProvider:
        if self.provider_override is not None:
            return self.provider_override
        if self.settings.gemini_api_key.strip():
            return GeminiLLMProvider(
                api_key=self.settings.gemini_api_key,
                default_model=self.settings.gemini_model,
                fallback_models=self.settings.gemini_fallback_models,
            )
        raise AppError(
            code="AI_PROVIDER_UNCONFIGURED",
            message="Gemini API key is not configured. Set GEMINI_API_KEY in backend/.env.",
            status_code=503,
        )

    async def start_generation(self, recording_id: str) -> GenerationStartResponse:
        """Start asynchronous workflow generation from an existing sanitized recording."""
        session = self.recording_repo.get_by_id(recording_id)
        if session is None:
            raise AppError(
                code="RECORDING_NOT_FOUND",
                message=f"Recording '{recording_id}' was not found.",
                status_code=404,
            )

        existing = self.generation_repo.find_active_by_recording(recording_id)
        if existing is not None:
            raise AppError(
                code="GENERATION_ALREADY_ACTIVE",
                message=f"Generation run '{existing.id}' is already running for recording '{recording_id}'.",
                status_code=409,
                details={"generation_id": existing.id},
            )

        provider = self._resolve_llm_provider()

        generation_id = f"gen_{uuid4().hex[:12]}"
        run_record = GenerationRunRecord(
            id=generation_id,
            recording_id=recording_id,
            status=GenerationRunStatus.RUNNING,
            started_at=datetime.now(timezone.utc),
        )
        self.generation_repo.create(run_record)

        task = asyncio.create_task(
            self._run_generation_pipeline(generation_id, recording_id, provider)
        )
        self.run_control.register_task(generation_id, task)
        return GenerationStartResponse(
            generation_id=generation_id,
            run_id=generation_id,
            recording_id=recording_id,
            status=GenerationRunStatus.RUNNING,
        )

    async def cancel_generation(self, generation_id: str) -> GenerationRunRecord:
        run_record = self.generation_repo.get_by_id(generation_id)
        if run_record is None:
            raise AppError(
                code="GENERATION_NOT_FOUND",
                message=f"Generation run '{generation_id}' was not found.",
                status_code=404,
            )
        if run_record.status in (
            GenerationRunStatus.COMPLETED,
            GenerationRunStatus.FAILED,
            GenerationRunStatus.CANCELLED,
        ):
            return run_record

        cancelled_task = self.run_control.request_cancel(generation_id)
        if not cancelled_task:
            run_record.status = GenerationRunStatus.CANCELLED
            run_record.completed_at = datetime.now(timezone.utc)
            run_record.error_message = "Cancelled by user."
            self.generation_repo.update(run_record)
            await self.event_manager.emit(
                generation_id,
                RunEventType.GENERATION_CANCELLED,
                "user_approval",
                "cancelled",
                "Generation run cancelled by user.",
            )
            await self.event_manager.close_run(generation_id)
        return self.generation_repo.get_by_id(generation_id) or run_record

    async def _run_generation_pipeline(
        self,
        generation_id: str,
        recording_id: str,
        provider: BaseLLMProvider,
    ) -> None:
        t0 = time.perf_counter()
        run_record = self.generation_repo.get_by_id(generation_id)
        if run_record is None:
            return

        async def _agent_emit(
            event_type: RunEventType,
            node_id: str,
            status: str,
            message: str,
            duration_ms: int | None,
            metadata: dict[str, Any],
        ) -> None:
            await self.event_manager.emit(
                generation_id,
                event_type,
                node_id,
                status,
                message,
                duration_ms=duration_ms,
                metadata=metadata,
            )

        try:
            await self.event_manager.emit(
                generation_id,
                RunEventType.GENERATION_STARTED,
                "recording_input",
                "running",
                f"Loading sanitized recording '{recording_id}'",
                metadata={"recording_id": recording_id},
            )

            session = self.recording_repo.get_by_id(recording_id)
            if session is None or not session.events:
                raise AppError(
                    code="INVALID_RECORDING",
                    message="Recording does not exist or contains zero sanitized events.",
                    status_code=422,
                )

            await self.event_manager.emit(
                generation_id,
                RunEventType.STEP_COMPLETED,
                "recording_input",
                "succeeded",
                f"Loaded {session.event_count} sanitized event(s) from {session.authorized_origin}",
                duration_ms=int((time.perf_counter() - t0) * 1000),
                metadata={"event_count": session.event_count, "origin": session.authorized_origin},
            )

            if self.run_control.is_cancelled(generation_id):
                raise asyncio.CancelledError()

            # Stage 2: Deterministic recording validation
            val_t0 = time.perf_counter()
            await self.event_manager.emit(
                generation_id,
                RunEventType.VALIDATION_STARTED,
                "recording_validation",
                "running",
                "Validating recording origin and event integrity",
            )
            from app.utils.urls import normalize_origin

            allowed_set = {
                normalize_origin(o)
                for o in (
                    self.settings.allowed_demo_origins
                    + self.settings.allowed_execution_origins
                )
            }
            if normalize_origin(session.authorized_origin) not in allowed_set:
                raise AppError(
                    code="UNAUTHORIZED_ORIGIN",
                    message=f"Recording origin '{session.authorized_origin}' is not authorized.",
                    status_code=403,
                )
            await self.event_manager.emit(
                generation_id,
                RunEventType.VALIDATION_COMPLETED,
                "recording_validation",
                "succeeded",
                "Recording integrity and origin allowlist verified",
                duration_ms=int((time.perf_counter() - val_t0) * 1000),
            )

            if self.run_control.is_cancelled(generation_id):
                raise asyncio.CancelledError()

            # Stage 3: Interpreter Agent
            interp_payload = InterpreterInput.model_validate(
                build_interpreter_input_dict(session)
            )
            interpreter = InterpreterAgent(
                provider,
                model=self.settings.gemini_model,
                timeout_seconds=self.settings.ai_request_timeout_seconds,
                max_retries=self.settings.ai_max_retries,
            )
            interp_result = await interpreter.run(
                interp_payload,
                AgentContext(
                    run_id=generation_id,
                    node_id="interpreter_agent",
                    emit_event=_agent_emit,
                ),
            )

            if self.run_control.is_cancelled(generation_id):
                raise asyncio.CancelledError()

            # Stage 4: Interpretation Validation
            ival_t0 = time.perf_counter()
            await self.event_manager.emit(
                generation_id,
                RunEventType.VALIDATION_STARTED,
                "interpretation_validation",
                "running",
                "Verifying Interpreter output against domain rules",
            )
            interp = interp_result.output
            run_record.interpreter_summary = interp.model_dump(mode="json")
            run_record.model_calls += interp_result.metadata.attempts
            run_record.total_input_tokens += interp_result.metadata.input_tokens or 0
            run_record.total_output_tokens += interp_result.metadata.output_tokens or 0
            run_record.estimated_cost_usd += interp_result.metadata.estimated_cost_usd
            self.generation_repo.update(run_record)

            await self.event_manager.emit(
                generation_id,
                RunEventType.VALIDATION_COMPLETED,
                "interpretation_validation",
                "succeeded",
                (
                    f"Validated {len(interp.actions)} action(s), "
                    f"{len(interp.candidate_variables)} variable(s), "
                    f"{len(interp.candidate_outputs)} output(s)"
                ),
                duration_ms=int((time.perf_counter() - ival_t0) * 1000),
                metadata={
                    "variable_count": len(interp.candidate_variables),
                    "output_count": len(interp.candidate_outputs),
                    "proposed_count": len(interp.proposed_additional_actions),
                },
            )

            if self.run_control.is_cancelled(generation_id):
                raise asyncio.CancelledError()

            # Stage 5: Workflow Builder Agent
            builder_input = WorkflowBuilderInput(
                recording_id=session.id,
                authorized_origin=session.authorized_origin,
                start_url=session.start_url,
                interpretation=interp,
                events=interp_payload.events,
                supported_actions=interp_payload.supported_actions,
            )
            builder = WorkflowBuilderAgent(
                provider,
                model=self.settings.gemini_model,
                timeout_seconds=self.settings.ai_request_timeout_seconds,
                max_retries=self.settings.ai_max_retries,
            )
            builder_result = await builder.run(
                builder_input,
                AgentContext(
                    run_id=generation_id,
                    node_id="workflow_builder_agent",
                    emit_event=_agent_emit,
                ),
            )

            run_record.model_calls += builder_result.metadata.attempts
            run_record.total_input_tokens += builder_result.metadata.input_tokens or 0
            run_record.total_output_tokens += builder_result.metadata.output_tokens or 0
            run_record.estimated_cost_usd += builder_result.metadata.estimated_cost_usd

            if self.run_control.is_cancelled(generation_id):
                raise asyncio.CancelledError()

            # Stage 6: Authoritative Schema Validation + Trusted Assembly
            sval_t0 = time.perf_counter()
            await self.event_manager.emit(
                generation_id,
                RunEventType.VALIDATION_STARTED,
                "schema_validation",
                "running",
                "Validating WorkflowDefinition schema and cross-field constraints",
            )
            workflow_def = assemble_trusted_workflow(
                builder_result.output,
                session,
                allowed_execution_origins=self.settings.allowed_execution_origins,
            )
            workflow_def, validation_res = compile_workflow(workflow_def, correct_order=True)
            await self.event_manager.emit(generation_id, RunEventType.VALIDATION_COMPLETED,
                "workflow_compiler", "succeeded" if validation_res.valid else "failed",
                "Workflow compiled" if validation_res.valid else "Workflow needs corrections before approval",
                metadata={"diagnostics": [d.model_dump() for d in validation_res.diagnostics]})
            # Logical compiler errors remain on the schema-valid editable draft.

            await self.event_manager.emit(
                generation_id,
                RunEventType.VALIDATION_COMPLETED,
                "schema_validation",
                "succeeded",
                f"Schema validated ({len(workflow_def.steps)} steps, {len(workflow_def.inputs)} inputs)",
                duration_ms=int((time.perf_counter() - sval_t0) * 1000),
            )

            # Stage 7: Trusted Backend Security Policy Validation
            pol_t0 = time.perf_counter()
            await self.event_manager.emit(
                generation_id,
                RunEventType.VALIDATION_STARTED,
                "security_policy",
                "running",
                "Verifying domain, origin, and action security policy",
            )
            validate_workflow_security_policy(
                workflow_def, self.settings.allowed_execution_origins
            )
            await self.event_manager.emit(
                generation_id,
                RunEventType.VALIDATION_COMPLETED,
                "security_policy",
                "succeeded",
                "Trusted security policy verified",
                duration_ms=int((time.perf_counter() - pol_t0) * 1000),
                metadata={"allowed_origins": workflow_def.permissions.allowed_origins},
            )

            # Stage 8: Persist Workflow Draft
            save_t0 = time.perf_counter()
            now = datetime.now(timezone.utc)
            wf_record = WorkflowRecord(
                id=workflow_def.id,
                name=workflow_def.name,
                description=workflow_def.description,
                version=workflow_def.version,
                status=WorkflowStatus.DRAFT,
                source_recording_id=session.id,
                generation_run_id=generation_id,
                definition=workflow_def,
                validation_result=validation_res,
                interpretation_json=interp.model_dump(mode="json"),
                proposed_actions_count=len(interp.proposed_additional_actions),
                approval_hash=None,
                approved_version=None,
                approved_at=None,
                created_at=now,
                updated_at=now,
            )
            self.workflow_repo.create(wf_record)
            await self.event_manager.emit(
                generation_id,
                RunEventType.STEP_COMPLETED,
                "persist_draft",
                "succeeded",
                f"Saved workflow draft '{wf_record.id}'",
                duration_ms=int((time.perf_counter() - save_t0) * 1000),
                metadata={"workflow_id": wf_record.id},
            )

            # Stage 9: Await Explicit User Review & Approval
            await self.event_manager.emit(
                generation_id,
                RunEventType.APPROVAL_REQUIRED,
                "user_approval",
                "waiting",
                "Workflow draft ready for human review and approval" if validation_res.valid else "Draft saved; correct blocking validation issues before approval",
                metadata={
                    "workflow_id": wf_record.id,
                    "proposed_actions_count": wf_record.proposed_actions_count,
                },
            )

            run_record.status = GenerationRunStatus.COMPLETED
            run_record.workflow_id = wf_record.id
            run_record.completed_at = datetime.now(timezone.utc)
            run_record.duration_ms = int((time.perf_counter() - t0) * 1000)
            self.generation_repo.update(run_record)

            await self.event_manager.emit(
                generation_id,
                RunEventType.GENERATION_COMPLETED,
                "user_approval",
                "waiting",
                f"Generated workflow draft '{wf_record.name}' ({wf_record.id})" + ("; corrections required" if not validation_res.valid else ""),
                duration_ms=run_record.duration_ms,
                metadata={
                    "workflow_id": wf_record.id,
                    "model_calls": run_record.model_calls,
                    "total_input_tokens": run_record.total_input_tokens,
                    "total_output_tokens": run_record.total_output_tokens,
                    "estimated_cost_usd": round(run_record.estimated_cost_usd, 6),
                    "workflow_valid": validation_res.valid,
                },
            )

        except asyncio.CancelledError:
            run_record.status = GenerationRunStatus.CANCELLED
            run_record.completed_at = datetime.now(timezone.utc)
            run_record.duration_ms = int((time.perf_counter() - t0) * 1000)
            run_record.error_message = "Generation cancelled."
            self.generation_repo.update(run_record)
            await self.event_manager.emit(
                generation_id,
                RunEventType.GENERATION_CANCELLED,
                "user_approval",
                "cancelled",
                "Workflow generation cancelled",
                duration_ms=run_record.duration_ms,
            )
        except Exception as exc:
            err_msg = exc.message if isinstance(exc, AppError) else str(exc)[:600]
            logger.error(
                "Generation pipeline failed",
                extra={"generation_id": generation_id, "error": err_msg},
            )
            run_record.status = GenerationRunStatus.FAILED
            run_record.completed_at = datetime.now(timezone.utc)
            run_record.duration_ms = int((time.perf_counter() - t0) * 1000)
            run_record.error_message = err_msg
            self.generation_repo.update(run_record)
            await self.event_manager.emit(
                generation_id,
                RunEventType.GENERATION_FAILED,
                "user_approval",
                "failed",
                f"Generation failed: {err_msg}",
                duration_ms=run_record.duration_ms,
                metadata={"error": err_msg},
            )
        finally:
            await self.event_manager.close_run(generation_id)

    async def start_execution(
        self,
        workflow_id: str,
        request: ExecutionRequest,
        *,
        trigger_type: TriggerType = TriggerType.MANUAL,
        trigger_id: str = "manual_user",
        reporting_policy: ReportingPolicyMode | None = None,
        execution_policy: MonitorExecutionPolicy | None = None,
        post_execution_hook: Callable[
            [ExecutionRecord, SnapshotComparisonResult | None, ExecutionReport | None],
            Awaitable[None],
        ]
        | None = None,
        on_cleanup_hook: Callable[[ExecutionRecord], Awaitable[None]] | None = None,
    ) -> ExecutionRecord:
        """Validate workflow approval + inputs and execute deterministically via Playwright."""
        wf_record = self.workflow_repo.get_by_id(workflow_id)
        if wf_record is None:
            raise AppError(
                code="WORKFLOW_NOT_FOUND",
                message=f"Workflow '{workflow_id}' was not found.",
                status_code=404,
            )

        if wf_record.status != WorkflowStatus.APPROVED or wf_record.approval_hash is None:
            raise AppError(
                code="WORKFLOW_NOT_APPROVED",
                message="Only explicitly approved workflows can be executed.",
                status_code=403,
            )

        current_hash = compute_workflow_approval_hash(wf_record.definition)
        compiled_validation = validate_workflow_payload(wf_record.definition.model_dump(mode="json"))
        if not compiled_validation.valid:
            raise AppError(code="WORKFLOW_INVALID", message="; ".join(compiled_validation.errors), status_code=422)
        if current_hash != wf_record.approval_hash:
            raise AppError(
                code="APPROVAL_INVALIDATED",
                message="Workflow changed after approval and must be re-approved before execution.",
                status_code=409,
            )

        if not request.user_confirmed:
            raise AppError(
                code="CONFIRMATION_REQUIRED",
                message="Explicit user confirmation (user_confirmed=true) is required to run execution.",
                status_code=400,
            )

        if self.execution_repo.count_active() >= self.settings.max_concurrent_executions:
            raise AppError(
                code="EXECUTION_CONCURRENCY_LIMIT",
                message="Another browser execution is currently active. Please wait for it to finish.",
                status_code=409,
            )

        validate_workflow_security_policy(
            wf_record.definition, self.settings.allowed_execution_origins
        )
        sanitized_inputs = VariableResolver.validate_and_resolve_inputs(
            wf_record.definition.inputs, request.inputs
        )

        execution_mode = request.execution_mode or wf_record.definition.settings.execution_mode
        if request.execution_mode is None and self.settings.playwright_headless:
            execution_mode = ExecutionMode.HEADLESS

        execution_id = f"exec_{uuid4().hex[:12]}"
        run_id = execution_id
        now = datetime.now(timezone.utc)

        exec_record = ExecutionRecord(
            execution_id=execution_id,
            run_id=run_id,
            workflow_id=wf_record.id,
            workflow_name=wf_record.name,
            workflow_version=wf_record.version,
            trigger_type=trigger_type,
            trigger_id=trigger_id,
            sanitized_inputs=sanitized_inputs,
            execution_mode=execution_mode,
            status=ExecutionStatus.QUEUED,
            validation_status=OutcomeValidationStatus.ATTEMPTED,
            started_at=now,
            total_steps=len(wf_record.definition.steps),
        )
        self.execution_repo.create(exec_record)

        task = asyncio.create_task(
            self._run_execution_pipeline(
                exec_record,
                wf_record,
                self_healing_override=request.self_healing,
                reporting_policy=reporting_policy,
                execution_policy=execution_policy,
                post_execution_hook=post_execution_hook,
                on_cleanup_hook=on_cleanup_hook,
            )
        )
        self.run_control.register_task(execution_id, task)
        return exec_record

    def get_pending_recovery(self, execution_id: str) -> PendingRecoveryApproval | None:
        return self.recovery_manager.get_pending_approval(execution_id)

    def submit_recovery_decision(
        self, execution_id: str, decision: RecoveryDecisionRequest
    ) -> PendingRecoveryApproval:
        updated = self.recovery_manager.submit_decision(execution_id, decision)
        if updated is None:
            raise AppError(
                code="RECOVERY_APPROVAL_NOT_FOUND",
                message=f"No pending recovery approval found for execution '{execution_id}'.",
                status_code=404,
            )
        return updated

    async def generate_report_for_execution(
        self,
        execution_id: str,
        *,
        mode: ReportMode = ReportMode.AUTO,
        regenerate: bool = False,
    ) -> ExecutionReport:
        record = self.execution_repo.get_by_id(execution_id)
        if record is None:
            raise AppError(
                code="EXECUTION_NOT_FOUND",
                message=f"Execution '{execution_id}' was not found.",
                status_code=404,
            )
        wf_record = self.workflow_repo.get_by_id(record.workflow_id)
        objective = wf_record.description if wf_record else record.workflow_name
        return await self.reporting_service.generate_execution_report(
            record,
            task_objective=objective,
            mode=mode,
            regenerate=regenerate,
            emit_events=False,
        )

    async def cancel_execution(self, execution_id: str) -> ExecutionRecord:
        record = self.execution_repo.get_by_id(execution_id)
        if record is None:
            raise AppError(
                code="EXECUTION_NOT_FOUND",
                message=f"Execution '{execution_id}' was not found.",
                status_code=404,
            )
        if record.status in (
            ExecutionStatus.SUCCEEDED,
            ExecutionStatus.COMPLETED,
            ExecutionStatus.FAILED,
            ExecutionStatus.CANCELLED,
            ExecutionStatus.OUTCOME_UNCERTAIN,
        ):
            return record

        cancelled_task = self.run_control.request_cancel(execution_id)
        if not cancelled_task:
            record.status = ExecutionStatus.CANCELLED
            record.completed_at = datetime.now(timezone.utc)
            record.error_summary = "Cancelled by user."
            record.summary = build_execution_summary(record, total_steps=record.total_steps)
            self.execution_repo.update(record)
            await self.event_manager.emit(
                record.run_id,
                RunEventType.EXECUTION_CANCELLED,
                "summary_report",
                "cancelled",
                "Execution cancelled by user.",
            )
            await self.event_manager.close_run(record.run_id)
        return self.execution_repo.get_by_id(execution_id) or record

    async def _run_execution_pipeline(
        self,
        exec_record: ExecutionRecord,
        wf_record: WorkflowRecord,
        *,
        self_healing_override: bool | None = None,
        reporting_policy: ReportingPolicyMode | None = None,
        execution_policy: MonitorExecutionPolicy | None = None,
        post_execution_hook: Callable[
            [ExecutionRecord, SnapshotComparisonResult | None, ExecutionReport | None],
            Awaitable[None],
        ]
        | None = None,
        on_cleanup_hook: Callable[[ExecutionRecord], Awaitable[None]] | None = None,
    ) -> None:
        t0 = time.perf_counter()
        run_id = exec_record.run_id
        latest_report: ExecutionReport | None = None
        comparison: SnapshotComparisonResult | None = None
        monitor_hook_attempted = False
        budget_token = current_budget.set(ExecutionBudget(
            deadline=t0 + execution_policy.max_duration_seconds,
            ai_calls_left=execution_policy.max_ai_calls_per_execution,
            recoveries_left=execution_policy.max_recovery_attempts) if execution_policy else None)
        try:
            is_monitor_run = (
                exec_record.trigger_type != TriggerType.MANUAL
                or (
                    exec_record.trigger_id is not None
                    and exec_record.trigger_id.startswith("mon_")
                )
            )
            if is_monitor_run:
                await self.event_manager.emit(
                    run_id,
                    RunEventType.MONITOR_DISPATCHED,
                    "monitor_trigger",
                    "succeeded",
                    f"Dispatched monitor execution for '{wf_record.name}'",
                    metadata={
                        "workflow_id": wf_record.id,
                        "monitor_id": exec_record.trigger_id,
                        "trigger_type": exec_record.trigger_type.value,
                    },
                )
                await self.event_manager.emit(
                    run_id,
                    RunEventType.MONITOR_VALIDATED,
                    "monitor_validation",
                    "succeeded",
                    "Verified recurring authorization, lock, and execution limits",
                    metadata={"monitor_id": exec_record.trigger_id},
                )
            await self.event_manager.emit(
                run_id,
                RunEventType.EXECUTION_QUEUED,
                "trigger",
                "succeeded",
                f"Authorized execution of '{wf_record.name}' v{wf_record.version}",
                metadata={
                    "workflow_id": wf_record.id,
                    "trigger_type": exec_record.trigger_type.value,
                },
            )
            await self.event_manager.emit(
                run_id,
                RunEventType.STEP_COMPLETED,
                "input_validation",
                "succeeded",
                f"Validated {len(exec_record.sanitized_inputs)} input value(s)",
                metadata={"inputs": exec_record.sanitized_inputs},
            )
            await self.event_manager.emit(
                run_id,
                RunEventType.VALIDATION_COMPLETED,
                "permission_check",
                "succeeded",
                "Verified approval hash and authorized origins",
                metadata={"allowed_origins": wf_record.definition.permissions.allowed_origins},
            )

            exec_record.status = ExecutionStatus.RUNNING
            self.execution_repo.update(exec_record)

            effective_defn = wf_record.definition
            if self_healing_override is not None:
                effective_defn = wf_record.definition.model_copy(
                    update={
                        "settings": wf_record.definition.settings.model_copy(
                            update={"self_healing": self_healing_override}
                        )
                    }
                )

            execution = self.executor.execute_workflow(
                effective_defn,
                execution_id=exec_record.execution_id,
                run_id=run_id,
                sanitized_inputs=exec_record.sanitized_inputs,
                execution_mode=exec_record.execution_mode,
                allowed_execution_origins=self.settings.allowed_execution_origins,
            )
            budget = current_budget.get()
            outcome = await asyncio.wait_for(execution, timeout=budget.remaining_seconds) if budget else await execution

            exec_record.status = outcome.status
            exec_record.validation_status = outcome.validation_status
            exec_record.step_results = outcome.step_results
            exec_record.extracted_outputs = outcome.extracted_outputs
            exec_record.sources_checked = outcome.sources_checked
            exec_record.completed_step_count = outcome.completed_step_count
            exec_record.failed_step_id = outcome.failed_step_id
            exec_record.error_summary = outcome.error_summary
            exec_record.completed_at = datetime.now(timezone.utc)
            exec_record.duration_ms = int((time.perf_counter() - t0) * 1000)

            snapshot_res = maybe_create_snapshot(
                exec_record,
                monitoring=wf_record.definition.monitoring,
                repo=self.snapshot_repo,
            )
            if snapshot_res is not None:
                snapshot, prev_snapshot_id = snapshot_res
                exec_record.snapshot_id = snapshot.id
                await self.event_manager.emit(
                    run_id,
                    RunEventType.SNAPSHOT_CREATED,
                    "snapshot_capture",
                    "succeeded",
                    f"Saved snapshot '{snapshot.id}'",
                    metadata={
                        "snapshot_id": snapshot.id,
                        "previous_snapshot_id": prev_snapshot_id,
                    },
                )
            else:
                await self.event_manager.emit(
                    run_id,
                    RunEventType.STEP_COMPLETED,
                    "snapshot_capture",
                    "skipped",
                    "Skipped snapshot because execution did not reach validated completion",
                )

            summary = build_execution_summary(exec_record, total_steps=exec_record.total_steps)
            exec_record.summary = summary
            self.execution_repo.update(exec_record)

            await self.event_manager.emit(
                run_id,
                RunEventType.SUMMARY_GENERATED,
                "summary_report",
                "succeeded",
                summary.summary_text,
                metadata={"results_validated": summary.results_validated},
            )

            # Historical snapshot comparison & Reporter Agent (tracked independently; never invalidates execution)
            try:
                if reporting_policy == ReportingPolicyMode.EVERY_EXECUTION:
                    report_mode = ReportMode.AI
                elif reporting_policy in (
                    ReportingPolicyMode.DETERMINISTIC_ONLY,
                    ReportingPolicyMode.MANUAL_ONLY,
                ):
                    report_mode = ReportMode.DETERMINISTIC
                elif reporting_policy in (
                    ReportingPolicyMode.MEANINGFUL_CHANGES_ONLY,
                    ReportingPolicyMode.CONDITIONS_SATISFIED,
                ):
                    pre_cmp = self.reporting_service.compare_execution_to_baseline(exec_record)
                    has_changes = bool(
                        pre_cmp.compatible and (pre_cmp.added or pre_cmp.modified or pre_cmp.removed)
                    )
                    report_mode = ReportMode.AI if has_changes else ReportMode.DETERMINISTIC
                else:
                    report_mode = (
                        ReportMode.AI
                        if wf_record.definition.reporting.enabled
                        else ReportMode.AUTO
                    )
                latest_report = await self.reporting_service.generate_execution_report(
                    exec_record,
                    task_objective=wf_record.description or wf_record.name,
                    mode=report_mode,
                    regenerate=False,
                    emit_events=True,
                )
                comparison = latest_report.comparison if latest_report else None
            except Exception as report_exc:
                logger.warning(
                    "Reporting stage encountered an error; browser execution state preserved",
                    extra={
                        "execution_id": exec_record.execution_id,
                        "error": str(report_exc)[:300],
                    },
                )
                try:
                    comparison = self.reporting_service.compare_execution_to_baseline(exec_record)
                except Exception:
                    comparison = None

            if post_execution_hook is not None:
                monitor_hook_attempted = True
                try:
                    await post_execution_hook(exec_record, comparison, latest_report)
                except Exception as hook_exc:
                    logger.warning(
                        "Post-execution monitoring hook failed cleanly",
                        extra={
                            "execution_id": exec_record.execution_id,
                            "error": str(hook_exc)[:300],
                        },
                    )

            terminal_event = (
                RunEventType.EXECUTION_COMPLETED
                if outcome.status in (ExecutionStatus.SUCCEEDED, ExecutionStatus.COMPLETED)
                else RunEventType.EXECUTION_FAILED
            )
            await self.event_manager.emit(
                run_id,
                terminal_event,
                "summary_report",
                "succeeded" if terminal_event == RunEventType.EXECUTION_COMPLETED else "failed",
                summary.summary_text,
                duration_ms=exec_record.duration_ms,
                metadata={
                    "execution_id": exec_record.execution_id,
                    "status": exec_record.status.value,
                    "recovery_request": (
                        outcome.recovery_request.model_dump(mode="json")
                        if outcome.recovery_request is not None
                        else None
                    ),
                },
            )

        except asyncio.CancelledError:
            exec_record.status = ExecutionStatus.CANCELLED
            exec_record.completed_at = datetime.now(timezone.utc)
            exec_record.duration_ms = int((time.perf_counter() - t0) * 1000)
            exec_record.error_summary = "Execution cancelled."
            exec_record.summary = build_execution_summary(
                exec_record, total_steps=exec_record.total_steps
            )
            self.execution_repo.update(exec_record)
            await self.event_manager.emit(
                run_id,
                RunEventType.EXECUTION_CANCELLED,
                "summary_report",
                "cancelled",
                "Workflow execution cancelled",
                duration_ms=exec_record.duration_ms,
            )
        except Exception as exc:
            err_msg = exc.message if isinstance(exc, AppError) else str(exc)[:600]
            logger.error(
                "Execution pipeline failed",
                extra={"execution_id": exec_record.execution_id, "error": err_msg},
            )
            exec_record.status = ExecutionStatus.FAILED
            exec_record.validation_status = OutcomeValidationStatus.ACTION_FAILED
            exec_record.completed_at = datetime.now(timezone.utc)
            exec_record.duration_ms = int((time.perf_counter() - t0) * 1000)
            exec_record.error_summary = err_msg
            exec_record.summary = build_execution_summary(
                exec_record, total_steps=exec_record.total_steps
            )
            self.execution_repo.update(exec_record)
            await self.event_manager.emit(
                run_id,
                RunEventType.EXECUTION_FAILED,
                "summary_report",
                "failed",
                f"Execution failed: {err_msg}",
                duration_ms=exec_record.duration_ms,
            )
        finally:
            if post_execution_hook is not None and not monitor_hook_attempted:
                try:
                    await post_execution_hook(exec_record, comparison, latest_report)
                except Exception as hook_exc:
                    logger.warning("Monitor failure finalization failed", extra={"error": str(hook_exc)[:200]})
            if on_cleanup_hook is not None:
                try:
                    await on_cleanup_hook(exec_record)
                except Exception as cleanup_exc:
                    logger.warning(
                        "Monitor cleanup hook error",
                        extra={"execution_id": exec_record.execution_id, "error": str(cleanup_exc)[:200]},
                    )
            await self.event_manager.close_run(run_id)
            current_budget.reset(budget_token)
