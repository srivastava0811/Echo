"use client";

import { Handle, Position, type NodeProps } from "@xyflow/react";
import {
  Bot,
  CheckCircle2,
  Clock,
  FileOutput,
  Globe,
  Layers,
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
  | "skipped";

export interface PipelineNodeData extends Record<string, unknown> {
  spec: PipelineNodeDefinition;
  status: CanvasNodeStatus;
  durationMs?: number | null;
}

function getCategoryStyle(kind: PipelineNodeDefinition["kind"], status: CanvasNodeStatus) {
  switch (kind) {
    case "agent":
      return {
        icon: Bot,
        tag: "AI Agent",
        tileCls:
          "border-[var(--accent-border)] bg-[var(--accent-subtle)] text-accent-text",
        cardAccentCls: "border-l-[3px] border-l-accent",
        tagCls: "text-accent-text",
      };
    case "browser":
      return {
        icon: Globe,
        tag: "Browser",
        tileCls:
          "border-[var(--status-info-border)] bg-[var(--status-info-bg)] text-status-info",
        cardAccentCls: "",
        tagCls: "text-status-info",
      };
    case "validation":
      return {
        icon: ShieldCheck,
        tag: "Validation",
        tileCls:
          "border-[var(--status-success-border)] bg-[var(--status-success-bg)] text-status-success",
        cardAccentCls: "",
        tagCls: "text-ink-muted",
      };
    case "approval":
      return {
        icon: UserCheck,
        tag: "Human Review",
        tileCls:
          status === "waiting"
            ? "border-[var(--status-warning-border)] bg-[var(--status-warning-bg)] text-status-warning"
            : "border-border bg-elevated text-ink-secondary",
        cardAccentCls:
          status === "waiting" ? "border-l-[3px] border-l-[var(--status-warning)]" : "",
        tagCls: status === "waiting" ? "text-status-warning" : "text-ink-muted",
      };
    case "artifact":
      return {
        icon: FileOutput,
        tag: "Output",
        tileCls: "border-border bg-elevated text-ink-secondary",
        cardAccentCls: "",
        tagCls: "text-ink-muted",
      };
    default:
      return {
        icon: Layers,
        tag: "Service",
        tileCls: "border-border bg-elevated text-ink-secondary",
        cardAccentCls: "",
        tagCls: "text-ink-muted",
      };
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
  const { spec, status, durationMs } = nodeData;
  const category = getCategoryStyle(spec.kind, status);
  const CategoryIcon = category.icon;
  const statusMeta = getStatusBadge(status);
  const StatusIcon = statusMeta.icon;

  return (
    <div
      data-testid={`canvas-node-${spec.id}`}
      className={cn(
        "flex h-[96px] w-[224px] flex-col justify-between rounded-[10px] border bg-surface px-3.5 py-2.5 shadow-sm transition-surface",
        category.cardAccentCls,
        selected
          ? "border-accent ring-2 ring-[var(--accent-subtle)]"
          : status === "running"
            ? "border-accent"
            : status === "failed"
              ? "border-[var(--status-error-border)]"
              : "border-border hover:border-border-strong"
      )}
    >
      <Handle
        id="src-top"
        type="source"
        position={Position.Top}
        className="!h-1.5 !w-1.5 !border-border-strong !bg-elevated"
      />
      <Handle
        id="tgt-top"
        type="target"
        position={Position.Top}
        className="pointer-events-none !h-1.5 !w-1.5 !opacity-0"
      />
      <Handle
        id="src-right"
        type="source"
        position={Position.Right}
        className="!h-1.5 !w-1.5 !border-border-strong !bg-elevated"
      />
      <Handle
        id="tgt-right"
        type="target"
        position={Position.Right}
        className="pointer-events-none !h-1.5 !w-1.5 !opacity-0"
      />
      <Handle
        id="src-bottom"
        type="source"
        position={Position.Bottom}
        className="!h-1.5 !w-1.5 !border-border-strong !bg-elevated"
      />
      <Handle
        id="tgt-bottom"
        type="target"
        position={Position.Bottom}
        className="pointer-events-none !h-1.5 !w-1.5 !opacity-0"
      />
      <Handle
        id="src-left"
        type="source"
        position={Position.Left}
        className="!h-1.5 !w-1.5 !border-border-strong !bg-elevated"
      />
      <Handle
        id="tgt-left"
        type="target"
        position={Position.Left}
        className="pointer-events-none !h-1.5 !w-1.5 !opacity-0"
      />

      <div className="flex items-start gap-2.5">
        <span
          className={cn(
            "inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-button border",
            category.tileCls
          )}
        >
          <CategoryIcon className="h-3.5 w-3.5" aria-hidden="true" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex items-center justify-between gap-1.5">
            <p className="truncate text-[13px] font-semibold leading-4 text-ink-primary">
              {spec.label}
            </p>
            {spec.kind === "agent" ? (
              <span className="shrink-0 text-[10px] font-medium text-accent-text">
                AI
              </span>
            ) : null}
          </div>
          <p className="mt-0.5 truncate text-[11.5px] leading-4 text-ink-secondary">
            {spec.role}
          </p>
        </div>
      </div>

      <div className="flex items-center justify-between gap-2">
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
        ) : (
          <span className={cn("text-[10.5px] font-medium", category.tagCls)}>
            {category.tag}
          </span>
        )}
      </div>
    </div>
  );
}
