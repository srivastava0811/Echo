"use client";

import { useCallback, useMemo, useState } from "react";
import { useRefreshLoop } from "@/hooks/use-refresh-loop";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  ArrowRight,
  Clock,
  ExternalLink,
  Pause,
  Pencil,
  Play,
  Plus,
  RefreshCw,
  Search,
  Sparkles,
  Trash2,
} from "lucide-react";
import { MonitorConfigDialog } from "@/components/monitoring/monitor-config-dialog";
import { MonitorStatusBadge } from "@/components/monitoring/monitor-status";
import { ErrorState } from "@/components/shared/error-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";
import { monitorsService } from "@/services/monitors-service";
import { notificationsService } from "@/services/notifications-service";
import { workflowsService } from "@/services/workflows-service";
import type { MonitorRecord, NotificationRecord } from "@/types/phase4";
import type { WorkflowRecord } from "@/types/workflow";
import { formatTimestamp } from "@/utils/format";

export function MonitoringDashboard() {
  const router = useRouter();
  const { notify } = useToast();
  const [monitors, setMonitors] = useState<MonitorRecord[]>([]);
  const [workflows, setWorkflows] = useState<WorkflowRecord[]>([]);
  const [discoveries, setDiscoveries] = useState<NotificationRecord[]>([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshError, setRefreshError] = useState<string | null>(null);
  const [configOpen, setConfigOpen] = useState(false);
  const [editingMonitor, setEditingMonitor] = useState<MonitorRecord | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const loadData = useCallback(async (isCurrent: () => boolean, background: boolean) => {
    if (!background) setLoading(true);
    try {
      const [monRes, wfListRes, ntfRes] = await Promise.all([
        monitorsService.list(),
        workflowsService.list(),
        notificationsService.list({ limit: 30 }),
      ]);
      const discoveryTypes = new Set([
        "new_information_discovered",
        "tracked_value_changed",
        "threshold_condition_satisfied",
      ]);

      const approvedIds = wfListRes.items
        .filter((w) => w.status === "approved")
        .map((w) => w.id);
      const fullWorkflows = await Promise.all(
        approvedIds.map((id) => workflowsService.getById(id).catch(() => null))
      );
      if (!isCurrent()) return;
      setMonitors(monRes.items);
      setDiscoveries(ntfRes.items.filter((n) => discoveryTypes.has(n.notification_type)).slice(0, 5));
      setWorkflows(fullWorkflows.filter((w): w is WorkflowRecord => w !== null));
      setError(null);
      setRefreshError(null);
    } catch (err) {
      if (!isCurrent()) return;
      const message = err instanceof Error ? err.message : "Failed to load monitoring dashboard.";
      if (background) setRefreshError(message);
      else setError(message);
    } finally {
      if (isCurrent()) setLoading(false);
    }
  }, []);

  const refresh = useRefreshLoop(loadData, configOpen || busyId !== null);

  const filtered = useMemo(() => {
    return monitors.filter((m) => {
      if (statusFilter !== "all" && m.lifecycle_status !== statusFilter) return false;
      if (!search.trim()) return true;
      const q = search.trim().toLowerCase();
      return (
        m.name.toLowerCase().includes(q) ||
        m.workflow_name.toLowerCase().includes(q) ||
        m.authorized_origins.some((o) => o.toLowerCase().includes(q))
      );
    });
  }, [monitors, search, statusFilter]);

  const activeCount = monitors.filter(
    (m) => m.enabled && m.lifecycle_status === "active"
  ).length;
  const attentionMonitors = monitors.filter(
    (m) =>
      m.lifecycle_status === "requires_attention" ||
      m.lifecycle_status === "requires_review"
  );
  const nextUpcoming = monitors
    .filter((m) => m.enabled && m.next_run_at)
    .sort((a, b) => (a.next_run_at || "").localeCompare(b.next_run_at || ""))[0];

  async function handlePauseResume(mon: MonitorRecord) {
    setBusyId(mon.id);
    try {
      const updated =
        mon.lifecycle_status === "active"
          ? await monitorsService.pause(mon.id)
          : await monitorsService.resume(mon.id);
      setMonitors((prev) => prev.map((m) => (m.id === mon.id ? updated : m)));
      notify({
        title: updated.lifecycle_status === "active" ? "Monitor resumed" : "Monitor paused",
        tone: "info",
      });
    } catch (err) {
      notify({
        title: err instanceof Error ? err.message : "Could not update monitor state",
        tone: "error",
      });
    } finally {
      setBusyId(null);
    }
  }

  async function handleRunNow(mon: MonitorRecord) {
    setBusyId(mon.id);
    try {
      const exec = await monitorsService.runNow(mon.id);
      notify({ title: "Monitor run dispatched", tone: "success" });
      router.push(`/executions/${encodeURIComponent(exec.execution_id)}`);
    } catch (err) {
      notify({
        title: err instanceof Error ? err.message : "Could not dispatch monitor run",
        tone: "error",
      });
    } finally {
      setBusyId(null);
    }
  }

  async function handleDelete(mon: MonitorRecord) {
    setBusyId(mon.id);
    try {
      await monitorsService.remove(mon.id);
      setMonitors((prev) => prev.filter((m) => m.id !== mon.id));
      notify({ title: "Monitor deleted (execution history preserved)", tone: "info" });
    } catch (err) {
      notify({
        title: err instanceof Error ? err.message : "Failed to delete monitor",
        tone: "error",
      });
    } finally {
      setBusyId(null);
    }
  }

  if (loading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-20 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (error) {
    return <ErrorState title="Monitoring unavailable" message={error} onRetry={() => void refresh()} />;
  }

  return (
    <div className="space-y-6" data-testid="monitoring-dashboard">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-border pb-5">
        <div>
          <h1 className="text-[28px] font-semibold leading-9 tracking-[-0.02em] text-ink-primary">
            Monitoring
          </h1>
          <p className="mt-1 text-[14px] text-ink-secondary">
            Autonomous scheduled checks, historical change detection, and alert rules. Updates automatically every 5 seconds.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => void refresh()}>
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Refresh</span>
          </Button>
          <Button
            size="sm"
            onClick={() => {
              setEditingMonitor(null);
              setConfigOpen(true);
            }}
            data-testid="create-monitor-btn"
          >
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Enable Monitoring</span>
          </Button>
        </div>
      </div>

      {/* Compact Workspace Summary */}
      {refreshError ? <p role="status" className="text-[13px] text-status-warning">Updates interrupted: {refreshError} Showing the last loaded data; retrying automatically.</p> : null}
      <div className="grid divide-y divide-border overflow-hidden rounded-panel border border-border bg-surface sm:grid-cols-2 sm:divide-x sm:divide-y-0 lg:grid-cols-4">
        <div className="px-5 py-3.5">
          <span className="block text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
            Active Monitors
          </span>
          <span className="mt-1 block text-[22px] font-semibold tabular-nums text-ink-primary">
            {activeCount}
          </span>
        </div>
        <div className="px-5 py-3.5">
          <span className="block text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
            Next Scheduled Run
          </span>
          <span className="mt-1 block truncate text-[14px] font-medium text-ink-primary tabular-nums">
            {nextUpcoming?.next_run_at ? formatTimestamp(nextUpcoming.next_run_at) : "None scheduled"}
          </span>
        </div>
        <div className="px-5 py-3.5">
          <span className="block text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
            Recent Discoveries
          </span>
          <span className="mt-1 block text-[22px] font-semibold tabular-nums text-ink-primary">
            {discoveries.length}
          </span>
        </div>
        <div className="px-5 py-3.5">
          <span className="block text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
            Attention Required
          </span>
          <span
            className={`mt-1 block text-[22px] font-semibold tabular-nums ${
              attentionMonitors.length > 0 ? "text-status-warning" : "text-ink-primary"
            }`}
          >
            {attentionMonitors.length}
          </span>
        </div>
      </div>

      {/* Attention Required */}
      {attentionMonitors.length > 0 ? (
        <section aria-label="Monitors requiring attention" className="space-y-2.5">
          <h2 className="text-[15px] font-semibold text-ink-primary">Attention Required</h2>
          <div className="space-y-2">
            {attentionMonitors.map((mon) => (
              <div
                key={mon.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-panel border border-[var(--status-warning-border)] bg-[var(--status-warning-bg)] px-4 py-3 text-[13px]"
              >
                <div className="flex items-start gap-2.5">
                  <AlertTriangle
                    className="mt-0.5 h-4 w-4 shrink-0 text-status-warning"
                    aria-hidden="true"
                  />
                  <div>
                    <p className="font-semibold text-ink-primary">{mon.name}</p>
                    <p className="text-ink-secondary">
                      {mon.attention_reason || "Review workflow or execution failures before resuming."}
                    </p>
                  </div>
                </div>
                <Button size="sm" variant="outline" asChild>
                  <Link href={`/monitoring/${encodeURIComponent(mon.id)}`}>Inspect &amp; Resolve</Link>
                </Button>
              </div>
            ))}
          </div>
        </section>
      ) : null}

      {/* Monitor List */}
      <section aria-label="Monitors list" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="relative w-full max-w-xs">
            <Search
              className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-ink-muted"
              aria-hidden="true"
            />
            <Input
              placeholder="Search monitors or websites..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-9"
            />
          </div>

          <select
            aria-label="Filter monitors by status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="h-9 rounded-button border border-border bg-surface px-3 text-[13px] text-ink-primary"
          >
            <option value="all">All statuses ({monitors.length})</option>
            <option value="active">Active</option>
            <option value="paused">Paused</option>
            <option value="requires_attention">Requires attention</option>
            <option value="requires_review">Review required</option>
            <option value="completed">Completed</option>
          </select>
        </div>

        {filtered.length === 0 ? (
          <div className="flex flex-col items-center justify-center rounded-panel border border-dashed border-border bg-surface p-10 text-center">
            <Clock className="h-8 w-8 text-ink-muted" aria-hidden="true" />
            <p className="mt-3 text-[15px] font-semibold text-ink-primary">
              {monitors.length === 0 ? "No monitors configured yet" : "No matching monitors"}
            </p>
            <p className="mt-1 max-w-md text-[13px] text-ink-secondary">
              Turn any approved workflow into an autonomous monitor to track announcements, prices, or page updates automatically.
            </p>
            <Button
              size="sm"
              className="mt-4"
              onClick={() => {
                setEditingMonitor(null);
                setConfigOpen(true);
              }}
            >
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Enable Monitoring</span>
            </Button>
          </div>
        ) : (
          <div className="divide-y divide-border overflow-hidden rounded-panel border border-border bg-surface">
            {filtered.map((mon) => (
              <div
                key={mon.id}
                data-testid={`monitor-row-${mon.id}`}
                className="flex flex-col justify-between gap-3 px-5 py-4 lg:flex-row lg:items-center"
              >
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Link
                      href={`/monitoring/${encodeURIComponent(mon.id)}`}
                      className="text-[15px] font-semibold text-ink-primary hover:text-accent-text hover:underline"
                    >
                      {mon.name}
                    </Link>
                    <MonitorStatusBadge
                      lifecycle={mon.lifecycle_status}
                      activity={mon.activity_status}
                    />
                    {mon.total_discoveries > 0 ? (
                      <Badge variant="info">{mon.total_discoveries} discoveries</Badge>
                    ) : null}
                  </div>
                  <p className="text-[12.5px] text-ink-secondary">
                    Workflow: <span className="font-medium text-ink-primary">{mon.workflow_name}</span> ·{" "}
                    <span className="font-mono">{mon.authorized_origins.join(", ")}</span>
                  </p>
                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[12px] text-ink-muted tabular-nums">
                    <span>{mon.schedule_summary}</span>
                    <span>
                      Last:{" "}
                      {mon.last_execution_at
                        ? `${formatTimestamp(mon.last_execution_at)} (${mon.last_execution_status})`
                        : "Never"}
                    </span>
                    <span>
                      Next: {mon.next_run_at ? formatTimestamp(mon.next_run_at) : "—"}
                    </span>
                  </div>
                </div>

                <div className="flex shrink-0 flex-wrap items-center gap-1.5">
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={busyId === mon.id || mon.lifecycle_status === "requires_review"}
                    onClick={() => void handleRunNow(mon)}
                  >
                    <Play className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Run now</span>
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    disabled={busyId === mon.id}
                    onClick={() => void handlePauseResume(mon)}
                  >
                    {mon.lifecycle_status === "active" ? (
                      <>
                        <Pause className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>Pause</span>
                      </>
                    ) : (
                      <>
                        <Play className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>Resume</span>
                      </>
                    )}
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    aria-label={`Edit ${mon.name}`}
                    onClick={() => {
                      setEditingMonitor(mon);
                      setConfigOpen(true);
                    }}
                  >
                    <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                  </Button>
                  <Button size="sm" variant="ghost" asChild>
                    <Link href={`/monitoring/${encodeURIComponent(mon.id)}`}>
                      <span>Details</span>
                      <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                    </Link>
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    aria-label={`Delete ${mon.name}`}
                    disabled={busyId === mon.id}
                    onClick={() => void handleDelete(mon)}
                  >
                    <Trash2 className="h-3.5 w-3.5 text-status-error" aria-hidden="true" />
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Recent Discoveries */}
      <section aria-label="Recent discoveries" className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-[15px] font-semibold text-ink-primary">Recent Discoveries</h2>
          <Link href="/notifications" className="text-[12.5px] text-accent-text hover:underline">
            View notification center
          </Link>
        </div>

        {discoveries.length === 0 ? (
          <div className="rounded-panel border border-border bg-surface p-5 text-[13px] text-ink-secondary">
            No discoveries recorded yet. New items, price crossings, and monitored changes will appear here.
          </div>
        ) : (
          <ul className="divide-y divide-border overflow-hidden rounded-panel border border-border bg-surface">
            {discoveries.map((d) => (
              <li
                key={d.id}
                className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-[13px]"
              >
                <div className="flex items-start gap-2.5">
                  <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-accent-text" aria-hidden="true" />
                  <div>
                    <p className="font-semibold text-ink-primary">{d.title}</p>
                    <p className="text-ink-secondary">{d.description}</p>
                  </div>
                </div>
                <div className="flex items-center gap-3 text-[12px]">
                  <span className="text-ink-muted tabular-nums">{formatTimestamp(d.created_at)}</span>
                  <Link
                    href={d.destination_path}
                    className="inline-flex items-center gap-1 font-medium text-accent-text hover:underline"
                  >
                    <span>Results</span>
                    <ExternalLink className="h-3 w-3" aria-hidden="true" />
                  </Link>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <MonitorConfigDialog
        open={configOpen}
        workflows={workflows}
        existingMonitor={editingMonitor}
        onClose={() => setConfigOpen(false)}
        onSaved={() => void refresh()}
      />
    </div>
  );
}
