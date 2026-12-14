"use client";

import { Activity, Clock, Cpu, Shield, Wrench, X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { CanvasNodeStatus } from "@/components/canvas/pipeline-node";
import type { ExecutionEvent, PipelineNodeDefinition } from "@/types/events";
import { formatDurationMs, formatTimestamp } from "@/utils/format";

function getCategoryLabel(spec: PipelineNodeDefinition): string {
  if (
    spec.id.startsWith("recovery") ||
    spec.id.startsWith("tier") ||
    spec.id.startsWith("stage_rec")
  ) {
    return spec.kind === "agent" ? "Recovery Agent" : "Recovery";
  }
  if (spec.id === "snapshot_comparison") {
    return "Historical Diff";
  }
  switch (spec.kind) {
    case "agent":
      return "AI Agent";
    case "browser":
      return "Browser Execution";
    case "validation":
      return "Validation";
    case "approval":
      return "Human Review";
    case "artifact":
      return "Output";
    default:
      return "Service";
  }
}

export function NodeInspectorPanel({
  nodeSpec,
  status,
  events,
  onClose,
}: {
  nodeSpec: PipelineNodeDefinition | null;
  status: CanvasNodeStatus;
  events: ExecutionEvent[];
  onClose?: () => void;
}) {
  if (!nodeSpec) {
    return (
      <div className="rounded-panel border border-border bg-surface p-5 text-[13px] text-ink-secondary">
        Select a node on the canvas to inspect its activity, timing, and structured details.
      </div>
    );
  }

  const lastEvent = events[events.length - 1] ?? null;
  const totalDuration = events.reduce((acc, e) => acc + (e.duration_ms ?? 0), 0);
  const agentCompletedEvent = [...events]
    .reverse()
    .find((e) => e.event_type === "agent.completed");

  const meta = agentCompletedEvent?.metadata ?? lastEvent?.metadata ?? {};

  return (
    <aside
      data-testid="node-inspector-panel"
      aria-label="Node Inspector"
      className="flex flex-col rounded-panel border border-border bg-surface"
    >
      <div className="border-b border-border px-4 py-3.5">
        <div className="flex items-start justify-between gap-2">
          <div>
            <p className="text-[11px] font-medium tracking-wide text-ink-muted">
              {getCategoryLabel(nodeSpec)}
            </p>
            <h3 className="mt-0.5 text-[15px] font-semibold text-ink-primary">
              {nodeSpec.label}
            </h3>
            <p className="text-[12px] text-ink-secondary">{nodeSpec.role}</p>
          </div>
          <div className="flex items-center gap-1.5">
            <Badge
              variant={
                status === "succeeded"
                  ? "success"
                  : status === "failed"
                    ? "destructive"
                    : status === "waiting" || status === "cancelled"
                      ? "warning"
                      : status === "running"
                        ? "info"
                        : "secondary"
              }
            >
              {status}
            </Badge>
            {onClose ? (
              <Button
                variant="ghost"
                size="icon"
                className="h-7 w-7"
                aria-label="Close inspector"
                onClick={onClose}
                data-testid="close-inspector-btn"
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
              </Button>
            ) : null}
          </div>
        </div>

        <div className="mt-3 grid grid-cols-2 gap-2 text-[12px]">
          <div className="rounded-button border border-border bg-app px-2.5 py-1.5">
            <span className="flex items-center gap-1 text-[11px] text-ink-muted">
              <Clock className="h-3 w-3" aria-hidden="true" /> Duration
            </span>
            <span className="font-mono tabular-nums text-ink-primary">
              {totalDuration > 0
                ? formatDurationMs(totalDuration)
                : lastEvent?.duration_ms != null
                  ? formatDurationMs(lastEvent.duration_ms)
                  : "—"}
            </span>
          </div>
          <div className="rounded-button border border-border bg-app px-2.5 py-1.5">
            <span className="flex items-center gap-1 text-[11px] text-ink-muted">
              <Activity className="h-3 w-3" aria-hidden="true" /> Activity
            </span>
            <span className="font-mono tabular-nums text-ink-primary">
              {events.length} {events.length === 1 ? "event" : "events"}
            </span>
          </div>
        </div>

        {typeof meta.model === "string" ? (
          <div className="mt-2 rounded-button border border-[var(--accent-border)] bg-[var(--accent-subtle)] px-3 py-2 text-[11px]">
            <div className="flex items-center gap-1.5 font-medium text-accent-text">
              <Cpu className="h-3.5 w-3.5" aria-hidden="true" />
              <span>
                {meta.model} ({String(meta.provider ?? "llm")}
                {meta.is_mock === true ? " · deterministic mock" : ""})
              </span>
            </div>
            <div className="mt-1 flex flex-wrap gap-x-3 gap-y-0.5 font-mono text-ink-secondary">
              {typeof meta.input_tokens === "number" ? (
                <span>in: {meta.input_tokens} tok</span>
              ) : null}
              {typeof meta.output_tokens === "number" ? (
                <span>out: {meta.output_tokens} tok</span>
              ) : null}
              {typeof meta.estimated_cost_usd === "number" ? (
                <span>est. cost: ${meta.estimated_cost_usd.toFixed(6)}</span>
              ) : null}
            </div>
          </div>
        ) : null}
      </div>

      <div className="max-h-[340px] space-y-2.5 overflow-y-auto p-4">
        {events.length === 0 ? (
          <div className="flex items-start gap-2 text-[12px] text-ink-muted">
            <Shield className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>No activity recorded for this stage yet.</span>
          </div>
        ) : (
          events.map((evt) => (
            <div
              key={evt.id}
              className="rounded-button border border-border bg-app p-2.5 text-[12px]"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-[11px] font-medium text-ink-primary">
                  {evt.event_type}
                </span>
                <span className="font-mono text-[10px] tabular-nums text-ink-muted">
                  {formatTimestamp(evt.timestamp)}
                </span>
              </div>
              <p className="mt-1 text-[12px] text-ink-secondary">{evt.message}</p>
              {Object.keys(evt.metadata).length > 0 ? (
                <details className="mt-1.5">
                  <summary className="cursor-pointer text-[11px] font-medium text-ink-muted hover:text-ink-primary">
                    Technical metadata
                  </summary>
                  <pre className="mt-1 overflow-x-auto rounded border border-border bg-surface p-2 font-mono text-[11px] text-ink-muted">
                    {JSON.stringify(evt.metadata, null, 2)}
                  </pre>
                </details>
              ) : null}
            </div>
          ))
        )}
      </div>
    </aside>
  );
}
