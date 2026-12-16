"use client";

import { useEffect, useMemo, useState } from "react";
import { AlertTriangle, Clock, Eye, EyeOff, Loader2, ShieldCheck, X } from "lucide-react";
import { ConditionBuilder } from "@/components/monitoring/condition-builder";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { monitorsService } from "@/services/monitors-service";
import type { ExecutionMode } from "@/types/execution";
import type {
  MonitorCreateRequest,
  MonitorRecord,
  MonitoringCondition,
  Phase4ScheduleType,
  ReportingPolicyMode,
  ScheduleConfig,
} from "@/types/phase4";
import type { WorkflowRecord } from "@/types/workflow";

const TIMEZONES = [
  "UTC",
  "America/New_York",
  "America/Chicago",
  "America/Denver",
  "America/Los_Angeles",
  "Europe/London",
  "Europe/Berlin",
  "Asia/Kolkata",
  "Asia/Tokyo",
];

const WEEKDAYS = [
  { idx: 0, label: "Mon" },
  { idx: 1, label: "Tue" },
  { idx: 2, label: "Wed" },
  { idx: 3, label: "Thu" },
  { idx: 4, label: "Fri" },
  { idx: 5, label: "Sat" },
  { idx: 6, label: "Sun" },
];

type FrequencyPreset =
  | "demo_15s"
  | "demo_30s"
  | "demo_60s"
  | "15m"
  | "1h"
  | "6h"
  | "24h"
  | "daily"
  | "weekly"
  | "one_time"
  | "custom";

function isLocalhostDemoOrigins(origins: string[]): boolean {
  if (origins.length === 0) return false;
  return origins.every((o) => /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?\/?$/i.test(o));
}

function buildHumanSummary(
  preset: FrequencyPreset,
  schedule: ScheduleConfig,
  conditions: MonitoringCondition[]
): string {
  const condText =
    conditions.some((c) => c.condition_type === "new_record_discovered")
      ? "when new announcements or records are discovered"
      : conditions.some((c) => c.condition_type === "numeric_below_threshold")
        ? "when your numeric threshold is crossed"
        : "when meaningful changes or issues occur";

  if (preset === "demo_15s") {
    return `Echo will check this site every 15 seconds (${schedule.timezone}) and notify you ${condText}.`;
  }
  if (preset === "demo_30s") {
    return `Echo will check this site every 30 seconds (${schedule.timezone}) and notify you ${condText}.`;
  }
  if (preset === "demo_60s") {
    return `Echo will check this site every 60 seconds (${schedule.timezone}) and notify you ${condText}.`;
  }
  if (preset === "15m") return `Echo will check this site every 15 minutes (${schedule.timezone}) and notify you ${condText}.`;
  if (preset === "1h") return `Echo will check this site every hour (${schedule.timezone}) and notify you ${condText}.`;
  if (preset === "6h") return `Echo will check this site every six hours (${schedule.timezone}) and notify you ${condText}.`;
  if (preset === "24h") return `Echo will check this site every 24 hours (${schedule.timezone}) and notify you ${condText}.`;
  if (preset === "daily") return `Echo will check this site daily at ${schedule.local_time_hhmm || "09:00"} (${schedule.timezone}) and notify you ${condText}.`;
  if (preset === "weekly") return `Echo will check this site weekly at ${schedule.local_time_hhmm || "09:00"} (${schedule.timezone}) and notify you ${condText}.`;
  if (preset === "one_time") return `Echo will run a one-time check at the scheduled date (${schedule.timezone}) and notify you ${condText}.`;
  return `Echo will check every ${schedule.interval_minutes ?? 30} minutes (${schedule.timezone}) and notify you ${condText}.`;
}

export function MonitorConfigDialog({
  open,
  workflow,
  workflows,
  existingMonitor,
  defaultInputs,
  onClose,
  onSaved,
}: {
  open: boolean;
  workflow?: WorkflowRecord | null;
  workflows?: WorkflowRecord[];
  existingMonitor?: MonitorRecord | null;
  defaultInputs?: Record<string, string | number | boolean>;
  onClose: () => void;
  onSaved: (monitor: MonitorRecord) => void;
}) {
  const { notify } = useToast();
  const browserTz = useMemo(() => {
    try {
      const detected = Intl.DateTimeFormat().resolvedOptions().timeZone;
      return TIMEZONES.includes(detected) ? detected : "UTC";
    } catch {
      return "UTC";
    }
  }, []);

  const eligibleWorkflows = useMemo(
    () => (workflows ?? (workflow ? [workflow] : [])).filter((w) => w.status === "approved"),
    [workflow, workflows]
  );

  const [selectedWorkflowId, setSelectedWorkflowId] = useState<string>(
    existingMonitor?.workflow_id ?? workflow?.id ?? eligibleWorkflows[0]?.id ?? ""
  );
  const activeWorkflow = useMemo(
    () =>
      eligibleWorkflows.find((w) => w.id === selectedWorkflowId) ??
      workflow ??
      eligibleWorkflows[0] ??
      null,
    [eligibleWorkflows, selectedWorkflowId, workflow]
  );

  const origins = activeWorkflow?.definition.permissions.allowed_origins ?? [];
  const isLocalDemo = isLocalhostDemoOrigins(origins);
  const allowDemoIntervals = origins.length > 0 && origins.every((origin) =>
    isLocalhostDemoOrigins([origin]) || /^https:\/\/(huggingface\.co|news\.ycombinator\.com|finance\.yahoo\.com)\/?$/i.test(origin)
  );

  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [preset, setPreset] = useState<FrequencyPreset>("6h");
  const [customMinutes, setCustomMinutes] = useState(30);
  const [localTime, setLocalTime] = useState("09:00");
  const [daysOfWeek, setDaysOfWeek] = useState<number[]>([0, 2, 4]);
  const [runAtLocal, setRunAtLocal] = useState("");
  const [timezone, setTimezone] = useState(browserTz);
  const [inputs, setInputs] = useState<Record<string, string | number | boolean>>({});
  const [conditions, setConditions] = useState<MonitoringCondition[]>([
    {
      id: "cond_default",
      condition_type: "any_meaningful_change",
      transition_only: true,
      repeat_notify: false,
    },
  ]);
  const [reportingPolicy, setReportingPolicy] =
    useState<ReportingPolicyMode>("meaningful_changes_only");
  const [executionMode, setExecutionMode] = useState<ExecutionMode>("headless");
  const [notifyOnChange, setNotifyOnChange] = useState(true);
  const [notifyOnFailure, setNotifyOnFailure] = useState(true);
  const [notifyOnCompleted, setNotifyOnCompleted] = useState(false);
  const [recurringAuthorized, setRecurringAuthorized] = useState(false);
  const [saving, setSaving] = useState(false);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    if (existingMonitor) {
      setSelectedWorkflowId(existingMonitor.workflow_id);
      setName(existingMonitor.name);
      setDescription(existingMonitor.description);
      setTimezone(existingMonitor.schedule.timezone);
      setInputs(existingMonitor.persistent_inputs);
      setConditions(existingMonitor.conditions);
      setReportingPolicy(existingMonitor.reporting_policy);
      setExecutionMode(existingMonitor.execution_policy.execution_mode);
      setNotifyOnChange(existingMonitor.notification_preferences.notify_on_change);
      setNotifyOnFailure(existingMonitor.notification_preferences.notify_on_failure);
      setNotifyOnCompleted(existingMonitor.notification_preferences.notify_on_completed);
      setRecurringAuthorized(false);
      if (existingMonitor.schedule.interval_seconds === 15) setPreset("demo_15s");
      else if (existingMonitor.schedule.interval_seconds === 30) setPreset("demo_30s");
      else if (existingMonitor.schedule.interval_seconds === 60) setPreset("demo_60s");
      else if (existingMonitor.schedule.schedule_type === "daily") {
        setPreset("daily");
        setLocalTime(existingMonitor.schedule.local_time_hhmm || "09:00");
      } else if (existingMonitor.schedule.schedule_type === "weekly") {
        setPreset("weekly");
        setLocalTime(existingMonitor.schedule.local_time_hhmm || "09:00");
        setDaysOfWeek(existingMonitor.schedule.days_of_week);
      } else if (existingMonitor.schedule.schedule_type === "one_time") {
        setPreset("one_time");
      } else {
        const mins = existingMonitor.schedule.interval_minutes ?? 360;
        if (mins === 15) setPreset("15m");
        else if (mins === 60) setPreset("1h");
        else if (mins === 360) setPreset("6h");
        else if (mins === 1440) setPreset("24h");
        else {
          setPreset("custom");
          setCustomMinutes(mins);
        }
      }
      return;
    }

    if (activeWorkflow) {
      setName(`${activeWorkflow.name} Monitor`);
      setDescription(activeWorkflow.description || "");
      const seeded: Record<string, string | number | boolean> = {};
      for (const v of activeWorkflow.definition.inputs) {
        if (defaultInputs && defaultInputs[v.id] !== undefined) {
          seeded[v.id] = defaultInputs[v.id];
        } else if (v.default !== undefined && v.default !== null) {
          seeded[v.id] = v.default;
        } else if (v.type === "boolean") {
          seeded[v.id] = false;
        } else {
          seeded[v.id] = "";
        }
      }
      setInputs(seeded);
      setExecutionMode("headless");
      setRecurringAuthorized(false);
      setErrMsg(null);
    }
  }, [activeWorkflow, defaultInputs, existingMonitor, open]);

  if (!open) return null;

  const schedulePayload: ScheduleConfig = (() => {
    let schedule_type: Phase4ScheduleType = "interval";
    let interval_minutes: number | null = 360;
    let interval_seconds: number | null = null;
    let is_demo_interval = false;
    let run_at: string | null = null;

    if (preset === "demo_15s") {
      interval_seconds = 15;
      interval_minutes = null;
      is_demo_interval = true;
    } else if (preset === "demo_30s") {
      interval_seconds = 30;
      interval_minutes = null;
      is_demo_interval = true;
    } else if (preset === "demo_60s") {
      interval_seconds = 60;
      interval_minutes = null;
      is_demo_interval = true;
    } else if (preset === "15m") {
      interval_minutes = 15;
    } else if (preset === "1h") {
      interval_minutes = 60;
    } else if (preset === "6h") {
      interval_minutes = 360;
    } else if (preset === "24h") {
      interval_minutes = 1440;
    } else if (preset === "custom") {
      interval_minutes = Math.max(isLocalDemo ? 1 : 15, customMinutes);
    } else if (preset === "daily") {
      schedule_type = "daily";
      interval_minutes = null;
    } else if (preset === "weekly") {
      schedule_type = "weekly";
      interval_minutes = null;
    } else if (preset === "one_time") {
      schedule_type = "one_time";
      interval_minutes = null;
      run_at = runAtLocal
        ? new Date(runAtLocal).toISOString()
        : new Date(Date.now() + 15 * 60 * 1000).toISOString();
    }

    return {
      schedule_type,
      preset,
      interval_minutes,
      interval_seconds,
      run_at,
      local_time_hhmm: localTime,
      days_of_week: daysOfWeek,
      timezone,
      missed_execution_policy: "coalesce_skip",
      grace_period_seconds: 300,
      is_demo_interval,
    };
  })();

  const humanSummary = buildHumanSummary(preset, schedulePayload, conditions);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!activeWorkflow) return;
    if (!recurringAuthorized) {
      setErrMsg("Please review and check the recurring execution authorization box.");
      return;
    }

    setSaving(true);
    setErrMsg(null);
    try {
      let saved: MonitorRecord;
      if (existingMonitor) {
        saved = await monitorsService.update(existingMonitor.id, {
          name,
          description,
          persistent_inputs: inputs,
          schedule: schedulePayload,
          execution_policy: {
            ...existingMonitor.execution_policy,
            execution_mode: executionMode,
            max_runs_per_hour: schedulePayload.interval_seconds === 15
              ? Math.max(240, existingMonitor.execution_policy.max_runs_per_hour)
              : schedulePayload.interval_seconds === 30
              ? Math.max(120, existingMonitor.execution_policy.max_runs_per_hour)
              : schedulePayload.interval_seconds === 60
                ? Math.max(60, existingMonitor.execution_policy.max_runs_per_hour)
                : existingMonitor.execution_policy.max_runs_per_hour,
          },
          conditions,
          reporting_policy: reportingPolicy,
          notification_preferences: {
            ...existingMonitor.notification_preferences,
            notify_on_change: notifyOnChange,
            notify_on_failure: notifyOnFailure,
            notify_on_completed: notifyOnCompleted,
          },
          recurring_authorized: true,
        });
      } else {
        const payload: MonitorCreateRequest = {
          workflow_id: activeWorkflow.id,
          name,
          description,
          persistent_inputs: inputs,
          schedule: schedulePayload,
          execution_policy: {
            execution_mode: executionMode,
            self_healing: true,
            max_duration_seconds: 120,
            max_recovery_attempts: 2,
            max_consecutive_failures: 3,
            max_runs_per_hour: allowDemoIntervals
              ? schedulePayload.interval_seconds === 15 ? 240 : 120
              : 12,
            max_ai_calls_per_execution: 3,
          },
          conditions,
          notification_preferences: {
            notify_on_change: notifyOnChange,
            notify_on_condition: true,
            notify_on_failure: notifyOnFailure,
            notify_on_approval_required: true,
            notify_on_auto_paused: true,
            notify_on_reporting_failure: true,
            notify_on_completed: notifyOnCompleted,
          },
          reporting_policy: reportingPolicy,
          recurring_authorized: true,
          enabled: true,
        };
        saved = await monitorsService.create(payload);
      }

      notify({
        title: existingMonitor ? "Monitor updated" : "Autonomous monitoring enabled",
        tone: "success",
      });
      onSaved(saved);
      onClose();
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : "Could not save monitor configuration.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="monitor-config-title"
      data-testid="monitor-config-dialog"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm"
    >
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-modal border border-strong bg-surface/95 p-6 shadow-2xl backdrop-blur-md">
        <div className="flex items-start justify-between gap-3 border-b border-border pb-4">
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-panel border border-[var(--accent-border)] bg-[var(--accent-subtle)] text-accent-text">
              <Clock className="h-4 w-4" aria-hidden="true" />
            </span>
            <div>
              <h2 id="monitor-config-title" className="text-[18px] font-semibold text-ink-primary">
                {existingMonitor ? "Edit Autonomous Monitor" : "Enable Autonomous Monitoring"}
              </h2>
              <p className="text-[12.5px] text-ink-secondary">
                Schedule recurring browser runs, change detection, and notifications.
              </p>
            </div>
          </div>
          <button
            type="button"
            aria-label="Close monitor dialog"
            onClick={onClose}
            className="rounded-button p-1.5 text-ink-muted hover:bg-hover hover:text-ink-primary"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        {!activeWorkflow ? (
          <div className="mt-5 rounded-panel border border-[var(--status-warning-border)] bg-[var(--status-warning-bg)] p-4 text-[13px] text-ink-primary">
            No approved workflow is available yet. Approve a workflow before enabling autonomous monitoring.
          </div>
        ) : (
          <form onSubmit={(e) => void handleSubmit(e)} className="mt-5 space-y-5">
            {/* 1. Workflow & Name */}
            <div className="grid gap-3 sm:grid-cols-2">
              {eligibleWorkflows.length > 1 && !existingMonitor ? (
                <div className="space-y-1 sm:col-span-2">
                  <label className="text-[12.5px] font-medium text-ink-secondary">
                    Approved Workflow
                  </label>
                  <select
                    value={selectedWorkflowId}
                    onChange={(e) => setSelectedWorkflowId(e.target.value)}
                    className="h-9 w-full rounded-button border border-border bg-app px-3 text-[13px] text-ink-primary"
                  >
                    {eligibleWorkflows.map((w) => (
                      <option key={w.id} value={w.id}>
                        {w.name} (v{w.version})
                      </option>
                    ))}
                  </select>
                </div>
              ) : null}

              <div className="space-y-1">
                <label htmlFor="mon-name" className="text-[12.5px] font-medium text-ink-secondary">
                  Monitor Name
                </label>
                <Input
                  id="mon-name"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                />
              </div>

              <div className="space-y-1">
                <label htmlFor="mon-tz" className="text-[12.5px] font-medium text-ink-secondary">
                  Time Zone (IANA)
                </label>
                <select
                  id="mon-tz"
                  value={timezone}
                  onChange={(e) => setTimezone(e.target.value)}
                  className="h-9 w-full rounded-button border border-border bg-app px-3 text-[13px] text-ink-primary"
                >
                  {TIMEZONES.map((tz) => (
                    <option key={tz} value={tz}>
                      {tz}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {/* 2. Schedule */}
            <div className="space-y-3 rounded-panel border border-border bg-app p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-[13px] font-semibold text-ink-primary">Schedule</span>
                {allowDemoIntervals ? (
                  <Badge variant="info">{isLocalDemo ? "Local demo intervals unlocked" : origins.includes("https://finance.yahoo.com") ? "Yahoo Finance demo intervals unlocked" : origins.includes("https://news.ycombinator.com") ? "Hacker News demo intervals unlocked" : "Hugging Face demo intervals unlocked"}</Badge>
                ) : null}
              </div>

              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                {[
                  ...(allowDemoIntervals
                    ? [
                        { id: "demo_15s" as const, label: "Every 15s (Demo)" },
                        { id: "demo_30s" as const, label: "Every 30s (Demo)" },
                        { id: "demo_60s" as const, label: "Every 60s (Demo)" },
                      ]
                    : []),
                  { id: "15m" as const, label: "Every 15 min" },
                  { id: "1h" as const, label: "Every hour" },
                  { id: "6h" as const, label: "Every 6 hours" },
                  { id: "24h" as const, label: "Every 24 hours" },
                  { id: "daily" as const, label: "Daily" },
                  { id: "weekly" as const, label: "Weekly" },
                  { id: "one_time" as const, label: "One-time" },
                  { id: "custom" as const, label: "Custom" },
                ].map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => setPreset(opt.id)}
                    className={`rounded-button border px-2.5 py-2 text-[12px] font-medium transition-surface ${
                      preset === opt.id
                        ? "border-accent bg-[var(--accent-subtle)] text-accent-text"
                        : "border-border bg-surface text-ink-secondary hover:text-ink-primary"
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>

              {preset === "custom" ? (
                <div className="flex items-center gap-2">
                  <label className="text-[12.5px] text-ink-secondary">Interval (minutes):</label>
                  <Input
                    type="number"
                    min={isLocalDemo ? 1 : 15}
                    value={customMinutes}
                    onChange={(e) => setCustomMinutes(Number(e.target.value) || 15)}
                    className="w-28"
                  />
                </div>
              ) : null}

              {preset === "daily" || preset === "weekly" ? (
                <div className="flex flex-wrap items-center gap-4">
                  <div className="flex items-center gap-2">
                    <label className="text-[12.5px] text-ink-secondary">Local time:</label>
                    <Input
                      type="time"
                      value={localTime}
                      onChange={(e) => setLocalTime(e.target.value)}
                      className="w-32"
                    />
                  </div>
                  {preset === "weekly" ? (
                    <div className="flex flex-wrap items-center gap-1.5">
                      {WEEKDAYS.map((d) => {
                        const active = daysOfWeek.includes(d.idx);
                        return (
                          <button
                            key={d.idx}
                            type="button"
                            onClick={() =>
                              setDaysOfWeek((prev) =>
                                prev.includes(d.idx)
                                  ? prev.length > 1
                                    ? prev.filter((x) => x !== d.idx)
                                    : prev
                                  : [...prev, d.idx].sort()
                              )
                            }
                            className={`rounded px-2 py-1 text-[11.5px] font-medium ${
                              active
                                ? "bg-accent text-white"
                                : "border border-border bg-surface text-ink-secondary"
                            }`}
                          >
                            {d.label}
                          </button>
                        );
                      })}
                    </div>
                  ) : null}
                </div>
              ) : null}

              {preset === "one_time" ? (
                <div className="flex items-center gap-2">
                  <label className="text-[12.5px] text-ink-secondary">Run at (local):</label>
                  <Input
                    type="datetime-local"
                    value={runAtLocal}
                    onChange={(e) => setRunAtLocal(e.target.value)}
                    className="w-60"
                  />
                </div>
              ) : null}

              <p
                data-testid="human-schedule-summary"
                className="rounded-button border border-border bg-surface px-3.5 py-2.5 text-[12.5px] text-ink-primary"
              >
                {humanSummary}
              </p>
            </div>

            {/* 3. Persistent Inputs */}
            {activeWorkflow.definition.inputs.length > 0 ? (
              <div className="space-y-2.5">
                <p className="text-[13px] font-semibold text-ink-primary">Persistent Inputs</p>
                <div className="grid gap-3 sm:grid-cols-2">
                  {activeWorkflow.definition.inputs.map((inp) => (
                    <div key={inp.id} className="space-y-1">
                      <label className="text-[12px] font-medium text-ink-secondary">
                        {inp.name}
                      </label>
                      <Input
                        value={String(inputs[inp.id] ?? "")}
                        onChange={(e) =>
                          setInputs((prev) => ({ ...prev, [inp.id]: e.target.value }))
                        }
                      />
                    </div>
                  ))}
                </div>
              </div>
            ) : null}

            {/* 4. Monitoring Conditions */}
            <ConditionBuilder
              conditions={conditions}
              outputs={activeWorkflow.definition.outputs}
              onChange={setConditions}
            />

            {/* 4.5 Browser Execution Mode */}
            <div className="space-y-2">
              <span className="block text-[12.5px] font-semibold text-ink-primary">
                Browser Execution Mode
              </span>
              <div className="grid gap-2.5 sm:grid-cols-2">
                <button
                  type="button"
                  data-testid="monitor-mode-headless"
                  onClick={() => setExecutionMode("headless")}
                  className={`flex items-start gap-2.5 rounded-button border px-3.5 py-2.5 text-left transition-surface ${
                    executionMode === "headless"
                      ? "border-accent bg-[var(--accent-subtle)] text-ink-primary"
                      : "border-border bg-app text-ink-secondary hover:text-ink-primary"
                  }`}
                >
                  <EyeOff
                    className={`mt-0.5 h-4 w-4 shrink-0 ${
                      executionMode === "headless" ? "text-accent-text" : "text-ink-muted"
                    }`}
                    aria-hidden="true"
                  />
                  <div>
                    <p className="text-[12.5px] font-semibold text-ink-primary">
                      Run in background
                    </p>
                    <p className="text-[11.5px] text-ink-secondary">
                      Run Chromium invisibly in the background.
                    </p>
                  </div>
                </button>

                <button
                  type="button"
                  data-testid="monitor-mode-headed"
                  onClick={() => setExecutionMode("headed")}
                  className={`flex items-start gap-2.5 rounded-button border px-3.5 py-2.5 text-left transition-surface ${
                    executionMode === "headed"
                      ? "border-accent bg-[var(--accent-subtle)] text-ink-primary"
                      : "border-border bg-app text-ink-secondary hover:text-ink-primary"
                  }`}
                >
                  <Eye
                    className={`mt-0.5 h-4 w-4 shrink-0 ${
                      executionMode === "headed" ? "text-accent-text" : "text-ink-muted"
                    }`}
                    aria-hidden="true"
                  />
                  <div>
                    <p className="text-[12.5px] font-semibold text-ink-primary">
                      Watch browser
                    </p>
                    <p className="text-[11.5px] text-ink-secondary">
                      Open and display the Chromium window on every run.
                    </p>
                  </div>
                </button>
              </div>
            </div>

            {/* 5. Reporting & Notification Preferences */}
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label className="text-[12.5px] font-semibold text-ink-primary">
                  AI Reporting Policy
                </label>
                <select
                  value={reportingPolicy}
                  onChange={(e) => setReportingPolicy(e.target.value as ReportingPolicyMode)}
                  className="h-9 w-full rounded-button border border-border bg-app px-3 text-[12.5px] text-ink-primary"
                >
                  <option value="meaningful_changes_only">
                    AI report when meaningful changes occur (Recommended)
                  </option>
                  <option value="every_execution">AI report on every run</option>
                  <option value="conditions_satisfied">
                    AI report when conditions match
                  </option>
                  <option value="deterministic_only">Deterministic summaries only (Zero AI cost)</option>
                </select>
              </div>

              <div className="space-y-1.5">
                <span className="text-[12.5px] font-semibold text-ink-primary">
                  Notifications
                </span>
                <div className="space-y-1.5 text-[12.5px] text-ink-secondary">
                  <label className="flex cursor-pointer items-center gap-2">
                    <input
                      type="checkbox"
                      checked={notifyOnChange}
                      onChange={(e) => setNotifyOnChange(e.target.checked)}
                    />
                    <span>Notify on discoveries &amp; tracked changes</span>
                  </label>
                  <label className="flex cursor-pointer items-center gap-2">
                    <input
                      type="checkbox"
                      checked={notifyOnFailure}
                      onChange={(e) => setNotifyOnFailure(e.target.checked)}
                    />
                    <span>Notify on failures or human approvals</span>
                  </label>
                  <label className="flex cursor-pointer items-center gap-2">
                    <input
                      type="checkbox"
                      checked={notifyOnCompleted}
                      onChange={(e) => setNotifyOnCompleted(e.target.checked)}
                    />
                    <span>Also notify on routine unchanged runs</span>
                  </label>
                </div>
              </div>
            </div>

            {/* 6. Recurring Execution Authorization */}
            <div className="space-y-2 rounded-panel border border-[var(--accent-border)] bg-[var(--accent-subtle)]/50 p-4 text-[12.5px]">
              <div className="flex items-center gap-2 font-semibold text-ink-primary">
                <ShieldCheck className="h-4 w-4 text-accent-text" aria-hidden="true" />
                <span>Recurring Execution Authorization (v{activeWorkflow.version})</span>
              </div>
              <p className="text-ink-secondary">
                Authorized origins:{" "}
                <span className="font-mono text-ink-primary">
                  {activeWorkflow.definition.permissions.allowed_origins.join(", ")}
                </span>
                . Local scheduled monitoring requires the Echo backend and host computer to remain running.
              </p>
              <label className="flex cursor-pointer items-start gap-2 pt-1 font-medium text-ink-primary">
                <input
                  type="checkbox"
                  checked={recurringAuthorized}
                  onChange={(e) => setRecurringAuthorized(e.target.checked)}
                  data-testid="recurring-auth-checkbox"
                  className="mt-0.5"
                />
                <span>
                  I explicitly authorize Echo to execute this approved workflow automatically on the configured schedule.
                </span>
              </label>
            </div>

            {errMsg ? (
              <div className="flex items-center gap-2 rounded-button border border-[var(--status-error-border)] bg-[var(--status-error-bg)] px-3.5 py-2.5 text-[12.5px] text-status-error">
                <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{errMsg}</span>
              </div>
            ) : null}

            <div className="flex flex-wrap items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={onClose}>
                Cancel
              </Button>
              <Button
                type="submit"
                disabled={saving || !recurringAuthorized}
                data-testid="save-monitor-btn"
              >
                {saving ? (
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                ) : null}
                <span>{existingMonitor ? "Save Monitor" : "Authorize & Start Monitor"}</span>
              </Button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
