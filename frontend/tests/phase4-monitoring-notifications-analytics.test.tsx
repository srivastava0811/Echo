import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AnalyticsDashboard } from "@/components/analytics/analytics-dashboard";
import { AgentExecutionCanvas } from "@/components/canvas/agent-execution-canvas";
import { ConditionBuilder } from "@/components/monitoring/condition-builder";
import { MonitorConfigDialog } from "@/components/monitoring/monitor-config-dialog";
import { MonitoringDashboard } from "@/components/monitoring/monitoring-dashboard";
import { MonitorDetailView } from "@/components/monitoring/monitor-detail-view";
import { executionsService } from "@/services/executions-service";
import { NotificationBell } from "@/components/notifications/notification-bell";
import { analyticsService } from "@/services/analytics-service";
import { monitorsService } from "@/services/monitors-service";
import { notificationsService } from "@/services/notifications-service";
import { workflowsService } from "@/services/workflows-service";
import {
  MONITORING_PIPELINE_NODES,
  type ExecutionEvent,
} from "@/types/events";
import type {
  AnalyticsDashboardResponse,
  MonitorRecord,
  MonitoringCondition,
} from "@/types/phase4";
import type { WorkflowRecord } from "@/types/workflow";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), back: vi.fn() }),
  usePathname: () => "/monitoring",
}));

vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    ...props
  }: {
    href: string;
    children: React.ReactNode;
  }) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}));

const SAMPLE_WORKFLOW: WorkflowRecord = {
  id: "wf_mon_01",
  name: "AI Releases Watch",
  description: "Monitor synthetic announcements",
  version: 1,
  status: "approved",
  proposed_actions_count: 0,
  approval_hash: "hash_123",
  created_at: "2026-12-14T10:00:00Z",
  updated_at: "2026-12-14T10:00:00Z",
  validation_result: {
    valid: true,
    errors: [],
    warnings: [],
    step_count: 1,
    input_count: 1,
  },
  definition: {
    schema_version: "1.0.0",
    id: "wf_mon_01",
    version: 1,
    name: "AI Releases Watch",
    description: "Monitor synthetic announcements",
    status: "approved",
    inputs: [
      {
        id: "query",
        name: "Query",
        type: "string",
        required: true,
        default: "Monitors",
      },
    ],
    outputs: [
      {
        id: "products",
        name: "Products",
        type: "array",
        approved: true,
        fields: { price: "string", name: "string" },
      },
    ],
    permissions: {
      allowed_domains: ["localhost"],
      allowed_origins: ["http://localhost:8080"],
      allow_external_navigation: false,
      require_consequential_action_approval: true,
      allow_data_extraction: true,
      approved_extraction_selectors: [],
    },
    settings: {
      browser: "chromium",
      execution_mode: "headed",
      timeout_ms: 10000,
      max_retries: 2,
      self_healing: true,
    },
    trigger_preferences: {
      mode: "manual",
      scheduling_enabled: false,
    },
    reporting: { enabled: true, trigger: "always", format: "brief" },
    monitoring: {
      enabled: true,
      comparison_strategy: "previous_successful_execution",
      snapshot_retention_limit: 20,
    },
    steps: [
      {
        id: "step_001",
        type: "navigate",
        name: "Open Demo",
        intent: "Open demo site",
        parameters: { url: "http://localhost:8080/" },
        source_event_ids: ["ev_1"],
        expected_outcomes: [],
        requires_approval: false,
        repeatable: false,
      },
    ],
  },
};

const SAMPLE_MONITOR: MonitorRecord = {
  id: "mon_01",
  name: "Catalog Price Watch",
  description: "Tracks demo catalog",
  workflow_id: "wf_mon_01",
  workflow_name: "AI Releases Watch",
  approved_workflow_version: 1,
  approval_fingerprint: "hash_123",
  authorized_origins: ["http://localhost:8080"],
  persistent_inputs: { query: "Monitors" },
  schedule: {
    schedule_type: "interval",
    interval_seconds: 60,
    days_of_week: [],
    timezone: "UTC",
    missed_execution_policy: "coalesce_skip",
    grace_period_seconds: 300,
    is_demo_interval: true,
  },
  schedule_summary: "Every 60 seconds (UTC · demo)",
  enabled: true,
  lifecycle_status: "active",
  activity_status: "idle",
  execution_policy: {
    execution_mode: "headed",
    self_healing: true,
    max_duration_seconds: 120,
    max_recovery_attempts: 2,
    max_consecutive_failures: 3,
    max_runs_per_hour: 60,
    max_ai_calls_per_execution: 3,
  },
  conditions: [],
  notification_preferences: {
    notify_on_change: true,
    notify_on_condition: true,
    notify_on_failure: true,
    notify_on_approval_required: true,
    notify_on_auto_paused: true,
    notify_on_reporting_failure: true,
    notify_on_completed: false,
  },
  reporting_policy: "meaningful_changes_only",
  consecutive_failures: 0,
  total_runs: 2,
  total_discoveries: 1,
  recurring_authorized: true,
  created_at: "2026-12-14T10:00:00Z",
  updated_at: "2026-12-14T11:00:00Z",
};

describe("automatic monitoring updates", () => {
  afterEach(() => { vi.useRealTimers(); vi.restoreAllMocks(); });

  it("updates dashboard run counts without user refresh", async () => {
    vi.useFakeTimers();
    const list = vi.spyOn(monitorsService, "list").mockResolvedValue({ items: [SAMPLE_MONITOR], total: 1 });
    vi.spyOn(workflowsService, "list").mockResolvedValue({ items: [], total: 0 });
    vi.spyOn(notificationsService, "list").mockResolvedValue({ items: [], total: 0, unread_count: 0 });
    render(<MonitoringDashboard />);
    await act(async () => {});
    expect(screen.getByTestId("monitoring-dashboard")).toHaveTextContent("Catalog Price Watch");
    list.mockResolvedValue({ items: [{ ...SAMPLE_MONITOR, name: "Updated price watch", total_runs: 3 }], total: 1 });
    await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
    expect(screen.getByTestId("monitoring-dashboard")).toHaveTextContent("Updated price watch");
    expect(list).toHaveBeenCalledTimes(2);
  });

  it("updates detail history and fetches the new run's persisted report", async () => {
    vi.useFakeTimers();
    const monitor = vi.spyOn(monitorsService, "getById").mockResolvedValue(SAMPLE_MONITOR);
    const history = vi.spyOn(monitorsService, "history").mockResolvedValue({ items: [], total: 0 });
    vi.spyOn(workflowsService, "getById").mockResolvedValue(SAMPLE_WORKFLOW);
    const reports = vi.spyOn(executionsService, "getExistingReport").mockRejectedValue(new Error("not ready"));
    const generatingGet = vi.spyOn(executionsService, "getReport");
    const comparisons = vi.spyOn(executionsService, "getComparison").mockRejectedValue(new Error("no baseline"));
    render(<MonitorDetailView monitorId="mon_01" />);
    await act(async () => {});
    expect(screen.getByText("Execution History (0)")).toBeInTheDocument();
    monitor.mockResolvedValue({ ...SAMPLE_MONITOR, last_execution_id: "new_run", total_runs: 3 });
    history.mockResolvedValue({ items: [{ execution_id: "new_run", workflow_id: "wf_mon_01", workflow_name: "AI Releases Watch",
      status: "completed", started_at: "2026-12-15T18:00:00Z", duration_ms: 1200, trigger_type: "scheduled" } as never], total: 1 });
    await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
    expect(screen.getByText("Execution History (1)")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "View report" })).toHaveAttribute("href", "/executions/new_run");
    expect(reports).toHaveBeenCalledWith("new_run");
    expect(comparisons).toHaveBeenCalledWith("new_run");
    expect(generatingGet).not.toHaveBeenCalled();
  });
});

describe("Phase 4 Monitoring, Notifications, Analytics & Canvas UI", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders ConditionBuilder and allows adding structured numeric threshold rules", () => {
    const onChange = vi.fn();
    const initial: MonitoringCondition[] = [];

    render(
      <ConditionBuilder
        conditions={initial}
        outputs={SAMPLE_WORKFLOW.definition.outputs}
        onChange={onChange}
      />
    );

    fireEvent.click(screen.getByTestId("add-condition-btn"));
    expect(onChange).toHaveBeenCalledTimes(1);
    const added = onChange.mock.calls[0][0][0] as MonitoringCondition;
    expect(added.condition_type).toBe("new_record_discovered");

    const numericRule: MonitoringCondition = {
      id: "cond_price",
      condition_type: "numeric_below_threshold",
      field_name: "price",
      threshold_value: 800,
      currency_or_unit: "USD",
      transition_only: true,
      repeat_notify: false,
    };

    render(
      <ConditionBuilder
        conditions={[numericRule]}
        outputs={SAMPLE_WORKFLOW.definition.outputs}
        onChange={onChange}
      />
    );
    expect(
      screen.getByText(/Notify once when threshold is first crossed/i)
    ).toBeInTheDocument();
  });

  it("renders MonitorConfigDialog with demo intervals unlocked and gates save on authorization", () => {
    render(
      <MonitorConfigDialog
        open={true}
        workflow={SAMPLE_WORKFLOW}
        onClose={vi.fn()}
        onSaved={vi.fn()}
      />
    );

    expect(screen.getByText("Local demo intervals unlocked")).toBeInTheDocument();
    expect(screen.getByTestId("human-schedule-summary")).toHaveTextContent(
      /Echo will check this site every six hours/i
    );

    fireEvent.click(screen.getByRole("button", { name: "Every 30s (Demo)" }));
    expect(screen.getByTestId("human-schedule-summary")).toHaveTextContent(
      /every 30 seconds/i
    );

    const headlessBtn = screen.getByTestId("monitor-mode-headless");
    const headedBtn = screen.getByTestId("monitor-mode-headed");
    expect(headlessBtn).toHaveTextContent("Run in background");
    expect(headedBtn).toHaveTextContent("Watch browser");
    fireEvent.click(headedBtn);
    expect(headedBtn.className).toContain("border-accent");

    const saveBtn = screen.getByTestId("save-monitor-btn");
    expect(saveBtn).toBeDisabled();

    fireEvent.click(screen.getByTestId("recurring-auth-checkbox"));
    expect(saveBtn).not.toBeDisabled();
  });

  it.each([
    { site: "Hugging Face", origin: "https://huggingface.co", seconds: 15 },
    { site: "Hugging Face", origin: "https://huggingface.co", seconds: 30 },
    { site: "Hugging Face", origin: "https://huggingface.co", seconds: 60 },
    { site: "Hacker News", origin: "https://news.ycombinator.com", seconds: 15 },
    { site: "Hacker News", origin: "https://news.ycombinator.com", seconds: 30 },
    { site: "Hacker News", origin: "https://news.ycombinator.com", seconds: 60 },
    { site: "Yahoo Finance", origin: "https://finance.yahoo.com", seconds: 15 },
    { site: "Yahoo Finance", origin: "https://finance.yahoo.com", seconds: 30 },
    { site: "Yahoo Finance", origin: "https://finance.yahoo.com", seconds: 60 },
  ])("saves a $site monitor at $seconds seconds with sufficient hourly capacity", async ({ site, origin, seconds }) => {
    const workflow = structuredClone(SAMPLE_WORKFLOW);
    workflow.definition.permissions.allowed_origins = [origin];
    const monitor = structuredClone(SAMPLE_MONITOR);
    monitor.authorized_origins = [origin];
    monitor.schedule.interval_seconds = null;
    monitor.schedule.interval_minutes = 15;
    monitor.execution_policy.max_runs_per_hour = 12;
    const update = vi.spyOn(monitorsService, "update").mockResolvedValue(monitor);
    render(<MonitorConfigDialog open workflow={workflow} existingMonitor={monitor} onClose={vi.fn()} onSaved={vi.fn()} />);
    expect(screen.getByText(`${site} demo intervals unlocked`)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: `Every ${seconds}s (Demo)` }));
    expect(screen.getByTestId("human-schedule-summary")).toHaveTextContent(`every ${seconds} seconds`);
    fireEvent.click(screen.getByTestId("recurring-auth-checkbox"));
    fireEvent.click(screen.getByTestId("save-monitor-btn"));
    await waitFor(() => expect(update).toHaveBeenCalledWith(monitor.id, expect.objectContaining({
      schedule: expect.objectContaining({ interval_seconds: seconds }),
      execution_policy: expect.objectContaining({ max_runs_per_hour: 3600 / seconds }),
    })));
  });

  it("creates and reopens a fifteen-second Hugging Face monitor", async () => {
    const workflow = structuredClone(SAMPLE_WORKFLOW);
    workflow.definition.permissions.allowed_origins = ["https://huggingface.co"];
    const monitor = structuredClone(SAMPLE_MONITOR);
    monitor.schedule.interval_seconds = 15;
    monitor.execution_policy.max_runs_per_hour = 240;
    const create = vi.spyOn(monitorsService, "create").mockResolvedValue(monitor);
    const props = { open: true, workflow, onClose: vi.fn(), onSaved: vi.fn() };
    const { rerender } = render(<MonitorConfigDialog {...props} />);
    fireEvent.click(screen.getByRole("button", { name: "Every 15s (Demo)" }));
    fireEvent.click(screen.getByTestId("recurring-auth-checkbox"));
    fireEvent.click(screen.getByTestId("save-monitor-btn"));
    await waitFor(() => expect(create).toHaveBeenCalledWith(expect.objectContaining({
      schedule: expect.objectContaining({ interval_seconds: 15, interval_minutes: null, is_demo_interval: true }),
      execution_policy: expect.objectContaining({ max_runs_per_hour: 240 }),
    })));
    rerender(<MonitorConfigDialog {...props} existingMonitor={monitor} />);
    expect(screen.getByRole("button", { name: "Every 15s (Demo)" }).className).toContain("border-accent");
    expect(screen.getByTestId("human-schedule-summary")).toHaveTextContent("every 15 seconds");
  });

  it("renders NotificationBell unread count, opens dropdown, and marks read", async () => {
    vi.spyOn(notificationsService, "unreadCount").mockResolvedValue({ unread_count: 2 });
    vi.spyOn(notificationsService, "list").mockResolvedValue({
      total: 1,
      unread_count: 2,
      items: [
        {
          id: "ntf_1",
          notification_type: "new_information_discovered",
          severity: "success",
          title: "New item: Catalog Price Watch",
          description: "Discovered Echo 2.0 Announcement",
          dedup_key: "k1",
          destination_path: "/executions/exec_1",
          is_read: false,
          created_at: "2026-12-14T12:00:00Z",
        },
      ],
    });
    const markAllSpy = vi
      .spyOn(notificationsService, "markAllRead")
      .mockResolvedValue({ unread_count: 0 });

    render(<NotificationBell />);

    await waitFor(() => {
      expect(screen.getByTestId("notification-unread-badge")).toHaveTextContent("2");
    });

    fireEvent.click(screen.getByTestId("notification-bell-btn"));
    expect(await screen.findByText("New item: Catalog Price Watch")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Mark all read/i }));
    await waitFor(() => {
      expect(markAllSpy).toHaveBeenCalledTimes(1);
    });
  });

  it("renders MonitoringDashboard with active monitors and attention banner", async () => {
    const attnMonitor: MonitorRecord = {
      ...SAMPLE_MONITOR,
      id: "mon_attn",
      name: "Paused Price Watch",
      enabled: false,
      lifecycle_status: "requires_attention",
      attention_reason: "Paused after 3 consecutive failures.",
    };
    vi.spyOn(monitorsService, "list").mockResolvedValue({
      items: [SAMPLE_MONITOR, attnMonitor],
      total: 2,
    });
    vi.spyOn(workflowsService, "list").mockResolvedValue({ items: [], total: 0 });
    vi.spyOn(notificationsService, "list").mockResolvedValue({
      items: [],
      total: 0,
      unread_count: 0,
    });

    render(<MonitoringDashboard />);

    await waitFor(() => {
      expect(screen.getByTestId("monitor-row-mon_01")).toBeInTheDocument();
    });
    expect(
      screen.getByRole("heading", { name: "Attention Required" })
    ).toBeInTheDocument();
    expect(screen.getByText("Paused after 3 consecutive failures.")).toBeInTheDocument();
  });

  it("renders AnalyticsDashboard metrics and empty-chart fallbacks cleanly", async () => {
    const emptyAnalytics: AnalyticsDashboardResponse = {
      time_range: "30d",
      summary: {
        total_executions: 4,
        manual_executions: 1,
        scheduled_executions: 3,
        successful_executions: 3,
        failed_executions: 1,
        partial_executions: 0,
        cancelled_executions: 0,
        execution_success_rate: 75.0,
        average_duration_ms: 1450,
        recovery_attempts: 2,
        successful_recoveries: 1,
        recovery_success_rate: 50.0,
        active_monitors: 1,
        total_monitors: 1,
        discoveries_count: 2,
        notifications_count: 2,
        ai_invocations: 1,
        total_input_tokens: 900,
        total_output_tokens: 300,
        estimated_cost_usd: 0.0012,
      },
      execution_activity: [],
      outcome_distribution: [],
      recovery_performance: [],
      discovery_trends: [],
      workflow_performance: [],
    };
    vi.spyOn(analyticsService, "getDashboard").mockResolvedValue(emptyAnalytics);
    vi.spyOn(workflowsService, "list").mockResolvedValue({ items: [], total: 0 });
    vi.spyOn(monitorsService, "list").mockResolvedValue({ items: [], total: 0 });

    render(<AnalyticsDashboard />);

    await waitFor(() => {
      expect(screen.getByTestId("analytics-dashboard")).toBeInTheDocument();
    });
    expect(screen.getByText("75%")).toBeInTheDocument();
    expect(screen.getByText("50%")).toBeInTheDocument();
    expect(screen.getByText(/1,200 tok/i)).toBeInTheDocument();
    expect(screen.getByText(/No execution records match/i)).toBeInTheDocument();
  });

  it("renders AgentExecutionCanvas in monitoring mode with 6 simplified lifecycle stages", () => {
    const monEvents: ExecutionEvent[] = [
      {
        id: "m1",
        run_id: "exec_m1",
        sequence_number: 1,
        event_type: "monitor.dispatched",
        timestamp: "2026-12-14T12:00:00Z",
        node_id: "monitor_trigger",
        status: "succeeded",
        message: "Dispatched monitor",
        metadata: {},
      },
      {
        id: "m2",
        run_id: "exec_m1",
        sequence_number: 2,
        event_type: "execution.completed",
        timestamp: "2026-12-14T12:00:04Z",
        node_id: "summary_report",
        status: "succeeded",
        message: "Completed",
        metadata: {},
      },
    ];

    render(
      <AgentExecutionCanvas
        title="Autonomous Monitoring & Reporting Pipeline"
        pipelineMode="monitoring"
        nodeSpecs={MONITORING_PIPELINE_NODES}
        events={monEvents}
      />
    );

    expect(screen.getByTestId("canvas-node-stage_mon_trigger")).toHaveTextContent("Trigger");
    expect(screen.getByTestId("canvas-node-stage_mon_execute")).toHaveTextContent("Execute");
    expect(screen.getByTestId("canvas-node-stage_mon_compare")).toHaveTextContent("Compare");
    expect(screen.getByTestId("canvas-node-stage_mon_report")).toHaveTextContent("Report");
    expect(screen.getByTestId("canvas-node-stage_mon_notify")).toHaveTextContent("Notify");
    expect(screen.getByTestId("canvas-node-stage_mon_complete")).toHaveTextContent("Complete");
  });
});
