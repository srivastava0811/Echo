import type { ExecutionMode } from "./execution";

export type Phase4ScheduleType = "one_time" | "interval" | "daily" | "weekly";
export type MissedExecutionPolicy = "coalesce_skip" | "coalesce_run_once";

export type MonitorLifecycleStatus =
  | "active"
  | "paused"
  | "disabled"
  | "completed"
  | "requires_review"
  | "requires_attention";

export type MonitorActivityStatus =
  | "idle"
  | "queued"
  | "running"
  | "recovering"
  | "awaiting_approval"
  | "reporting";

export type ReportingPolicyMode =
  | "meaningful_changes_only"
  | "every_execution"
  | "conditions_satisfied"
  | "manual_only"
  | "deterministic_only";

export type MonitoringConditionType =
  | "any_meaningful_change"
  | "new_record_discovered"
  | "record_removed"
  | "selected_field_changed"
  | "numeric_below_threshold"
  | "numeric_above_threshold"
  | "numeric_changed_by"
  | "execution_failed"
  | "human_approval_required"
  | "every_completed_execution";

export interface ScheduleConfig {
  schedule_type: Phase4ScheduleType;
  preset?: string | null;
  interval_minutes?: number | null;
  interval_seconds?: number | null;
  run_at?: string | null;
  local_time_hhmm?: string | null;
  days_of_week: number[];
  timezone: string;
  start_at?: string | null;
  missed_execution_policy: MissedExecutionPolicy;
  grace_period_seconds: number;
  is_demo_interval: boolean;
}

export interface MonitoringCondition {
  id: string;
  condition_type: MonitoringConditionType;
  output_id?: string | null;
  field_name?: string | null;
  threshold_value?: number | null;
  currency_or_unit?: string | null;
  transition_only: boolean;
  repeat_notify: boolean;
  description?: string | null;
}

export interface MonitorExecutionPolicy {
  execution_mode: ExecutionMode;
  self_healing: boolean;
  max_duration_seconds: number;
  max_recovery_attempts: number;
  max_consecutive_failures: number;
  max_runs_per_hour: number;
  max_ai_calls_per_execution: number;
}

export interface MonitorNotificationPreferences {
  notify_on_change: boolean;
  notify_on_condition: boolean;
  notify_on_failure: boolean;
  notify_on_approval_required: boolean;
  notify_on_auto_paused: boolean;
  notify_on_reporting_failure: boolean;
  notify_on_completed: boolean;
}

export interface MonitorRecord {
  id: string;
  name: string;
  description: string;
  workflow_id: string;
  workflow_name: string;
  approved_workflow_version: number;
  approval_fingerprint: string;
  authorized_origins: string[];
  persistent_inputs: Record<string, string | number | boolean>;
  schedule: ScheduleConfig;
  schedule_summary: string;
  enabled: boolean;
  lifecycle_status: MonitorLifecycleStatus;
  activity_status: MonitorActivityStatus;
  execution_policy: MonitorExecutionPolicy;
  conditions: MonitoringCondition[];
  notification_preferences: MonitorNotificationPreferences;
  reporting_policy: ReportingPolicyMode;
  baseline_execution_id?: string | null;
  last_execution_id?: string | null;
  last_execution_status?: string | null;
  last_execution_at?: string | null;
  next_run_at?: string | null;
  consecutive_failures: number;
  total_runs: number;
  total_discoveries: number;
  attention_reason?: string | null;
  last_skipped_reason?: string | null;
  recurring_authorized: boolean;
  created_at: string;
  updated_at: string;
}

export interface MonitorCreateRequest {
  workflow_id: string;
  name: string;
  description?: string;
  persistent_inputs: Record<string, string | number | boolean>;
  schedule: ScheduleConfig;
  execution_policy: MonitorExecutionPolicy;
  conditions: MonitoringCondition[];
  notification_preferences: MonitorNotificationPreferences;
  reporting_policy: ReportingPolicyMode;
  recurring_authorized: boolean;
  enabled?: boolean;
}

export interface MonitorUpdateRequest {
  name?: string;
  description?: string;
  persistent_inputs?: Record<string, string | number | boolean>;
  schedule?: ScheduleConfig;
  execution_policy?: MonitorExecutionPolicy;
  conditions?: MonitoringCondition[];
  notification_preferences?: MonitorNotificationPreferences;
  reporting_policy?: ReportingPolicyMode;
  recurring_authorized?: boolean;
}

export interface MonitorListResponse {
  items: MonitorRecord[];
  total: number;
}

export type NotificationType =
  | "new_information_discovered"
  | "tracked_value_changed"
  | "threshold_condition_satisfied"
  | "execution_failed"
  | "human_approval_required"
  | "monitor_auto_paused"
  | "workflow_review_required"
  | "reporting_failure"
  | "scheduled_execution_completed";

export type NotificationSeverity = "info" | "success" | "warning" | "error";

export interface NotificationRecord {
  id: string;
  notification_type: NotificationType;
  severity: NotificationSeverity;
  title: string;
  description: string;
  monitor_id?: string | null;
  monitor_name?: string | null;
  execution_id?: string | null;
  report_id?: string | null;
  comparison_id?: string | null;
  dedup_key: string;
  destination_path: string;
  is_read: boolean;
  read_at?: string | null;
  created_at: string;
}

export interface NotificationListResponse {
  items: NotificationRecord[];
  total: number;
  unread_count: number;
}

export type AnalyticsTimeRange = "24h" | "7d" | "30d" | "all";

export interface AnalyticsSummaryMetrics {
  total_executions: number;
  manual_executions: number;
  scheduled_executions: number;
  successful_executions: number;
  failed_executions: number;
  partial_executions: number;
  cancelled_executions: number;
  execution_success_rate: number | null;
  average_duration_ms: number | null;
  recovery_attempts: number;
  successful_recoveries: number;
  recovery_success_rate: number | null;
  active_monitors: number;
  total_monitors: number;
  discoveries_count: number;
  notifications_count: number;
  ai_invocations: number;
  total_input_tokens: number;
  total_output_tokens: number;
  estimated_cost_usd: number;
}

export interface ExecutionActivityBucket {
  bucket: string;
  succeeded: number;
  failed: number;
  other: number;
}

export interface OutcomeDistributionItem {
  status: string;
  count: number;
}

export interface RecoveryPerformanceBucket {
  tier: string;
  succeeded: number;
  failed: number;
  stopped: number;
}

export interface DiscoveryTrendBucket {
  bucket: string;
  discoveries: number;
}

export interface WorkflowPerformanceRow {
  workflow_id: string;
  workflow_name: string;
  total_executions: number;
  successful_executions: number;
  success_rate: number | null;
  average_duration_ms: number | null;
}

export interface AnalyticsDashboardResponse {
  time_range: AnalyticsTimeRange;
  summary: AnalyticsSummaryMetrics;
  execution_activity: ExecutionActivityBucket[];
  outcome_distribution: OutcomeDistributionItem[];
  recovery_performance: RecoveryPerformanceBucket[];
  discovery_trends: DiscoveryTrendBucket[];
  workflow_performance: WorkflowPerformanceRow[];
}
