import { Skeleton } from "@/components/ui/skeleton";
import type { BackendHealth } from "@/types/api";
import type { RecordingSummary } from "@/types/recording";
import { formatTimestamp } from "@/utils/format";

export function WorkspaceSummary({
  recordings,
  total,
  recordingsLoading,
  health,
  healthLoading,
}: {
  recordings: RecordingSummary[];
  total: number;
  recordingsLoading: boolean;
  health: BackendHealth | null;
  healthLoading: boolean;
}) {
  const totalEvents = recordings.reduce((acc, rec) => acc + rec.event_count, 0);
  const latest = recordings[0] ?? null;
  const isConnected = health?.status === "ok";

  return (
    <section
      aria-label="Workspace summary"
      className="grid divide-y divide-border overflow-hidden rounded-panel border border-border bg-surface sm:grid-cols-2 sm:divide-x sm:divide-y-0 lg:grid-cols-4"
    >
      <div className="px-5 py-4">
        <p className="text-[12px] font-medium text-ink-secondary">Total Recordings</p>
        <div className="mt-1.5 font-mono text-[22px] font-semibold leading-7 tabular-nums text-ink-primary">
          {recordingsLoading ? <Skeleton className="h-7 w-12" /> : total}
        </div>
        <p className="mt-1 text-[12px] text-ink-muted">Stored in local SQLite</p>
      </div>

      <div className="px-5 py-4">
        <p className="text-[12px] font-medium text-ink-secondary">Captured Events</p>
        <div className="mt-1.5 font-mono text-[22px] font-semibold leading-7 tabular-nums text-ink-primary">
          {recordingsLoading ? <Skeleton className="h-7 w-14" /> : totalEvents}
        </div>
        <p className="mt-1 text-[12px] text-ink-muted">Sanitized interactions</p>
      </div>

      <div className="px-5 py-4">
        <p className="text-[12px] font-medium text-ink-secondary">Latest Recording</p>
        <div className="mt-1.5 truncate text-[14px] font-semibold leading-7 text-ink-primary">
          {recordingsLoading ? (
            <Skeleton className="h-6 w-36" />
          ) : latest ? (
            latest.name
          ) : (
            "None recorded"
          )}
        </div>
        <p className="mt-1 truncate text-[12px] tabular-nums text-ink-muted">
          {latest ? formatTimestamp(latest.created_at) : "Ready to capture"}
        </p>
      </div>

      <div className="px-5 py-4">
        <p className="text-[12px] font-medium text-ink-secondary">Backend Engine</p>
        <div className="mt-1.5 flex items-center gap-2 text-[14px] font-semibold leading-7">
          {healthLoading ? (
            <Skeleton className="h-6 w-28" />
          ) : isConnected ? (
            <span className="text-status-success">Connected</span>
          ) : (
            <span className="text-status-error">Offline</span>
          )}
        </div>
        <p className="mt-1 truncate font-mono text-[12px] text-ink-muted">
          {health
            ? `v${health.version} · ${health.database_status}`
            : "http://127.0.0.1:8000"}
        </p>
      </div>
    </section>
  );
}
