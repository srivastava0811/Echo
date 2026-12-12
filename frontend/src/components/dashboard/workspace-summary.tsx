import { Skeleton } from "@/components/ui/skeleton";
import type { BackendHealth } from "@/types/api";
import type { ExecutionSummaryItem } from "@/types/execution";
import type { RecordingSummary } from "@/types/recording";
import type { WorkflowSummary } from "@/types/workflow";

export function WorkspaceSummary({
  recordings,
  total,
  recordingsLoading,
  workflows,
  workflowsLoading,
  executions,
  executionsLoading,
  health,
  healthLoading,
}: {
  recordings: RecordingSummary[];
  total: number;
  recordingsLoading: boolean;
  workflows: WorkflowSummary[];
  workflowsLoading: boolean;
  executions: ExecutionSummaryItem[];
  executionsLoading: boolean;
  health: BackendHealth | null;
  healthLoading: boolean;
}) {
  const totalEvents = recordings.reduce((acc, rec) => acc + rec.event_count, 0);
  const approvedCount = workflows.filter((w) => w.status === "approved").length;
  const completedExecs = executions.filter(
    (e) => e.status === "completed" || e.status === "succeeded"
  ).length;
  const isConnected = health?.status === "ok";

  return (
    <section
      aria-label="Workspace summary"
      className="grid divide-y divide-border overflow-hidden rounded-panel border border-border bg-surface sm:grid-cols-2 sm:divide-x sm:divide-y-0 lg:grid-cols-4"
    >
      <div className="px-5 py-4">
        <p className="text-[12px] font-medium text-ink-secondary">Demonstrations</p>
        <div className="mt-1.5 text-[22px] font-semibold leading-7 tabular-nums text-ink-primary">
          {recordingsLoading ? <Skeleton className="h-7 w-12" /> : total}
        </div>
        <p className="mt-1 text-[12px] text-ink-muted">
          {totalEvents} recorded action{totalEvents === 1 ? "" : "s"}
        </p>
      </div>

      <div className="px-5 py-4">
        <p className="text-[12px] font-medium text-ink-secondary">Automations</p>
        <div className="mt-1.5 text-[22px] font-semibold leading-7 tabular-nums text-ink-primary">
          {workflowsLoading ? <Skeleton className="h-7 w-12" /> : workflows.length}
        </div>
        <p className="mt-1 text-[12px] text-ink-muted">
          {approvedCount} ready to run
        </p>
      </div>

      <div className="px-5 py-4">
        <p className="text-[12px] font-medium text-ink-secondary">Executions</p>
        <div className="mt-1.5 text-[22px] font-semibold leading-7 tabular-nums text-ink-primary">
          {executionsLoading ? <Skeleton className="h-7 w-12" /> : executions.length}
        </div>
        <p className="mt-1 text-[12px] tabular-nums text-ink-muted">
          {executions.length > 0
            ? `${completedExecs} of ${executions.length} completed`
            : "No runs executed yet"}
        </p>
      </div>

      <div className="px-5 py-4">
        <p className="text-[12px] font-medium text-ink-secondary">Studio Runtime</p>
        <div className="mt-1.5 flex items-center gap-2 text-[14px] font-semibold leading-7">
          {healthLoading ? (
            <Skeleton className="h-6 w-28" />
          ) : isConnected ? (
            <span className="text-status-success">Connected</span>
          ) : (
            <span className="text-status-error">Offline</span>
          )}
        </div>
        <p className="mt-1 truncate text-[12px] text-ink-muted">
          {health
            ? `${health.ai_configured ? "AI & Browser ready" : "AI key required"}`
            : "Local backend offline"}
        </p>
      </div>
    </section>
  );
}
