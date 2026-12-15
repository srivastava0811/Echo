"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, ChevronDown, Clock, ExternalLink, GitCompare, XCircle } from "lucide-react";
import { ComparisonResultPanel } from "@/components/results/comparison-result";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { executionsService } from "@/services/executions-service";
import type { ExecutionSummaryItem } from "@/types/execution";
import type { SnapshotComparisonResult } from "@/types/phase3";
import { formatDurationMs, formatTimestamp } from "@/utils/format";

export function MonitorHistoryEntry({ item }: { item: ExecutionSummaryItem }) {
  const [expanded, setExpanded] = useState(false);
  const [comparison, setComparison] = useState<SnapshotComparisonResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const summary = item.change_summary;
  const changed = summary?.state === "changed";
  const total = summary ? summary.added + summary.modified + summary.removed : 0;
  const panelId = `changes-${item.execution_id}`;

  useEffect(() => {
    if (!expanded || comparison) return;
    let current = true;
    setLoading(true);
    setError(null);
    executionsService.getComparison(item.execution_id).then(value => {
      if (!current) return;
      setComparison(value);
      setLoading(false);
    }).catch(err => {
      if (!current) return;
      setError(err instanceof Error ? err.message : "Unable to load changes.");
      setLoading(false);
    });
    return () => { current = false; };
  }, [expanded, comparison, item.execution_id, attempt]);

  return (
    <div data-testid={`monitor-history-${item.execution_id}`} className={changed ? "border-l-2 border-l-accent" : "border-l-2 border-l-transparent"}>
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 text-[13px]">
        <div className="flex min-w-0 flex-wrap items-center gap-2.5">
          {item.status === "running" || item.status === "queued" || item.status === "awaiting_approval" ? (
            <Clock className="h-4 w-4 text-ink-muted" aria-hidden="true" />
          ) : item.status === "completed" || item.status === "succeeded" ? (
            <CheckCircle2 className="h-4 w-4 text-status-success" aria-hidden="true" />
          ) : <XCircle className="h-4 w-4 text-status-error" aria-hidden="true" />}
          <span className="font-medium text-ink-primary tabular-nums">{formatTimestamp(item.started_at)}</span>
          <Badge variant="secondary">{item.trigger_type === "manual" ? "Run now" : "Scheduled"}</Badge>
          <Badge variant="secondary">{item.status}</Badge>
          {changed ? (
            <button type="button" aria-expanded={expanded} aria-controls={panelId} onClick={() => setExpanded(value => !value)}
              className="rounded focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent">
              <Badge variant="info"><GitCompare className="h-3 w-3" aria-hidden="true" />
                {total} {total === 1 ? "change" : "changes"}
                <ChevronDown className={`h-3 w-3 transition-transform ${expanded ? "rotate-180" : ""}`} aria-hidden="true" />
              </Badge>
            </button>
          ) : summary ? <Badge variant="secondary">{summary.state === "unchanged" ? "No changes" : summary.state === "baseline" ? "Baseline" : "Comparison unavailable"}</Badge> : null}
        </div>
        <div className="flex items-center gap-3 text-[12px] text-ink-muted tabular-nums">
          <span>{formatDurationMs(item.duration_ms)}</span>
          <Link href={`/executions/${encodeURIComponent(item.execution_id)}`} className="inline-flex items-center gap-1 font-medium text-accent-text hover:underline">
            <span>View report</span><ExternalLink className="h-3 w-3" aria-hidden="true" />
          </Link>
        </div>
      </div>
      {changed ? <p className="px-4 pb-3 text-[12px] text-ink-secondary">
        {[summary.added ? `${summary.added} added` : "", summary.modified ? `${summary.modified} updated` : "", summary.removed ? `${summary.removed} removed` : ""].filter(Boolean).join(" · ")}
      </p> : null}
      {expanded ? (
        <div id={panelId} className="border-t border-border p-4" aria-label="Run changes">
          {loading ? <p role="status" className="text-[13px] text-ink-secondary">Loading changes…</p> : null}
          {error ? <div role="alert" className="space-y-2 text-[13px] text-status-error"><p>{error}</p><Button size="sm" variant="outline" onClick={() => setAttempt(value => value + 1)}>Retry changes</Button></div> : null}
          {comparison?.compatible ? <ComparisonResultPanel comparison={comparison} /> : comparison ? (
            <p className="text-[13px] text-ink-secondary">{comparison.reason || "The previous snapshot is no longer available for comparison."}</p>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
