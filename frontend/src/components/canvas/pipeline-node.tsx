"use client";

import { Handle, Position, type NodeProps } from "@xyflow/react";
import {
  Bot,
  CheckCircle2,
  Clock,
  Cpu,
  Database,
  Globe,
  Loader2,
  ShieldCheck,
  UserCheck,
  XCircle,
} from "lucide-react";
import { cn } from "@/lib/utils";
import type { PipelineNodeDefinition } from "@/types/events";
import { formatDurationMs } from "@/utils/format";

export type CanvasNodeStatus =
  | "pending"
  | "running"
  | "succeeded"
  | "waiting"
  | "failed"
  | "cancelled"
  | "skipped"
  | "future";

export interface PipelineNodeData extends Record<string, unknown> {
  spec: PipelineNodeDefinition;
  status: CanvasNodeStatus;
  durationMs?: number | null;
  modelName?: string | null;
  summaryMessage?: string | null;
  eventCount: number;
  targetPosition?: Position;
  sourcePosition?: Position;
}

function getKindIcon(kind: PipelineNodeDefinition["kind"]) {
  switch (kind) {
    case "agent":
      return Bot;
    case "validation":
      return ShieldCheck;
    case "browser":
      return Globe;
    case "artifact":
      return Database;
    case "approval":
      return UserCheck;
    case "future":
      return Cpu;
    default:
      return Cpu;
  }
}

function getStatusBadge(status: CanvasNodeStatus) {
  switch (status) {
    case "running":
      return {
        label: "Running",
        icon: Loader2,
        cls: "border-[var(--accent-border)] bg-[var(--accent-subtle)] text-accent-text",
        spin: true,
      };
    case "succeeded":
      return {
        label: "Completed",
        icon: CheckCircle2,
        cls: "border-[var(--status-success-border)] bg-[var(--status-success-bg)] text-status-success",
        spin: false,
      };
    case "waiting":
      return {
        label: "Awaiting Review",
        icon: Clock,
        cls: "border-[var(--status-warning-border)] bg-[var(--status-warning-bg)] text-status-warning",
        spin: false,
      };
    case "failed":
      return {
        label: "Failed",
        icon: XCircle,
        cls: "border-[var(--status-error-border)] bg-[var(--status-error-bg)] text-status-error",
        spin: false,
      };
    case "cancelled":
      return {
        label: "Cancelled",
        icon: XCircle,
        cls: "border-[var(--status-warning-border)] bg-[var(--status-warning-bg)] text-status-warning",
        spin: false,
      };
    case "future":
      return {
        label: "Phase 3 Standby",
        icon: Clock,
        cls: "border-border bg-elevated text-ink-muted",
        spin: false,
      };
    case "skipped":
      return {
        label: "Skipped",
        icon: Clock,
        cls: "border-border bg-elevated text-ink-muted",
        spin: false,
      };
    default:
      return {
        label: "Pending",
        icon: Clock,
        cls: "border-border bg-elevated text-ink-muted",
        spin: false,
      };
  }
}

export function PipelineNode({ data, selected }: NodeProps) {
  const nodeData = data as PipelineNodeData;
  const {
    spec,
    status,
    durationMs,
    modelName,
    summaryMessage,
    eventCount,
    targetPosition = Position.Left,
    sourcePosition = Position.Right,
  } = nodeData;
  const KindIcon = getKindIcon(spec.kind);
  const statusMeta = getStatusBadge(status);
  const StatusIcon = statusMeta.icon;

  return (
    <div
      data-testid={`canvas-node-${spec.id}`}
      className={cn(
        "w-[228px] rounded-[10px] border bg-surface px-3.5 py-3 shadow-sm transition-surface",
        selected
          ? "border-accent ring-2 ring-[var(--accent-subtle)]"
          : status === "running"
            ? "border-accent"
            : status === "failed"
              ? "border-[var(--status-error-border)]"
              : status === "future"
                ? "border-dashed border-border opacity-75"
                : "border-border hover:border-border-strong"
      )}
    >
      <Handle
        type="target"
        position={targetPosition}
        className="!h-2 !w-2 !border-border-strong !bg-elevated"
      />

      <div className="flex items-start justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2">
          <span
            className={cn(
              "inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-button border",
              spec.kind === "agent"
                ? "border-[var(--accent-border)] bg-[var(--accent-subtle)] text-accent-text"
                : "border-border bg-elevated text-ink-secondary"
            )}
          >
            <KindIcon className="h-3.5 w-3.5" aria-hidden="true" />
          </span>
          <div className="min-w-0">
            <p className="truncate text-[13px] font-semibold leading-4 text-ink-primary">
              {spec.label}
            </p>
            <p className="truncate text-[11px] leading-4 text-ink-muted">{spec.role}</p>
          </div>
        </div>
      </div>

      <div className="mt-2.5 flex items-center justify-between gap-2">
        <span
          className={cn(
            "inline-flex items-center gap-1 rounded-[5px] border px-1.5 py-0.5 text-[11px] font-medium",
            statusMeta.cls
          )}
        >
          <StatusIcon
            className={cn("h-3 w-3", statusMeta.spin && "animate-spin")}
            aria-hidden="true"
          />
          <span>{statusMeta.label}</span>
        </span>

        {typeof durationMs === "number" ? (
          <span className="font-mono text-[11px] tabular-nums text-ink-muted">
            {formatDurationMs(durationMs)}
          </span>
        ) : eventCount > 0 ? (
          <span className="font-mono text-[11px] tabular-nums text-ink-muted">
            {eventCount} evt{eventCount === 1 ? "" : "s"}
          </span>
        ) : null}
      </div>

      {modelName ? (
        <div className="mt-1.5 truncate font-mono text-[10px] text-ink-muted">
          model: {modelName}
        </div>
      ) : summaryMessage ? (
        <div className="mt-1.5 truncate text-[11px] text-ink-secondary" title={summaryMessage}>
          {summaryMessage}
        </div>
      ) : null}

      <Handle
        type="source"
        position={sourcePosition}
        className="!h-2 !w-2 !border-border-strong !bg-elevated"
      />
    </div>
  );
}
