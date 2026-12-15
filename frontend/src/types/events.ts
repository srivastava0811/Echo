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
  | "summary.generated"
  | "recovery.started"
  | "recovery.classified"
  | "recovery.tier_attempted"
  | "recovery.candidates_found"
  | "recovery.proposal_generated"
  | "recovery.approval_requested"
  | "recovery.approval_received"
  | "recovery.rejected"
  | "recovery.succeeded"
  | "recovery.failed"
  | "comparison.completed"
  | "report.started"
  | "report.completed"
  | "report.failed"
  | "monitor.dispatched"
  | "monitor.validated"
  | "condition.evaluated"
  | "notification.generated";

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
  kind: "orchestrator" | "agent" | "validation" | "browser" | "artifact" | "approval";
  phase?: "phase2";
}

export interface SimplifiedStageDefinition extends PipelineNodeDefinition {
  nodeIds: string[];
}

export const GENERATION_PIPELINE_NODES: PipelineNodeDefinition[] = [
  { id: "recording_input", label: "Recording Input", role: "Load demonstration", kind: "orchestrator", phase: "phase2" },
  { id: "recording_validation", label: "Recording Check", role: "Verify origin & safety", kind: "validation", phase: "phase2" },
  { id: "interpreter_agent", label: "Interpreter Agent", role: "Understand intent & inputs", kind: "agent", phase: "phase2" },
  { id: "interpretation_validation", label: "Plan Check", role: "Validate agent plan", kind: "validation", phase: "phase2" },
  { id: "workflow_builder_agent", label: "Workflow Builder Agent", role: "Build automation steps", kind: "agent", phase: "phase2" },
  { id: "workflow_compiler", label: "Workflow Compilation", role: "Check order & dependencies", kind: "validation" },
  { id: "schema_validation", label: "Workflow Check", role: "Verify step structure", kind: "validation", phase: "phase2" },
  { id: "security_policy", label: "Safety Policy", role: "Enforce allowed domains", kind: "validation", phase: "phase2" },
  { id: "persist_draft", label: "Save Draft", role: "Store reusable draft", kind: "artifact", phase: "phase2" },
  { id: "user_approval", label: "User Review", role: "Await approval", kind: "approval", phase: "phase2" },
];

export const SIMPLIFIED_GENERATION_STAGES: SimplifiedStageDefinition[] = [
  {
    id: "stage_demonstration",
    label: "Demonstration",
    role: "Prepare recording",
    kind: "orchestrator",
    nodeIds: ["recording_input", "recording_validation"],
  },
  {
    id: "stage_understand",
    label: "Understand",
    role: "Identify intent & inputs",
    kind: "agent",
    nodeIds: ["interpreter_agent", "interpretation_validation"],
  },
  {
    id: "stage_build",
    label: "Build",
    role: "Create browser steps",
    kind: "agent",
    nodeIds: ["workflow_builder_agent"],
  },
  {
    id: "stage_validate",
    label: "Validate",
    role: "Check safety & structure",
    kind: "validation",
    nodeIds: ["workflow_compiler", "schema_validation", "security_policy", "persist_draft"],
  },
  {
    id: "stage_review",
    label: "Review",
    role: "Ready for approval",
    kind: "approval",
    nodeIds: ["user_approval"],
  },
];

export const EXECUTION_PIPELINE_NODES: PipelineNodeDefinition[] = [
  { id: "trigger", label: "Run Trigger", role: "Start confirmed run", kind: "orchestrator", phase: "phase2" },
  { id: "input_validation", label: "Inputs Ready", role: "Apply workflow values", kind: "validation", phase: "phase2" },
  { id: "permission_check", label: "Policy Check", role: "Verify approval & origin", kind: "validation", phase: "phase2" },
  { id: "playwright_browser", label: "Browser Session", role: "Launch Chromium", kind: "browser", phase: "phase2" },
  { id: "step_runner", label: "Browser Actions", role: "Run automation steps", kind: "browser", phase: "phase2" },
  { id: "outcome_validation", label: "Verify Outcome", role: "Check page results", kind: "validation", phase: "phase2" },
  { id: "output_extraction", label: "Collect Outputs", role: "Capture structured data", kind: "artifact", phase: "phase2" },
  { id: "snapshot_capture", label: "Save Snapshot", role: "Record result snapshot", kind: "artifact", phase: "phase2" },
  { id: "snapshot_comparison", label: "Historical Diff", role: "Compare with baseline", kind: "validation", phase: "phase2" },
  { id: "reporter_agent", label: "Reporter Agent", role: "Synthesize findings", kind: "agent", phase: "phase2" },
  { id: "summary_report", label: "Results Ready", role: "Finalize summary & report", kind: "artifact", phase: "phase2" },
];

export const SIMPLIFIED_EXECUTION_STAGES: SimplifiedStageDefinition[] = [
  {
    id: "stage_prepare",
    label: "Prepare",
    role: "Check inputs & permissions",
    kind: "orchestrator",
    nodeIds: ["trigger", "input_validation", "permission_check"],
  },
  {
    id: "stage_execute",
    label: "Execute",
    role: "Run actions in Chromium",
    kind: "browser",
    nodeIds: ["playwright_browser", "step_runner"],
  },
  {
    id: "stage_verify",
    label: "Verify & Compare",
    role: "Validate & diff baseline",
    kind: "validation",
    nodeIds: ["outcome_validation", "output_extraction", "snapshot_capture", "snapshot_comparison"],
  },
  {
    id: "stage_report",
    label: "Report",
    role: "Generate grounded findings",
    kind: "agent",
    nodeIds: ["reporter_agent", "summary_report"],
  },
];

/* Conditional recovery branches rendered ONLY when recovery.* events occur during a run */
export const RECOVERY_BRANCH_NODES: PipelineNodeDefinition[] = [
  { id: "recovery_manager", label: "Failure Classified", role: "Determine safe recovery path", kind: "orchestrator" },
  { id: "tier1_deterministic", label: "Deterministic Check", role: "Try alternative & saved locators", kind: "validation" },
  { id: "tier2_semantic", label: "Semantic Matcher", role: "Score equivalent DOM elements", kind: "validation" },
  { id: "recovery_agent", label: "Recovery Agent", role: "AI-assisted candidate selection", kind: "agent" },
  { id: "recovery_human_approval", label: "Human Review", role: "Confirm replacement action", kind: "approval" },
];

export const SIMPLIFIED_RECOVERY_BRANCH_STAGES: SimplifiedStageDefinition[] = [
  {
    id: "stage_rec_detect",
    label: "Detect Problem",
    role: "Classify element failure",
    kind: "orchestrator",
    nodeIds: ["recovery_manager"],
  },
  {
    id: "stage_rec_find",
    label: "Find Replacement",
    role: "Deterministic, semantic & AI",
    kind: "agent",
    nodeIds: ["tier1_deterministic", "tier2_semantic", "recovery_agent"],
  },
  {
    id: "stage_rec_verify",
    label: "Verify & Approve",
    role: "Validate & continue safely",
    kind: "approval",
    nodeIds: ["recovery_human_approval"],
  },
];

export const MONITORING_PIPELINE_NODES: PipelineNodeDefinition[] = [
  { id: "output_extraction", label: "Extraction Validation", role: "Validate fields and observed repairs", kind: "validation" },
  { id: "monitor_trigger", label: "Scheduled Trigger", role: "Dispatch authorized schedule", kind: "orchestrator", phase: "phase2" },
  { id: "monitor_validation", label: "Monitor Validation", role: "Check lock, policy & limits", kind: "validation", phase: "phase2" },
  { id: "playwright_browser", label: "Browser Session", role: "Launch Chromium", kind: "browser", phase: "phase2" },
  { id: "step_runner", label: "Browser Actions", role: "Run automation steps", kind: "browser", phase: "phase2" },
  { id: "outcome_validation", label: "Verify Outcome", role: "Check page results", kind: "validation", phase: "phase2" },
  { id: "snapshot_capture", label: "Save Snapshot", role: "Record baseline snapshot", kind: "artifact", phase: "phase2" },
  { id: "snapshot_comparison", label: "Historical Diff", role: "Compare against baseline", kind: "validation", phase: "phase2" },
  { id: "condition_evaluator", label: "Condition Rules", role: "Evaluate numeric & diff rules", kind: "validation", phase: "phase2" },
  { id: "reporter_agent", label: "Reporter Agent", role: "Synthesize findings", kind: "agent", phase: "phase2" },
  { id: "notification_manager", label: "Notifications", role: "Emit deduplicated alerts", kind: "artifact", phase: "phase2" },
  { id: "summary_report", label: "Complete", role: "Update monitor state & summary", kind: "artifact", phase: "phase2" },
];

export const SIMPLIFIED_MONITORING_STAGES: SimplifiedStageDefinition[] = [
  {
    id: "stage_mon_trigger",
    label: "Trigger",
    role: "Validate schedule & lock",
    kind: "orchestrator",
    nodeIds: ["monitor_trigger", "monitor_validation", "trigger", "input_validation", "permission_check"],
  },
  {
    id: "stage_mon_execute",
    label: "Execute",
    role: "Run actions in Chromium",
    kind: "browser",
    nodeIds: ["playwright_browser", "step_runner"],
  },
  {
    id: "stage_mon_compare",
    label: "Compare",
    role: "Snapshot & evaluate rules",
    kind: "validation",
    nodeIds: ["outcome_validation", "output_extraction", "snapshot_capture", "snapshot_comparison", "condition_evaluator"],
  },
  {
    id: "stage_mon_report",
    label: "Report",
    role: "Reporter Agent (conditional)",
    kind: "agent",
    nodeIds: ["reporter_agent"],
  },
  {
    id: "stage_mon_notify",
    label: "Notify",
    role: "Alert on real changes",
    kind: "artifact",
    nodeIds: ["notification_manager"],
  },
  {
    id: "stage_mon_complete",
    label: "Complete",
    role: "Finalize monitor run",
    kind: "artifact",
    nodeIds: ["summary_report"],
  },
];
