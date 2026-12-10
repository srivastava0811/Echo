"use client";

import Link from "next/link";
import { ArrowRight, ExternalLink, FileVideo2 } from "lucide-react";
import { WorkspaceSummary } from "@/components/dashboard/workspace-summary";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { StatusIndicator } from "@/components/shared/status-indicator";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useHealth } from "@/hooks/use-health";
import { useRecordings } from "@/hooks/use-recordings";
import { FRONTEND_CONFIG } from "@/lib/config";
import { formatDurationMs, formatTimestamp } from "@/utils/format";

export default function OverviewPage() {
  const { health, loading: healthLoading } = useHealth(30000);
  const {
    recordings,
    total,
    loading: recLoading,
    error: recError,
    refresh,
  } = useRecordings();

  const recentRecordings = recordings.slice(0, 5);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Overview"
        description="Inspect captured browser demonstrations, verify schema compliance, and manage local recordings."
        actions={
          <>
            <Button variant="outline" size="default" asChild>
              <a
                href={FRONTEND_CONFIG.demoCatalogUrl}
                target="_blank"
                rel="noopener noreferrer"
              >
                <span>Demo Catalog</span>
                <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
              </a>
            </Button>
            <Button asChild>
              <Link href="/recordings">
                <span>All Recordings</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </Button>
          </>
        }
      />

      <WorkspaceSummary
        recordings={recordings}
        total={total}
        recordingsLoading={recLoading}
        health={health}
        healthLoading={healthLoading}
      />

      <section aria-label="Recent recordings" className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-[16px] font-semibold tracking-[-0.01em] text-ink-primary">
            Recent Recordings
          </h2>
          {total > 0 ? (
            <Link
              href="/recordings"
              className="text-[13px] font-medium text-accent-text transition-surface hover:underline"
            >
              View all ({total})
            </Link>
          ) : null}
        </div>

        {recLoading ? (
          <div className="space-y-2 rounded-panel border border-border bg-surface p-4">
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
            <Skeleton className="h-10 w-full" />
          </div>
        ) : recError ? (
          <ErrorState
            title="Could not load recordings"
            message={recError}
            troubleshooting="Verify that the Echo FastAPI backend is running on 127.0.0.1:8000."
            onRetry={() => void refresh()}
          />
        ) : recentRecordings.length === 0 ? (
          <EmptyState
            icon={FileVideo2}
            title="No recordings captured yet"
            description="Load the Echo Chrome extension from extension/dist, open the local demonstration catalog, and submit your first sanitized recording."
            action={
              <div className="flex flex-wrap items-center justify-center gap-2">
                <Button variant="outline" size="sm" asChild>
                  <Link href="/settings">Extension Setup</Link>
                </Button>
                <Button size="sm" asChild>
                  <a
                    href={FRONTEND_CONFIG.demoCatalogUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    Open Demo Catalog
                  </a>
                </Button>
              </div>
            }
          />
        ) : (
          <div className="overflow-hidden rounded-panel border border-border bg-surface">
            <Table>
              <TableHeader>
                <TableRow className="hover:bg-transparent">
                  <TableHead>Recording</TableHead>
                  <TableHead>Website</TableHead>
                  <TableHead>Events</TableHead>
                  <TableHead>Duration</TableHead>
                  <TableHead>Created</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="text-right">Action</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {recentRecordings.map((rec) => (
                  <TableRow key={rec.id}>
                    <TableCell>
                      <Link
                        href={`/recordings/${encodeURIComponent(rec.id)}`}
                        className="block font-medium text-ink-primary transition-surface hover:text-accent-text"
                      >
                        {rec.name}
                      </Link>
                      <span className="font-mono text-[11px] text-ink-muted">
                        {rec.id}
                      </span>
                    </TableCell>
                    <TableCell className="font-mono text-[12px] text-ink-secondary">
                      {rec.authorized_origin}
                    </TableCell>
                    <TableCell className="font-mono text-[12px] tabular-nums text-ink-primary">
                      {rec.event_count}
                    </TableCell>
                    <TableCell className="font-mono text-[12px] tabular-nums text-ink-secondary">
                      {formatDurationMs(rec.duration_ms)}
                    </TableCell>
                    <TableCell className="text-[12px] tabular-nums text-ink-secondary">
                      {formatTimestamp(rec.created_at)}
                    </TableCell>
                    <TableCell>
                      <StatusIndicator status={rec.status} />
                    </TableCell>
                    <TableCell className="text-right">
                      <Link
                        href={`/recordings/${encodeURIComponent(rec.id)}`}
                        className="inline-flex items-center gap-1 text-[12px] font-medium text-accent-text hover:underline"
                      >
                        <span>Inspect</span>
                        <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                      </Link>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        )}
      </section>

      {total > 0 ? (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-panel border border-border bg-surface px-4 py-3 text-[12px] text-ink-secondary">
          <span>
            Capture new demonstrations on{" "}
            <code className="rounded bg-elevated px-1.5 py-0.5 font-mono text-ink-primary">
              {FRONTEND_CONFIG.demoCatalogUrl}
            </code>{" "}
            using the Echo Recorder extension.
          </span>
          <Link
            href="/settings"
            className="font-medium text-accent-text hover:underline"
          >
            View extension &amp; privacy settings
          </Link>
        </div>
      ) : null}
    </div>
  );
}
