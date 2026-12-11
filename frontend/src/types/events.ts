export type RunEventType =
  | "generation.started"
  | "generation.completed"
  | "generation.failed"
  | "generation.cancelled"
  | "agent.started"
  | "agent.completed"
  | "agent.failed"
  | "agent.retrying"
  | "validation.started"
  | "validation.completed"
  | "validation.failed"
  | "approval.required"
  | "approval.completed"
  | "approval.rejected"
  | "execution.queued"
  | "execution.started"
  | "execution.completed"
  | "execution.failed"
  | "execution.cancelled"
  | "step.started"
  | "step.completed"
  | "step.failed"
  | "output.generated"
  | "snapshot.created"
  | "summary.generated";

export interface ExecutionEvent {
  id: string;
  run_id: string;
  sequence_number: number;
  event_type: RunEventType;
  timestamp: string;
  node_id: string;
  parent_node_id?: string | null;
  status: string;
  message: string;
  duration_ms?: number | null;
  metadata: Record<string, unknown>;
}

export type GenerationRunStatus =
  | "pending"
  | "running"
  | "completed"
  | "failed"
  | "cancelled";

export interface GenerationRunRecord {
  id: string;
  recording_id: string;
  status: GenerationRunStatus;
  workflow_id?: string | null;
  interpreter_summary?: Record<string, unknown> | null;
  model_calls: number;
  total_input_tokens: number;
  total_output_tokens: number;
  estimated_cost_usd: number;
  started_at: string;
  completed_at?: string | null;
  duration_ms: number;
  error_message?: string | null;
}

export interface GenerationStartResponse {
  generation_id: string;
  run_id: string;
  recording_id: string;
  status: GenerationRunStatus;
}

export interface PipelineNodeDefinition {
  id: string;
  label: string;
  role: string;
  kind: "orchestrator" | "agent" | "validation" | "browser" | "artifact" | "approval" | "future";
  phase?: "phase2" | "phase3";
}

export const GENERATION_PIPELINE_NODES: PipelineNodeDefinition[] = [
  { id: "recording_input", label: "Recording Input", role: "Load sanitized demonstration", kind: "orchestrator", phase: "phase2" },
  { id: "recording_validation", label: "Recording Validation", role: "Verify origin & payload safety", kind: "validation", phase: "phase2" },
  { id: "interpreter_agent", label: "Interpreter Agent", role: "Extract intent & variables", kind: "agent", phase: "phase2" },
  { id: "interpretation_validation", label: "Interpretation Check", role: "Validate agent output schema", kind: "validation", phase: "phase2" },
  { id: "workflow_builder_agent", label: "Workflow Builder Agent", role: "Synthesize executable steps", kind: "agent", phase: "phase2" },
  { id: "schema_validation", label: "Schema Validation", role: "Verify WorkflowDefinition rules", kind: "validation", phase: "phase2" },
  { id: "security_policy", label: "Security Policy", role: "Enforce trusted origins & rules", kind: "validation", phase: "phase2" },
  { id: "persist_draft", label: "Save Draft", role: "Store draft in local SQLite", kind: "artifact", phase: "phase2" },
  { id: "user_approval", label: "User Review & Approval", role: "Await explicit approval", kind: "approval", phase: "phase2" },
];

export const EXECUTION_PIPELINE_NODES: PipelineNodeDefinition[] = [
  { id: "trigger", label: "Execution Trigger", role: "Manual confirmed run", kind: "orchestrator", phase: "phase2" },
  { id: "input_validation", label: "Variable Resolver", role: "Validate typed workflow inputs", kind: "validation", phase: "phase2" },
  { id: "permission_check", label: "Policy & Approval", role: "Verify approval hash & origin", kind: "validation", phase: "phase2" },
  { id: "playwright_browser", label: "Playwright Chromium", role: "Launch isolated context", kind: "browser", phase: "phase2" },
  { id: "step_runner", label: "Step Execution", role: "Run linear browser actions", kind: "browser", phase: "phase2" },
  { id: "outcome_validation", label: "Outcome Validation", role: "Verify observable DOM results", kind: "validation", phase: "phase2" },
  { id: "output_extraction", label: "Extracted Outputs", role: "Collect source-attributed data", kind: "artifact", phase: "phase2" },
  { id: "snapshot_capture", label: "Result Snapshot", role: "Persist comparable snapshot", kind: "artifact", phase: "phase2" },
  { id: "summary_report", label: "Execution Summary", role: "Deterministic factual summary", kind: "artifact", phase: "phase2" },
  { id: "recovery_standby", label: "Recovery Agent", role: "Phase 3 self-healing standby", kind: "future", phase: "phase3" },
  { id: "reporter_standby", label: "Reporter Agent", role: "Phase 3 AI synthesis standby", kind: "future", phase: "phase3" },
];
