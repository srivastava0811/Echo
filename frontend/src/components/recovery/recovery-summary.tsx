"use client";

import { CheckCircle2, Wrench } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { RecoveryAttemptRecord } from "@/types/phase3";
import { formatDurationMs } from "@/utils/format";

function formatTierName(tier: RecoveryAttemptRecord["tier"]): string {
  switch (tier) {
    case "tier1_deterministic":
      return "Tier 1 · Deterministic";
    case "tier2_semantic":
      return "Tier 2 · Semantic";
    case "tier3_ai_agent":
      return "Tier 3 · Recovery Agent";
    case "human_review":
      return "Human Review";
  }
}

export function RecoverySummaryPanel({
  attempts,
  summaryText,
}: {
  attempts: RecoveryAttemptRecord[];
  summaryText?: string | null;
}) {
  if (attempts.length === 0) return null;

  const succeeded = attempts.filter((a) => a.status === "succeeded");

  return (
    <section
      aria-label="Recovery summary"
      data-testid="recovery-summary-panel"
      className="rounded-panel border border-border bg-surface p-5"
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex items-start gap-2.5">
          {succeeded.length > 0 ? (
            <CheckCircle2
              className="mt-0.5 h-4 w-4 shrink-0 text-status-success"
              aria-hidden="true"
            />
          ) : (
            <Wrench className="mt-0.5 h-4 w-4 shrink-0 text-status-warning" aria-hidden="true" />
          )}
          <div>
            <h2 className="text-[15px] font-semibold text-ink-primary">
              Self-Healing Recovery
            </h2>
            <p className="mt-0.5 text-[13px] text-ink-secondary">
              {summaryText ||
                (succeeded.length > 0
                  ? `Echo resolved ${succeeded.length} website change(s) and completed the requested automation.`
                  : "Recovery was attempted after an element change.")}
            </p>
          </div>
        </div>
        <Badge variant={succeeded.length > 0 ? "success" : "warning"}>
          {succeeded.length > 0 ? `${succeeded.length} recovered` : "unresolved"}
        </Badge>
      </div>

      {succeeded.length > 0 ? (
        <ul className="mt-3 space-y-2">
          {succeeded.map((item) => (
            <li
              key={item.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-button border border-border bg-app px-3.5 py-2.5 text-[13px]"
            >
              <div>
                <span className="font-medium text-ink-primary">
                  {item.step_name || item.step_id}
                </span>
                <p className="text-[12px] text-ink-secondary">{item.explanation}</p>
              </div>
              <div className="flex items-center gap-2">
                <Badge variant="secondary">{formatTierName(item.tier)}</Badge>
                <span className="font-mono text-[11px] tabular-nums text-ink-muted">
                  {formatDurationMs(item.duration_ms)}
                </span>
              </div>
            </li>
          ))}
        </ul>
      ) : null}

      <details className="mt-3 text-[12px]">
        <summary className="cursor-pointer font-medium text-ink-muted hover:text-ink-primary">
          Inspect recovery attempts &amp; selectors ({attempts.length})
        </summary>
        <div className="mt-2 divide-y divide-border overflow-hidden rounded-button border border-border bg-app">
          {attempts.map((attempt) => (
            <div key={attempt.id} className="space-y-1 px-3 py-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-medium text-ink-primary">
                  {attempt.step_name || attempt.step_id} · {formatTierName(attempt.tier)}
                </span>
                <span className="font-mono text-[11px] text-ink-muted">
                  {attempt.status} · {formatDurationMs(attempt.duration_ms)}
                  {typeof attempt.score === "number" ? ` · score ${attempt.score.toFixed(2)}` : ""}
                </span>
              </div>
              <p className="text-ink-secondary">{attempt.explanation}</p>
              {attempt.proposed_locator ? (
                <p className="font-mono text-[11px] text-ink-muted">
                  replacement: {attempt.proposed_locator}
                </p>
              ) : null}
            </div>
          ))}
        </div>
      </details>
    </section>
  );
}
