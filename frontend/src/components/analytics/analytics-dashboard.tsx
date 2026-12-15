"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { RefreshCw } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ErrorState } from "@/components/shared/error-state";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { analyticsService } from "@/services/analytics-service";
import { monitorsService } from "@/services/monitors-service";
import { workflowsService } from "@/services/workflows-service";
import type {
  AnalyticsDashboardResponse,
  AnalyticsTimeRange,
  MonitorRecord,
} from "@/types/phase4";
import type { WorkflowSummary } from "@/types/workflow";
import { formatDurationMs } from "@/utils/format";

const STATUS_COLORS: Record<string, string> = {
  completed: "#34D399",
  succeeded: "#34D399",
  failed: "#F87171",
  cancelled: "#85858F",
  outcome_uncertain: "#FBBF24",
  awaiting_approval: "#8B5CF6",
  running: "#60A5FA",
};

export function AnalyticsDashboard() {
  const [range, setRange] = useState<AnalyticsTimeRange>("30d");
  const [workflowId, setWorkflowId] = useState<string>("");
  const [monitorId, setMonitorId] = useState<string>("");
  const [triggerType, setTriggerType] = useState<string>("");
  const [data, setData] = useState<AnalyticsDashboardResponse | null>(null);
  const [workflows, setWorkflows] = useState<WorkflowSummary[]>([]);
  const [monitors, setMonitors] = useState<MonitorRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [dash, wfRes, monRes] = await Promise.all([
        analyticsService.getDashboard({
          range,
          workflow_id: workflowId || undefined,
          monitor_id: monitorId || undefined,
          trigger_type: triggerType || undefined,
        }),
        workflowsService.list().catch(() => ({ items: [], total: 0 })),
        monitorsService.list().catch(() => ({ items: [], total: 0 })),
      ]);
      setData(dash);
      setWorkflows(wfRes.items);
      setMonitors(monRes.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load analytics.");
    } finally {
      setLoading(false);
    }
  }, [monitorId, range, triggerType, workflowId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  if (loading && !data) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-24 w-full" />
        <Skeleton className="h-72 w-full" />
      </div>
    );
  }

  if (error || !data) {
    return (
      <ErrorState
        title="Analytics unavailable"
        message={error || "Failed to aggregate operational metrics."}
        onRetry={() => void loadData()}
      />
    );
  }

  const s = data.summary;

  return (
    <div className="space-y-6" data-testid="analytics-dashboard">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-border pb-5">
        <div>
          <h1 className="text-[28px] font-semibold leading-9 tracking-[-0.02em] text-ink-primary">
            Analytics
          </h1>
          <p className="mt-1 text-[14px] text-ink-secondary">
            Execution reliability, self-healing performance, discoveries, and AI usage from persisted records.
          </p>
        </div>

        <Button variant="outline" size="sm" onClick={() => void loadData()}>
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Refresh</span>
        </Button>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3">
        <div className="inline-flex rounded-button border border-border bg-elevated p-0.5">
          {(["24h", "7d", "30d", "all"] as const).map((r) => (
            <button
              key={r}
              type="button"
              onClick={() => setRange(r)}
              className={`rounded-[6px] px-3 py-1 text-[12.5px] font-medium transition-surface ${
                range === r
                  ? "bg-surface text-ink-primary shadow-sm"
                  : "text-ink-secondary hover:text-ink-primary"
              }`}
            >
              {r === "all" ? "All time" : r === "24h" ? "Last 24h" : r === "7d" ? "Last 7d" : "Last 30d"}
            </button>
          ))}
        </div>

        <select
          aria-label="Filter analytics by workflow"
          value={workflowId}
          onChange={(e) => setWorkflowId(e.target.value)}
          className="h-9 rounded-button border border-border bg-surface px-3 text-[12.5px] text-ink-primary"
        >
          <option value="">All workflows</option>
          {workflows.map((w) => (
            <option key={w.id} value={w.id}>
              {w.name}
            </option>
          ))}
        </select>

        <select
          aria-label="Filter analytics by monitor"
          value={monitorId}
          onChange={(e) => setMonitorId(e.target.value)}
          className="h-9 rounded-button border border-border bg-surface px-3 text-[12.5px] text-ink-primary"
        >
          <option value="">All monitors</option>
          {monitors.map((m) => (
            <option key={m.id} value={m.id}>
              {m.name}
            </option>
          ))}
        </select>

        <select
          aria-label="Filter analytics by trigger type"
          value={triggerType}
          onChange={(e) => setTriggerType(e.target.value)}
          className="h-9 rounded-button border border-border bg-surface px-3 text-[12.5px] text-ink-primary"
        >
          <option value="">All triggers</option>
          <option value="manual">Manual runs</option>
          <option value="scheduled">Scheduled runs</option>
        </select>
      </div>

      {/* KPI Strip */}
      <div className="grid divide-y divide-border overflow-hidden rounded-panel border border-border bg-surface sm:grid-cols-2 sm:divide-x sm:divide-y-0 lg:grid-cols-5">
        <div className="px-4 py-3.5">
          <span className="block text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
            Executions
          </span>
          <span className="mt-1 block text-[22px] font-semibold tabular-nums text-ink-primary">
            {s.total_executions}
          </span>
          <span className="text-[11.5px] text-ink-secondary tabular-nums">
            {s.manual_executions} manual · {s.scheduled_executions} scheduled
          </span>
        </div>

        <div className="px-4 py-3.5">
          <span className="block text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
            Execution Success Rate
          </span>
          <span className="mt-1 block text-[22px] font-semibold tabular-nums text-ink-primary">
            {s.execution_success_rate !== null ? `${s.execution_success_rate}%` : "—"}
          </span>
          <span className="text-[11.5px] text-ink-secondary tabular-nums">
            {s.average_duration_ms !== null
              ? `Avg ${formatDurationMs(s.average_duration_ms)}`
              : "No completed runs"}
          </span>
        </div>

        <div className="px-4 py-3.5">
          <span className="block text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
            Recovery Success Rate
          </span>
          <span className="mt-1 block text-[22px] font-semibold tabular-nums text-ink-primary">
            {s.recovery_success_rate !== null ? `${s.recovery_success_rate}%` : "—"}
          </span>
          <span className="text-[11.5px] text-ink-secondary tabular-nums">
            {s.successful_recoveries} / {s.recovery_attempts} attempt(s)
          </span>
        </div>

        <div className="px-4 py-3.5">
          <span className="block text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
            Active Monitors &amp; Alerts
          </span>
          <span className="mt-1 block text-[22px] font-semibold tabular-nums text-ink-primary">
            {s.active_monitors} / {s.total_monitors}
          </span>
          <span className="text-[11.5px] text-ink-secondary tabular-nums">
            {s.discoveries_count} discoveries · {s.notifications_count} alerts
          </span>
        </div>

        <div className="px-4 py-3.5">
          <span className="block text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
            AI Calls &amp; Est. Cost
          </span>
          <span className="mt-1 block text-[22px] font-semibold tabular-nums text-ink-primary">
            {s.ai_invocations}
          </span>
          <span className="text-[11.5px] text-ink-secondary tabular-nums">
            {(s.total_input_tokens + s.total_output_tokens).toLocaleString()} tok · est. $
            {s.estimated_cost_usd.toFixed(4)}
          </span>
        </div>
      </div>

      {/* Charts */}
      <div className="grid gap-5 lg:grid-cols-2">
        {/* Execution Activity */}
        <section className="rounded-panel border border-border bg-surface p-5">
          <h2 className="text-[15px] font-semibold text-ink-primary">Execution Activity</h2>
          <p className="mt-0.5 text-[12px] text-ink-secondary">
            Succeeded vs. failed executions over time
          </p>
          {data.execution_activity.length === 0 ? (
            <p className="py-12 text-center text-[13px] text-ink-muted">
              No execution records match the selected filters.
            </p>
          ) : (
            <div className="mt-4 h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.execution_activity}>
                  <CartesianGrid stroke="var(--border-subtle)" strokeDasharray="3 3" />
                  <XAxis dataKey="bucket" stroke="var(--text-muted)" fontSize={11} />
                  <YAxis allowDecimals={false} stroke="var(--text-muted)" fontSize={11} />
                  <RechartsTooltip
                    contentStyle={{
                      backgroundColor: "var(--bg-surface)",
                      borderColor: "var(--border-primary)",
                      fontSize: "12px",
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                  <Bar dataKey="succeeded" name="Succeeded" fill="#34D399" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="failed" name="Failed" fill="#F87171" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>

        {/* Outcome Distribution */}
        <section className="rounded-panel border border-border bg-surface p-5">
          <h2 className="text-[15px] font-semibold text-ink-primary">Execution Outcomes</h2>
          <p className="mt-0.5 text-[12px] text-ink-secondary">
            Actual status distribution across runs
          </p>
          {data.outcome_distribution.length === 0 ? (
            <p className="py-12 text-center text-[13px] text-ink-muted">
              No outcome data available yet.
            </p>
          ) : (
            <div className="mt-4 h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={data.outcome_distribution}
                    dataKey="count"
                    nameKey="status"
                    cx="50%"
                    cy="50%"
                    innerRadius={48}
                    outerRadius={80}
                    paddingAngle={2}
                  >
                    {data.outcome_distribution.map((entry) => (
                      <Cell
                        key={entry.status}
                        fill={STATUS_COLORS[entry.status] || "#8B5CF6"}
                      />
                    ))}
                  </Pie>
                  <RechartsTooltip
                    contentStyle={{
                      backgroundColor: "var(--bg-surface)",
                      borderColor: "var(--border-primary)",
                      fontSize: "12px",
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>

        {/* Recovery Performance */}
        <section className="rounded-panel border border-border bg-surface p-5">
          <h2 className="text-[15px] font-semibold text-ink-primary">Recovery Performance</h2>
          <p className="mt-0.5 text-[12px] text-ink-secondary">
            Self-healing attempts by recovery tier
          </p>
          {data.recovery_performance.length === 0 ? (
            <p className="py-12 text-center text-[13px] text-ink-muted">
              No recovery attempts recorded in this window.
            </p>
          ) : (
            <div className="mt-4 h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.recovery_performance}>
                  <CartesianGrid stroke="var(--border-subtle)" strokeDasharray="3 3" />
                  <XAxis dataKey="tier" stroke="var(--text-muted)" fontSize={11} />
                  <YAxis allowDecimals={false} stroke="var(--text-muted)" fontSize={11} />
                  <RechartsTooltip
                    contentStyle={{
                      backgroundColor: "var(--bg-surface)",
                      borderColor: "var(--border-primary)",
                      fontSize: "12px",
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                  <Bar dataKey="succeeded" name="Succeeded" fill="#8B5CF6" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="failed" name="Failed" fill="#F87171" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="stopped" name="Stopped Safely" fill="#FBBF24" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>

        {/* Monitoring Discoveries */}
        <section className="rounded-panel border border-border bg-surface p-5">
          <h2 className="text-[15px] font-semibold text-ink-primary">Monitoring Discoveries</h2>
          <p className="mt-0.5 text-[12px] text-ink-secondary">
            New announcements, tracked value changes, and matched conditions
          </p>
          {data.discovery_trends.length === 0 ? (
            <p className="py-12 text-center text-[13px] text-ink-muted">
              No monitoring discoveries recorded in this window.
            </p>
          ) : (
            <div className="mt-4 h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.discovery_trends}>
                  <CartesianGrid stroke="var(--border-subtle)" strokeDasharray="3 3" />
                  <XAxis dataKey="bucket" stroke="var(--text-muted)" fontSize={11} />
                  <YAxis allowDecimals={false} stroke="var(--text-muted)" fontSize={11} />
                  <RechartsTooltip
                    contentStyle={{
                      backgroundColor: "var(--bg-surface)",
                      borderColor: "var(--border-primary)",
                      fontSize: "12px",
                    }}
                  />
                  <Line
                    type="monotone"
                    dataKey="discoveries"
                    name="Discoveries"
                    stroke="#8B5CF6"
                    strokeWidth={2}
                    dot={{ r: 3 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>
      </div>

      {/* Workflow Performance Table */}
      <section className="space-y-3 rounded-panel border border-border bg-surface p-5">
        <h2 className="text-[15px] font-semibold text-ink-primary">Workflow Performance</h2>
        {data.workflow_performance.length === 0 ? (
          <p className="text-[13px] text-ink-muted">No workflow execution history yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[13px]">
              <thead className="border-b border-border text-[11.5px] uppercase tracking-wide text-ink-muted">
                <tr>
                  <th className="py-2 pr-4 font-medium">Workflow</th>
                  <th className="py-2 px-4 font-medium">Executions</th>
                  <th className="py-2 px-4 font-medium">Success Rate</th>
                  <th className="py-2 pl-4 font-medium">Avg Duration</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {data.workflow_performance.map((row) => (
                  <tr key={row.workflow_id}>
                    <td className="py-2.5 pr-4 font-medium">
                      <Link
                        href={`/workflows/${encodeURIComponent(row.workflow_id)}`}
                        className="text-ink-primary hover:text-accent-text hover:underline"
                      >
                        {row.workflow_name}
                      </Link>
                    </td>
                    <td className="py-2.5 px-4 tabular-nums text-ink-secondary">
                      {row.total_executions}
                    </td>
                    <td className="py-2.5 px-4 tabular-nums text-ink-secondary">
                      {row.success_rate !== null ? `${row.success_rate}%` : "—"}
                    </td>
                    <td className="py-2.5 pl-4 tabular-nums text-ink-secondary">
                      {row.average_duration_ms !== null
                        ? formatDurationMs(row.average_duration_ms)
                        : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
