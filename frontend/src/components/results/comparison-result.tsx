"use client";

import Link from "next/link";
import { ArrowRight, GitCompare, Minus, Plus, RefreshCw } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { SnapshotComparisonResult } from "@/types/phase3";

export function ComparisonResultPanel({
  comparison,
}: {
  comparison: SnapshotComparisonResult | null;
}) {
  if (!comparison) return null;

  const totalDiffs =
    comparison.added.length + comparison.modified.length + comparison.removed.length;

  // Compact single-row bar when there are no differences or no compatible baseline yet
  if (!comparison.compatible || totalDiffs === 0) {
    return (
      <section
        aria-label="Historical comparison"
        data-testid="historical-comparison-panel"
        className="flex flex-wrap items-center justify-between gap-3 rounded-panel border border-border bg-surface px-4 py-3 text-[13px]"
      >
        <div className="flex items-center gap-2.5">
          <GitCompare className="h-4 w-4 shrink-0 text-ink-muted" aria-hidden="true" />
          <span className="font-medium text-ink-primary">Historical Comparison:</span>
          <span className="text-ink-secondary">
            {comparison.compatible
              ? `No changes since the previous run (${comparison.unchanged_count} unchanged).`
              : "Saved as your baseline — future runs with these inputs will highlight changes."}
          </span>
        </div>

        <div className="flex items-center gap-2.5">
          <Badge variant="secondary">
            {comparison.compatible ? "No changes" : "Baseline saved"}
          </Badge>
          {comparison.baseline_execution_id ? (
            <Link
              href={`/executions/${encodeURIComponent(comparison.baseline_execution_id)}`}
              className="text-[12px] font-medium text-accent-text hover:underline"
            >
              View previous run
            </Link>
          ) : null}
        </div>
      </section>
    );
  }

  return (
    <section
      aria-label="Historical comparison"
      data-testid="historical-comparison-panel"
      className="space-y-3 rounded-panel border border-border bg-surface p-5"
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex items-start gap-2.5">
          <GitCompare className="mt-0.5 h-4 w-4 shrink-0 text-accent-text" aria-hidden="true" />
          <div>
            <h2 className="text-[15px] font-semibold text-ink-primary">
              Changes Since Previous Run
            </h2>
            <p className="mt-0.5 text-[13px] text-ink-secondary">
              {comparison.added.length} added · {comparison.modified.length} updated ·{" "}
              {comparison.removed.length} removed · {comparison.unchanged_count} unchanged
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="info">{totalDiffs} change(s)</Badge>
          {comparison.baseline_execution_id ? (
            <Link
              href={`/executions/${encodeURIComponent(comparison.baseline_execution_id)}`}
              className="text-[12px] font-medium text-accent-text hover:underline"
            >
              View previous run
            </Link>
          ) : null}
        </div>
      </div>

      <div className="space-y-2">
        {comparison.added.map((item) => (
          <div
            key={`add-${item.record_key}`}
            className="flex items-start justify-between gap-3 rounded-button border border-[var(--status-success-border)] bg-[var(--status-success-bg)] px-3.5 py-2.5 text-[13px]"
          >
            <div className="flex items-start gap-2">
              <Plus className="mt-0.5 h-4 w-4 shrink-0 text-status-success" aria-hidden="true" />
              <div>
                <span className="font-medium text-ink-primary">{item.record_key}</span>
                {item.current_record?.price ? (
                  <span className="ml-2 text-ink-secondary">
                    ({String(item.current_record.price)})
                  </span>
                ) : null}
              </div>
            </div>
            <Badge variant="success">Added</Badge>
          </div>
        ))}

        {comparison.modified.map((item) => (
          <div
            key={`mod-${item.record_key}`}
            className="space-y-1.5 rounded-button border border-[var(--status-warning-border)] bg-[var(--status-warning-bg)] px-3.5 py-2.5 text-[13px]"
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <RefreshCw
                  className="h-3.5 w-3.5 shrink-0 text-status-warning"
                  aria-hidden="true"
                />
                <span className="font-medium text-ink-primary">{item.record_key}</span>
              </div>
              <Badge variant="warning">Updated</Badge>
            </div>
            <ul className="space-y-1 pl-5 text-[12.5px] text-ink-secondary">
              {item.field_diffs.map((diff) => (
                <li key={diff.field} className="flex flex-wrap items-center gap-1.5">
                  <span className="font-medium capitalize text-ink-primary">
                    {diff.field.replaceAll("_", " ")}:
                  </span>
                  <span className="line-through opacity-75">
                    {String(diff.previous_value ?? "—")}
                  </span>
                  <ArrowRight className="h-3 w-3" aria-hidden="true" />
                  <span className="font-medium text-ink-primary">
                    {String(diff.current_value ?? "—")}
                  </span>
                  {typeof diff.numeric_delta === "number" ? (
                    <span className="font-mono text-[11px] text-ink-muted">
                      ({diff.numeric_delta > 0 ? "+" : ""}
                      {diff.numeric_delta}
                      {typeof diff.percent_change === "number"
                        ? `, ${diff.percent_change > 0 ? "+" : ""}${diff.percent_change}%`
                        : ""}
                      )
                    </span>
                  ) : null}
                </li>
              ))}
            </ul>
          </div>
        ))}

        {comparison.removed.map((item) => (
          <div
            key={`rem-${item.record_key}`}
            className="flex items-start justify-between gap-3 rounded-button border border-[var(--status-error-border)] bg-[var(--status-error-bg)] px-3.5 py-2.5 text-[13px]"
          >
            <div className="flex items-start gap-2">
              <Minus className="mt-0.5 h-4 w-4 shrink-0 text-status-error" aria-hidden="true" />
              <span className="font-medium text-ink-primary">{item.record_key}</span>
            </div>
            <Badge variant="destructive">Removed</Badge>
          </div>
        ))}
      </div>
    </section>
  );
}
