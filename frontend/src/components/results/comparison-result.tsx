"use client";

import Link from "next/link";
import {
  ArrowRight,
  BookmarkCheck,
  CheckCircle2,
  GitCompare,
  Minus,
  Plus,
  RefreshCw,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { SnapshotComparisonResult } from "@/types/phase3";

function RecordFields({ record, recordKey }: { record?: Record<string, unknown> | null; recordKey: string }) {
  if (!record) return null;
  return <dl className="mt-2 space-y-1 text-[13px] text-ink-secondary">
    {Object.entries(record).filter(([, value]) => String(value) !== recordKey).map(([field, value]) => <div key={field} className="min-w-0">
      <dt className="inline font-medium capitalize">{field.replaceAll("_", " ")}: </dt>
      <dd className="inline [overflow-wrap:anywhere]">{value == null ? "—" : typeof value === "object" ? JSON.stringify(value) : String(value)}</dd>
    </div>)}
  </dl>;
}

export function ComparisonResultPanel({
  comparison,
}: {
  comparison: SnapshotComparisonResult | null;
}) {
  if (!comparison) return null;

  const addedCount = comparison.added.length;
  const updatedCount = comparison.modified.length;
  const removedCount = comparison.removed.length;
  const unchangedCount = comparison.unchanged_count;
  const totalDiffs = addedCount + updatedCount + removedCount;

  const heading = !comparison.compatible
    ? "Baseline saved for future runs"
    : totalDiffs === 0
      ? "No changes since previous run"
      : "Changes since previous run";

  const subtitle = !comparison.compatible
    ? "This is the first snapshot captured for these workflow inputs."
    : totalDiffs === 0
      ? `Compared ${unchangedCount} tracked item${unchangedCount === 1 ? "" : "s"} against the previous run — everything stayed the same.`
      : `${totalDiffs} change${totalDiffs === 1 ? "" : "s"} found compared with the previous run (${unchangedCount} unchanged).`;

  return (
    <section
      aria-label="Historical comparison"
      data-testid="historical-comparison-panel"
      className="space-y-5"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-2.5">
          <GitCompare className="mt-1 h-4 w-4 shrink-0 text-accent-text" aria-hidden="true" />
          <div className="space-y-1">
            <h2 className="text-[16px] font-semibold text-ink-primary">{heading}</h2>
            <p className="text-[14px] leading-relaxed text-ink-secondary">{subtitle}</p>
          </div>
        </div>

        {comparison.baseline_execution_id ? (
          <Link
            href={`/executions/${encodeURIComponent(comparison.baseline_execution_id)}`}
            className="inline-flex items-center gap-1.5 text-[13px] font-medium text-accent-text hover:underline"
          >
            <span>View previous run</span>
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        ) : null}
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-panel border border-border bg-surface px-4 py-3.5">
          <span
            className={`block text-[24px] font-semibold leading-none tabular-nums ${
              addedCount > 0 ? "text-status-success" : "text-ink-primary"
            }`}
          >
            {addedCount}
          </span>
          <span className="mt-2 block text-[12.5px] text-ink-secondary">Added</span>
        </div>

        <div className="rounded-panel border border-border bg-surface px-4 py-3.5">
          <span
            className={`block text-[24px] font-semibold leading-none tabular-nums ${
              updatedCount > 0 ? "text-status-warning" : "text-ink-primary"
            }`}
          >
            {updatedCount}
          </span>
          <span className="mt-2 block text-[12.5px] text-ink-secondary">Updated</span>
        </div>

        <div className="rounded-panel border border-border bg-surface px-4 py-3.5">
          <span
            className={`block text-[24px] font-semibold leading-none tabular-nums ${
              removedCount > 0 ? "text-status-error" : "text-ink-primary"
            }`}
          >
            {removedCount}
          </span>
          <span className="mt-2 block text-[12.5px] text-ink-secondary">Removed</span>
        </div>

        <div className="rounded-panel border border-border bg-surface px-4 py-3.5">
          <span className="block text-[24px] font-semibold leading-none tabular-nums text-ink-primary">
            {unchangedCount}
          </span>
          <span className="mt-2 block text-[12.5px] text-ink-secondary">Unchanged</span>
        </div>
      </div>

      {!comparison.compatible ? (
        <div className="flex items-start gap-3 rounded-panel border border-border bg-surface p-5">
          <BookmarkCheck
            className="mt-0.5 h-5 w-5 shrink-0 text-accent-text"
            aria-hidden="true"
          />
          <div className="space-y-1">
            <p className="text-[15px] font-semibold text-ink-primary">
              Reference snapshot stored
            </p>
            <p className="text-[14px] leading-relaxed text-ink-secondary">
              Run this automation again with the same inputs to automatically highlight additions, updates, and removals.
            </p>
          </div>
        </div>
      ) : totalDiffs === 0 ? (
        <div className="flex flex-wrap items-start justify-between gap-4 rounded-panel border border-border bg-surface p-5">
          <div className="flex items-start gap-3">
            <CheckCircle2
              className="mt-0.5 h-5 w-5 shrink-0 text-status-success"
              aria-hidden="true"
            />
            <div className="space-y-1">
              <p className="text-[15px] font-semibold text-ink-primary">
                Everything matches your previous run
              </p>
              <p className="text-[14px] leading-relaxed text-ink-secondary">
                {unchangedCount} tracked item(s) remained identical compared with the previous baseline.
              </p>
            </div>
          </div>

          {comparison.baseline_execution_id ? (
            <Link
              href={`/executions/${encodeURIComponent(comparison.baseline_execution_id)}`}
              className="inline-flex items-center gap-1.5 text-[13px] font-medium text-accent-text hover:underline"
            >
              <span>View previous run</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          ) : null}
        </div>
      ) : (
        <div className="space-y-3">
          {comparison.added.map((item) => (
            <div
              key={`add-${item.record_key}`}
              className="flex items-start justify-between gap-3 rounded-panel border border-[var(--status-success-border)] bg-[var(--status-success-bg)] p-4"
            >
              <div className="flex min-w-0 items-start gap-2.5">
                <Plus className="mt-0.5 h-4 w-4 shrink-0 text-status-success" aria-hidden="true" />
                <div className="min-w-0 space-y-0.5">
                  <span className="block text-[12px] font-medium text-status-success">
                    Added
                  </span>
                  <span className="block break-all text-[15px] font-semibold text-ink-primary">
                    {item.record_key}
                  </span>
                  <RecordFields record={item.current_record} recordKey={item.record_key} />
                </div>
              </div>
              <Badge variant="success">Added</Badge>
            </div>
          ))}

          {comparison.modified.map((item) => (
            <div
              key={`mod-${item.record_key}`}
              className="space-y-2 rounded-panel border border-[var(--status-warning-border)] bg-[var(--status-warning-bg)] p-4"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-start gap-2.5">
                  <RefreshCw
                    className="mt-0.5 h-4 w-4 shrink-0 text-status-warning"
                    aria-hidden="true"
                  />
                  <div>
                    <span className="block text-[12px] font-medium text-status-warning">
                      Updated
                    </span>
                    <span className="block break-all text-[15px] font-semibold text-ink-primary">
                      {item.record_key}
                    </span>
                  </div>
                </div>
                <Badge variant="warning">Updated</Badge>
              </div>
              <ul className="space-y-1 pl-6 text-[13.5px] text-ink-secondary">
                {item.field_diffs.map((diff) => (
                  <li key={diff.field} className="flex flex-wrap items-center gap-1.5">
                    <span className="font-medium capitalize text-ink-primary">
                      {diff.field.replaceAll("_", " ")}:
                    </span>
                    <span className="break-all line-through opacity-75">
                      {String(diff.previous_value ?? "—")}
                    </span>
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                    <span className="break-all font-medium text-ink-primary">
                      {String(diff.current_value ?? "—")}
                    </span>
                    {typeof diff.numeric_delta === "number" ? (
                      <span className="font-mono text-[12px] text-ink-muted">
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
              className="flex items-start justify-between gap-3 rounded-panel border border-[var(--status-error-border)] bg-[var(--status-error-bg)] p-4"
            >
              <div className="flex min-w-0 items-start gap-2.5">
                <Minus className="mt-0.5 h-4 w-4 shrink-0 text-status-error" aria-hidden="true" />
                <div className="min-w-0">
                  <span className="block text-[12px] font-medium text-status-error">
                    Removed
                  </span>
                  <span className="block break-all text-[15px] font-semibold text-ink-primary">
                    {item.record_key}
                  </span>
                  <RecordFields record={item.previous_record} recordKey={item.record_key} />
                </div>
              </div>
              <Badge variant="destructive">Removed</Badge>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
