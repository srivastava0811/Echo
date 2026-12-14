"use client";

import { CheckCircle2, Loader2, ShieldAlert, Wrench } from "lucide-react";
import type { ExecutionEvent } from "@/types/events";
import { cn } from "@/lib/utils";

function formatFriendlyRecoveryMessage(evt: ExecutionEvent): string {
  switch (evt.event_type) {
    case "recovery.started":
    case "recovery.classified":
      return evt.message || "The original element could not be located; preparing recovery.";
    case "recovery.tier_attempted":
      return evt.node_id === "tier1_deterministic"
        ? "Checking alternative recorded references..."
        : "Evaluating semantic matches for equivalent controls...";
    case "recovery.candidates_found":
      return "Scanning visible controls on the authorized page...";
    case "agent.started":
    case "recovery.proposal_generated":
      return "Recovery Agent is evaluating the best equivalent replacement...";
    case "recovery.approval_requested":
      return "Replacement requires your confirmation before resuming.";
    case "recovery.approval_received":
      return "Recovery approved — verifying and resuming automation...";
    case "recovery.succeeded":
      return "Echo adapted to a website change and continued your automation.";
    case "recovery.failed":
    case "recovery.rejected":
      return evt.message || "Recovery could not safely resolve the website change.";
    default:
      return evt.message;
  }
}

export function RecoveryProgress({ events }: { events: ExecutionEvent[] }) {
  const recoveryEvents = events.filter(
    (e) =>
      e.event_type.startsWith("recovery.") ||
      e.node_id === "recovery_agent" ||
      e.node_id === "tier1_deterministic" ||
      e.node_id === "tier2_semantic"
  );

  if (recoveryEvents.length === 0) return null;

  const latest = recoveryEvents[recoveryEvents.length - 1];
  const succeeded = recoveryEvents.some((e) => e.event_type === "recovery.succeeded");
  const awaiting = latest.event_type === "recovery.approval_requested";
  const failed =
    latest.event_type === "recovery.failed" || latest.event_type === "recovery.rejected";

  return (
    <div
      data-testid="recovery-progress-banner"
      className={cn(
        "flex flex-wrap items-center justify-between gap-3 rounded-panel border px-4 py-3 text-[13px]",
        succeeded && !awaiting && !failed
          ? "border-[var(--status-success-border)] bg-[var(--status-success-bg)]"
          : awaiting
            ? "border-[var(--status-warning-border)] bg-[var(--status-warning-bg)]"
            : failed
              ? "border-[var(--status-error-border)] bg-[var(--status-error-bg)]"
              : "border-[var(--accent-border)] bg-[var(--accent-subtle)]"
      )}
    >
      <div className="flex min-w-0 items-start gap-2.5">
        {succeeded && !awaiting && !failed ? (
          <CheckCircle2
            className="mt-0.5 h-4 w-4 shrink-0 text-status-success"
            aria-hidden="true"
          />
        ) : awaiting ? (
          <ShieldAlert
            className="mt-0.5 h-4 w-4 shrink-0 text-status-warning"
            aria-hidden="true"
          />
        ) : failed ? (
          <Wrench
            className="mt-0.5 h-4 w-4 shrink-0 text-status-error"
            aria-hidden="true"
          />
        ) : (
          <Loader2
            className="mt-0.5 h-4 w-4 shrink-0 animate-spin text-accent-text"
            aria-hidden="true"
          />
        )}
        <div className="min-w-0">
          <p className="font-semibold text-ink-primary">
            {succeeded && !awaiting && !failed
              ? "Self-healing resolved website change"
              : awaiting
                ? "Human confirmation needed for recovery"
                : failed
                  ? "Recovery could not complete"
                  : "Adapting to website change"}
          </p>
          <p className="mt-0.5 text-[12.5px] text-ink-secondary">
            {formatFriendlyRecoveryMessage(latest)}
          </p>
        </div>
      </div>
    </div>
  );
}
