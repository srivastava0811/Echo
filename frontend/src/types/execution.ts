export type ExecutionMode = "headed" | "headless";

export type TriggerType =
  | "manual"
  | "recurring_interval"
  | "daily_time"
  | "one_time_scheduled"
  | "event_triggered";

export type ExecutionStatus =
  | "pending"
  | "queued"
  | "running"
  | "succeeded"
  | "completed"
  | "failed"
  | "cancelled"
  | "awaiting_approval"
  | "outcome_uncertain";

export type OutcomeValidationStatus =
  | "attempted"
  | "action_completed"
  | "outcome_validated"
  | "outcome_uncertain"
  | "action_failed";

export interface StepValidationOutcome {
  condition_type: string;
  expected: string;
  passed: boolean;
  status: OutcomeValidationStatus;
  details?: string | null;
}

export interface StepExecutionResult {
  step_id: string;
  step_name?: string | null;
  action_type?: string | null;
  status: ExecutionStatus;
  validation_status: OutcomeValidationStatus;
  validation_outcomes: StepValidationOutcome[];
  started_at: string;
  completed_at?: string | null;
  duration_ms: number;
  attempts: number;
  recovery_tier_used?: number | null;
  selector_used?: string | null;
  error_message?: string | null;
}

export interface ExtractedOutput {
  completeness?: string;
  field_errors?: string[];
  display_values?: Record<string, string>[];
  field_metadata?: Record<string, Record<string, string>>;
  repairs?: Record<string, string>[];
  output_id: string;
  name: string;
  output_type: string;
  source_url: string;
  source_step_id: string;
  extracted_at: string;
  value: unknown;
  valid: boolean;
  validation_error?: string | null;
}

export interface ExecutionSummaryReport {
  workflow_id: string;
  workflow_name: string;
  execution_id: string;
  status: ExecutionStatus;
  trigger_type: TriggerType;
  started_at: string;
  completed_at?: string | null;
  duration_ms: number;
  total_steps: number;
  completed_steps: number;
  failed_steps: number;
  results_validated: boolean;
  validation_status: OutcomeValidationStatus;
  extracted_output_counts: Record<string, number>;
  sources_checked: string[];
  errors: string[];
  incomplete_work: string[];
  summary_text: string;
}

export interface ExecutionRequest {
  inputs: Record<string, string | number | boolean>;
  execution_mode?: ExecutionMode;
  self_healing?: boolean;
  user_confirmed: boolean;
  idempotency_key?: string;
}

export interface ExecutionRecord {
  execution_id: string;
  run_id: string;
  workflow_id: string;
  workflow_name: string;
  workflow_version: number;
  trigger_type: TriggerType;
  trigger_id?: string | null;
  sanitized_inputs: Record<string, string | number | boolean>;
  execution_mode: ExecutionMode;
  status: ExecutionStatus;
  validation_status: OutcomeValidationStatus;
  started_at: string;
  completed_at?: string | null;
  duration_ms: number;
  current_step_id?: string | null;
  completed_step_count: number;
  total_steps: number;
  failed_step_id?: string | null;
  step_results: StepExecutionResult[];
  extracted_outputs: ExtractedOutput[];
  sources_checked: string[];
  snapshot_id?: string | null;
  summary?: ExecutionSummaryReport | null;
  error_summary?: string | null;
}

export interface ExecutionSummaryItem {
  execution_id: string;
  run_id: string;
  workflow_id: string;
  workflow_name: string;
  workflow_version: number;
  trigger_type: TriggerType;
  execution_mode: ExecutionMode;
  status: ExecutionStatus;
  started_at: string;
  completed_at?: string | null;
  duration_ms: number;
  completed_step_count: number;
  total_steps: number;
  output_count: number;
  snapshot_id?: string | null;
  change_summary?: {
    state: "changed" | "unchanged" | "baseline" | "unavailable";
    added: number;
    modified: number;
    removed: number;
    baseline_execution_id?: string | null;
  } | null;
}

export interface ExecutionListResponse {
  items: ExecutionSummaryItem[];
  total: number;
}
