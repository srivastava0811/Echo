export type FailureClass =
  | "element_not_found"
  | "ambiguous_element"
  | "element_not_visible"
  | "element_not_interactable"
  | "navigation_timeout"
  | "unexpected_page_state"
  | "outcome_validation_failed"
  | "missing_extracted_data"
  | "network_failure"
  | "browser_termination"
  | "unauthorized_navigation"
  | "permission_violation";

export type RecoveryTier =
  | "tier1_deterministic"
  | "tier2_semantic"
  | "tier3_ai_agent"
  | "human_review";

export interface RecoveryAttemptRecord {
  id: string;
  execution_id: string;
  workflow_id: string;
  workflow_version: number;
  step_id: string;
  step_name?: string | null;
  failure_class: FailureClass;
  tier: RecoveryTier;
  status: "succeeded" | "failed" | "skipped" | "awaiting_approval" | "rejected" | "candidate_found";
  original_selector?: string | null;
  proposed_locator?: string | null;
  candidate_summary?: string | null;
  explanation: string;
  score?: number | null;
  requires_approval: boolean;
  approved_by_user?: boolean | null;
  validation_passed: boolean;
  duration_ms: number;
  model_name?: string | null;
  input_tokens?: number | null;
  output_tokens?: number | null;
  created_at: string;
}

export interface PendingRecoveryApproval {
  approval_id: string;
  execution_id: string;
  workflow_id: string;
  step_id: string;
  step_name: string;
  original_intent: string;
  failure_reason: string;
  proposed_locator: string;
  candidate_label: string;
  explanation: string;
  uncertainty: string;
  allowed_origins: string[];
  created_at: string;
  status: "pending" | "approved" | "rejected" | "cancelled";
}

export interface RecoveryDecisionRequest {
  decision: "approve" | "reject" | "cancel";
  notes?: string;
}

export type ReportingStatus =
  | "not_requested"
  | "pending"
  | "generating"
  | "completed"
  | "failed"
  | "cancelled";

export type ReportMode = "deterministic" | "auto" | "ai";

export interface SnapshotFieldDiff {
  field: string;
  previous_value: unknown;
  current_value: unknown;
  numeric_delta?: number | null;
  percent_change?: number | null;
}

export interface SnapshotRecordChange {
  record_key: string;
  change_type: "added" | "removed" | "modified";
  previous_record?: Record<string, unknown> | null;
  current_record?: Record<string, unknown> | null;
  field_diffs: SnapshotFieldDiff[];
}

export interface SnapshotComparisonResult {
  compatible: boolean;
  reason?: string | null;
  baseline_snapshot_id?: string | null;
  baseline_execution_id?: string | null;
  current_snapshot_id?: string | null;
  current_execution_id: string;
  added: SnapshotRecordChange[];
  removed: SnapshotRecordChange[];
  modified: SnapshotRecordChange[];
  unchanged_count: number;
  summary_text: string;
}

export interface ReportFinding {
  id: string;
  title: string;
  description: string;
  category: "data" | "change" | "recovery" | "warning" | "completion";
  supporting_output_ids: string[];
  source_urls: string[];
  uncertainty?: string | null;
}

export interface ExecutionReport {
  id: string;
  execution_id: string;
  workflow_id: string;
  workflow_version: number;
  schema_version: string;
  status: ReportingStatus;
  generation_mode: "ai" | "deterministic";
  title: string;
  executive_summary: string;
  execution_status: string;
  key_findings: ReportFinding[];
  accomplishments: string[];
  detected_changes: string[];
  warnings: string[];
  incomplete_work: string[];
  source_references: string[];
  recommended_next_steps: string[];
  comparison?: SnapshotComparisonResult | null;
  recovery_summary?: string | null;
  model_name?: string | null;
  input_tokens?: number | null;
  output_tokens?: number | null;
  estimated_cost_usd: number;
  duration_ms: number;
  generated_at: string;
  error_message?: string | null;
}

export interface ReportGenerateRequest {
  mode?: ReportMode;
  regenerate?: boolean;
}
