import type { ElementSelector } from "./recording";

export type VariableType = "string" | "integer" | "number" | "boolean" | "enum";
export type OutputDataType =
  | "string"
  | "integer"
  | "number"
  | "boolean"
  | "object"
  | "array";

export type WorkflowStatus =
  | "draft"
  | "validated"
  | "approved"
  | "rejected"
  | "active"
  | "archived";

export type WorkflowActionType =
  | "navigate"
  | "click"
  | "fill"
  | "select"
  | "check"
  | "uncheck"
  | "radio"
  | "submit"
  | "scroll"
  | "wait"
  | "extract"
  | "set_variable"
  | "validate";

export type ValidationConditionType =
  | "url_contains"
  | "url_equals"
  | "element_visible"
  | "element_hidden"
  | "element_text_contains"
  | "element_value_equals"
  | "results_updated"
  | "result_count_at_least"
  | "output_present";

export interface ValidationCondition {
  type: ValidationConditionType;
  expected: string;
  target_selector?: ElementSelector | null;
  timeout_ms: number;
}

export interface ActionParameters {
  field_specs?: Record<string, ExtractionField>;
  collection_container?: string | null;
  collection_alternatives?: string[];
  collection_evidence?: "observed" | "proposed";
  allow_empty?: boolean;
  empty_state_selector?: string | null;
  identity_field?: string | null;
  url?: string | null;
  value?: string | null;
  option_value?: string | null;
  option_label?: string | null;
  checked?: boolean | null;
  scroll_x?: number | null;
  scroll_y?: number | null;
  direction?: "up" | "down" | "left" | "right" | null;
  wait_ms?: number | null;
  attribute?: string | null;
  output_key?: string | null;
  button?: "left" | "middle" | "right" | null;
  collection_selector?: string | null;
  fields?: Record<string, string> | null;
  max_items?: number | null;
  variable_name?: string | null;
  condition?: ValidationConditionType | null;
  expected?: string | null;
  min_count?: number | null;
}

export interface ExtractionField {
  type: "text" | "integer" | "number" | "currency" | "boolean" | "url" | "date";
  required: boolean;
  evidence: "observed" | "proposed";
  selector_alternatives?: string[];
  label?: string | null;
  currency?: string | null;
  unit?: string | null;
}

export interface WorkflowInputVariable {
  id: string;
  name: string;
  type: VariableType;
  description?: string | null;
  required: boolean;
  default?: string | number | boolean | null;
  original_value?: string | number | boolean | null;
  enum_values?: string[] | null;
  source_event_ids?: string[];
  detection_reason?: string | null;
  min_length?: number | null;
  max_length?: number | null;
  min_value?: number | null;
  max_value?: number | null;
  pattern?: string | null;
}

export interface WorkflowOutputDefinition {
  id: string;
  name: string;
  type: OutputDataType;
  description?: string | null;
  source_step_id?: string | null;
  fields?: Record<string, string> | null;
  approved: boolean;
}

export interface WorkflowTarget {
  role?: string | null;
  accessible_name?: string | null;
  tag_name?: string | null;
  associated_label?: string | null;
  placeholder?: string | null;
  test_id?: string | null;
  selectors: ElementSelector[];
  semantic_context?: string | null;
}

export interface WorkflowStep {
  depends_on?: string[];
  preconditions?: ValidationCondition[];
  objective_critical?: boolean;
  id: string;
  type: WorkflowActionType;
  name: string;
  intent: string;
  target?: WorkflowTarget | null;
  parameters: ActionParameters;
  expected_outcomes: ValidationCondition[];
  requires_approval: boolean;
  repeatable: boolean;
  source_event_ids: string[];
  next_step?: string | null;
}

export interface PermissionPolicy {
  allowed_domains: string[];
  allowed_origins: string[];
  allow_external_navigation: boolean;
  require_consequential_action_approval: boolean;
  allow_data_extraction: boolean;
  approved_extraction_selectors: string[];
}

export interface WorkflowDefinition {
  schema_version: "1.0.0";
  id: string;
  version: number;
  name: string;
  description: string;
  status: WorkflowStatus;
  created_at?: string | null;
  updated_at?: string | null;
  source_recording_id?: string | null;
  entry_step?: string | null;
  metadata?: { recording_event_order?: string[]; assembly_corrections?: string[]; author?: string | null } | null;
  inputs: WorkflowInputVariable[];
  outputs: WorkflowOutputDefinition[];
  permissions: PermissionPolicy;
  settings: {
    browser: "chromium";
    execution_mode: "headed" | "headless";
    timeout_ms: number;
    max_retries: number;
    self_healing: boolean;
  };
  trigger_preferences: {
    mode: "manual" | "scheduled";
    scheduling_enabled: boolean;
  };
  reporting: {
    enabled: boolean;
    trigger: "never" | "always" | "on_change" | "on_error";
    format: "brief" | "detailed" | "json";
    custom_instructions?: string | null;
  };
  monitoring: {
    enabled: boolean;
    comparison_strategy: "previous_successful_execution";
    snapshot_retention_limit: number;
  };
  steps: WorkflowStep[];
}

export interface WorkflowValidationResult {
  diagnostics?: { category: string; severity: "error" | "warning" | "info"; message: string; step_id?: string | null; evidence?: string[] }[];
  valid: boolean;
  errors: string[];
  warnings: string[];
  workflow_id?: string | null;
  step_count: number;
  input_count: number;
}

export interface WorkflowRecord {
  id: string;
  name: string;
  description: string;
  version: number;
  status: WorkflowStatus;
  source_recording_id?: string | null;
  generation_run_id?: string | null;
  definition: WorkflowDefinition;
  validation_result: WorkflowValidationResult;
  interpretation_json?: {
    task_objective?: string;
    suggested_workflow_name?: string;
    description?: string;
    warnings?: string[];
    ambiguities?: string[];
    unsupported_interactions?: string[];
    proposed_additional_actions?: string[];
  } | null;
  proposed_actions_count: number;
  approval_hash?: string | null;
  approved_version?: number | null;
  approved_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface WorkflowSummary {
  id: string;
  name: string;
  description: string;
  status: WorkflowStatus;
  version: number;
  step_count: number;
  input_count: number;
  output_count: number;
  source_recording_id?: string | null;
  created_at: string;
  updated_at: string;
  approved_version?: number | null;
  last_execution_status?: string | null;
  last_execution_id?: string | null;
}

export interface WorkflowListResponse {
  items: WorkflowSummary[];
  total: number;
}

export interface WorkflowPatchRequest {
  name?: string;
  description?: string;
  inputs?: WorkflowInputVariable[];
  steps?: WorkflowStep[];
  outputs?: WorkflowOutputDefinition[];
  promote_constant_step_id?: string;
  promote_variable_id?: string;
  promote_variable_name?: string;
}
