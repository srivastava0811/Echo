"use client";

import Link from "next/link";
import { Check, ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";

export type StudioStage = "record" | "build" | "review" | "run" | "results";

interface StageMeta {
  id: StudioStage;
  number: number;
  label: string;
  caption: string;
}

const STAGES: StageMeta[] = [
  { id: "record", number: 1, label: "Record", caption: "Demonstrate task" },
  { id: "build", number: 2, label: "Build", caption: "AI synthesis" },
  { id: "review", number: 3, label: "Review", caption: "Verify & approve" },
  { id: "run", number: 4, label: "Run", caption: "Execute & recover" },
  { id: "results", number: 5, label: "Results", caption: "Report & changes" },
];

const STAGE_ORDER: Record<StudioStage, number> = {
  record: 0,
  build: 1,
  review: 2,
  run: 3,
  results: 4,
};

export function StudioStageIndicator({
  activeStage,
  completedStages,
  recordingHref,
  workflowHref,
  executionHref,
  statusLabel,
}: {
  activeStage: StudioStage;
  completedStages?: StudioStage[];
  recordingHref?: string | null;
  workflowHref?: string | null;
  executionHref?: string | null;
  statusLabel?: string | null;
}) {
  const activeIdx = STAGE_ORDER[activeStage];

  function resolveHref(stageId: StudioStage): string | null {
    if (stageId === "record" && recordingHref) return recordingHref;
    if ((stageId === "review" || stageId === "run") && workflowHref) return workflowHref;
    if (stageId === "results" && executionHref) return executionHref;
    return null;
  }

  return (
    <nav
      aria-label="Echo Studio progress"
      data-testid="studio-stage-indicator"
      className="flex flex-wrap items-center justify-between gap-3 rounded-panel border border-border bg-surface px-4 py-2.5"
    >
      <ol className="flex flex-wrap items-center gap-1.5 sm:gap-2">
        {STAGES.map((stage, index) => {
          const isCurrent = stage.id === activeStage;
          const isDone = completedStages
            ? completedStages.includes(stage.id)
            : index < activeIdx;
          const href = !isCurrent ? resolveHref(stage.id) : null;

          const inner = (
            <span
              className={cn(
                "inline-flex items-center gap-2 rounded-button border px-2.5 py-1 text-[12px] transition-surface",
                isCurrent
                  ? "border-[var(--accent-border)] bg-[var(--accent-subtle)] font-semibold text-ink-primary"
                  : isDone
                    ? "border-[var(--status-success-border)] bg-[var(--status-success-bg)] font-medium text-ink-primary"
                    : "border-transparent bg-transparent text-ink-muted"
              )}
            >
              <span
                className={cn(
                  "inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-full text-[10px] font-semibold tabular-nums",
                  isCurrent
                    ? "bg-accent text-white"
                    : isDone
                      ? "bg-[var(--status-success)] text-white"
                      : "bg-elevated text-ink-muted"
                )}
              >
                {isDone && !isCurrent ? (
                  <Check className="h-2.5 w-2.5" aria-hidden="true" />
                ) : (
                  stage.number
                )}
              </span>
              <span>{stage.label}</span>
              <span className="hidden text-[11px] font-normal text-ink-muted xl:inline">
                · {stage.caption}
              </span>
            </span>
          );

          return (
            <li key={stage.id} className="flex items-center gap-1.5 sm:gap-2">
              {href ? (
                <Link
                  href={href}
                  className="rounded-button hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--focus-ring)]"
                >
                  {inner}
                </Link>
              ) : (
                <span aria-current={isCurrent ? "step" : undefined}>{inner}</span>
              )}
              {index < STAGES.length - 1 ? (
                <ChevronRight
                  className="h-3.5 w-3.5 shrink-0 text-ink-muted/60"
                  aria-hidden="true"
                />
              ) : null}
            </li>
          );
        })}
      </ol>

      {statusLabel ? (
        <span className="text-[12px] font-medium text-ink-secondary">{statusLabel}</span>
      ) : null}
    </nav>
  );
}
