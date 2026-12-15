"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  CheckCircle2,
  Clock,
  ListTree,
  Loader2,
  Maximize2,
  Minimize2,
  PanelRightClose,
  PanelRightOpen,
  RotateCcw,
  Scan,
  Workflow,
  XCircle,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import {
  Background,
  BackgroundVariant,
  ReactFlow,
  useReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import {
  computeDirectedPositions,
  pickDirectedEdgeSpec,
} from "@/components/canvas/canvas-layouts";
import { NodeInspectorPanel } from "@/components/canvas/node-inspector-panel";
import {
  PipelineNode,
  type CanvasNodeStatus,
  type PipelineNodeData,
} from "@/components/canvas/pipeline-node";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import {
  RECOVERY_BRANCH_NODES,
  SIMPLIFIED_EXECUTION_STAGES,
  SIMPLIFIED_GENERATION_STAGES,
  SIMPLIFIED_MONITORING_STAGES,
  SIMPLIFIED_RECOVERY_BRANCH_STAGES,
  type ExecutionEvent,
  type PipelineNodeDefinition,
} from "@/types/events";
import { formatDurationMs } from "@/utils/format";

const NODE_TYPES = {
  pipelineNode: PipelineNode,
};

const ARROW_MARKERS = [
  { id: "echo-arrow-success", color: "var(--status-success)" },
  { id: "echo-arrow-error", color: "var(--status-error)" },
  { id: "echo-arrow-warning", color: "var(--status-warning)" },
  { id: "echo-arrow-accent", color: "var(--accent)" },
  { id: "echo-arrow-muted", color: "var(--text-muted)" },
] as const;

export type CanvasViewMode = "simplified" | "detailed" | "list";

const TERMINAL_EVENT_TYPES = new Set([
  "generation.completed",
  "generation.failed",
  "generation.cancelled",
  "execution.completed",
  "execution.failed",
  "execution.cancelled",
]);

function deriveNodeStatus(
  nodeEvents: ExecutionEvent[],
  isRunTerminal = false,
  terminalOutcome: CanvasNodeStatus = "succeeded"
): CanvasNodeStatus {
  if (nodeEvents.length === 0) return "pending";
  const latest = nodeEvents[nodeEvents.length - 1];
  if (latest.event_type === "approval.required" || latest.event_type === "recovery.approval_requested") {
    return "waiting";
  }
  if (latest.status === "skipped") return "skipped";
  if (
    latest.status === "failed" ||
    latest.event_type.endsWith(".failed") ||
    latest.event_type === "recovery.rejected"
  ) {
    return "failed";
  }
  if (latest.status === "cancelled" || latest.event_type.endsWith(".cancelled")) {
    return "cancelled";
  }
  if (
    latest.status === "completed" ||
    latest.status === "succeeded" ||
    latest.status === "approved" ||
    latest.event_type.endsWith(".completed") ||
    latest.event_type === "recovery.succeeded" ||
    latest.event_type === "recovery.approval_received" ||
    latest.event_type === "output.generated" ||
    latest.event_type === "snapshot.created" ||
    latest.event_type === "summary.generated"
  ) {
    return "succeeded";
  }
  if (
    latest.status === "running" ||
    latest.status === "started" ||
    latest.status === "queued" ||
    latest.event_type === "recovery.started" ||
    latest.event_type === "recovery.candidates_found"
  ) {
    return isRunTerminal ? terminalOutcome : "running";
  }
  return "pending";
}

function aggregateStageStatus(
  statuses: CanvasNodeStatus[],
  isRunTerminal = false
): CanvasNodeStatus {
  if (statuses.includes("failed")) return "failed";
  if (statuses.includes("cancelled")) return "cancelled";
  if (!isRunTerminal && statuses.includes("running")) return "running";
  if (statuses.includes("waiting")) return "waiting";
  if (statuses.length > 0 && statuses.every((s) => s === "skipped")) {
    return "skipped";
  }
  if (
    statuses.length > 0 &&
    statuses.every((s) => s === "succeeded" || s === "skipped") &&
    statuses.includes("succeeded")
  ) {
    return "succeeded";
  }
  if (statuses.includes("succeeded")) {
    return isRunTerminal ? "succeeded" : "running";
  }
  return "pending";
}

function CanvasViewportToolbar({
  viewKey,
  fullscreen,
}: {
  viewKey: string;
  fullscreen: boolean;
}) {
  const { zoomIn, zoomOut, fitView } = useReactFlow();
  const prevKeyRef = useRef<string>("");

  // Fit only when view mode or fullscreen toggles — never reset user pan/zoom on live event ticks
  useEffect(() => {
    const nextKey = `${viewKey}:${fullscreen}`;
    if (prevKeyRef.current === nextKey) return;
    prevKeyRef.current = nextKey;
    const handle = window.setTimeout(() => {
      try {
        void fitView({ padding: 0.18, maxZoom: 1.05, duration: 150 });
      } catch {
        // Ignore in headless test DOM without ResizeObserver dimensions
      }
    }, 20);
    return () => window.clearTimeout(handle);
  }, [fitView, fullscreen, viewKey]);

  const handleFit = useCallback(() => {
    try {
      void fitView({ padding: 0.18, maxZoom: 1.05, duration: 180 });
    } catch {
      // Ignore in non-layout DOM
    }
  }, [fitView]);

  return (
    <div
      className="glass-surface absolute bottom-3 left-3 z-10 inline-flex items-center gap-0.5 rounded-button border border-border p-1 shadow-sm"
      role="group"
      aria-label="Canvas zoom controls"
    >
      <button
        type="button"
        onClick={() => void zoomIn({ duration: 150 })}
        aria-label="Zoom in"
        title="Zoom in"
        className="inline-flex h-7 w-7 items-center justify-center rounded-[4px] text-ink-secondary transition-surface hover:bg-hover hover:text-ink-primary"
      >
        <ZoomIn className="h-3.5 w-3.5" aria-hidden="true" />
      </button>
      <button
        type="button"
        onClick={() => void zoomOut({ duration: 150 })}
        aria-label="Zoom out"
        title="Zoom out"
        className="inline-flex h-7 w-7 items-center justify-center rounded-[4px] text-ink-secondary transition-surface hover:bg-hover hover:text-ink-primary"
      >
        <ZoomOut className="h-3.5 w-3.5" aria-hidden="true" />
      </button>
      <button
        type="button"
        onClick={handleFit}
        aria-label="Fit view"
        title="Fit to view"
        className="inline-flex h-7 w-7 items-center justify-center rounded-[4px] text-ink-secondary transition-surface hover:bg-hover hover:text-ink-primary"
      >
        <Scan className="h-3.5 w-3.5" aria-hidden="true" />
      </button>
      <button
        type="button"
        onClick={handleFit}
        aria-label="Reset view"
        title="Reset view"
        className="inline-flex h-7 w-7 items-center justify-center rounded-[4px] text-ink-secondary transition-surface hover:bg-hover hover:text-ink-primary"
      >
        <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
      </button>
    </div>
  );
}

export function AgentExecutionCanvas({
  title,
  pipelineMode,
  nodeSpecs,
  events,
  defaultViewMode = "simplified",
}: {
  title: string;
  pipelineMode?: "generation" | "execution" | "monitoring";
  nodeSpecs: PipelineNodeDefinition[];
  events: ExecutionEvent[];
  defaultViewMode?: "simplified" | "detailed";
  layoutSeed?: string;
}) {
  const inferredMode = useMemo(() => {
    if (pipelineMode) return pipelineMode;
    if (nodeSpecs.some((s) => s.id === "interpreter_agent")) return "generation";
    if (nodeSpecs.some((s) => s.id === "monitor_trigger")) return "monitoring";
    if (nodeSpecs.some((s) => s.id === "step_runner")) return "execution";
    return null;
  }, [nodeSpecs, pipelineMode]);

  const simplifiedSpecs = useMemo(() => {
    if (inferredMode === "generation") return SIMPLIFIED_GENERATION_STAGES;
    if (inferredMode === "monitoring") return SIMPLIFIED_MONITORING_STAGES;
    if (inferredMode === "execution") return SIMPLIFIED_EXECUTION_STAGES;
    return null;
  }, [inferredMode]);

  const [viewMode, setViewMode] = useState<CanvasViewMode>(
    simplifiedSpecs ? defaultViewMode : "detailed"
  );
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [inspectorOpen, setInspectorOpen] = useState(false);
  const [fullscreen, setFullscreen] = useState(false);

  useEffect(() => {
    if (!fullscreen) return;
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") setFullscreen(false);
    };
    window.addEventListener("keydown", handleEsc);
    return () => window.removeEventListener("keydown", handleEsc);
  }, [fullscreen]);

  const eventsByRawNode = useMemo(() => {
    const grouped: Record<string, ExecutionEvent[]> = {};
    for (const evt of events) {
      if (!grouped[evt.node_id]) grouped[evt.node_id] = [];
      grouped[evt.node_id].push(evt);
    }
    return grouped;
  }, [events]);

  const terminalEvent = useMemo(
    () =>
      [...events]
        .reverse()
        .find((e) => TERMINAL_EVENT_TYPES.has(e.event_type)),
    [events]
  );
  const isRunTerminal = Boolean(terminalEvent);
  const terminalOutcome: CanvasNodeStatus = terminalEvent?.event_type.endsWith(".failed")
    ? "failed"
    : terminalEvent?.event_type.endsWith(".cancelled")
      ? "cancelled"
      : "succeeded";

  const displayedItems = useMemo(() => {
    if (viewMode === "simplified" && simplifiedSpecs) {
      return simplifiedSpecs.map((stage) => {
        const mergedEvents = stage.nodeIds
          .flatMap((id) => eventsByRawNode[id] ?? [])
          .sort((a, b) => a.sequence_number - b.sequence_number);
        const childStatuses = stage.nodeIds.map((id) =>
          deriveNodeStatus(eventsByRawNode[id] ?? [], isRunTerminal, terminalOutcome)
        );
        const status = aggregateStageStatus(childStatuses, isRunTerminal);
        const totalDuration = mergedEvents.reduce((sum, evt) => sum + (evt.duration_ms ?? 0), 0);
        return {
          spec: stage as PipelineNodeDefinition,
          events: mergedEvents,
          status,
          durationMs: totalDuration > 0 ? totalDuration : null,
        };
      });
    }

    return nodeSpecs.map((spec) => {
      const nodeEvents = eventsByRawNode[spec.id] ?? [];
      const status = deriveNodeStatus(nodeEvents, isRunTerminal, terminalOutcome);
      const completedEvt = [...nodeEvents]
        .reverse()
        .find((e) => e.event_type.endsWith(".completed") || e.duration_ms != null);
      return {
        spec,
        events: nodeEvents,
        status,
        durationMs: completedEvt?.duration_ms ?? null,
      };
    });
  }, [eventsByRawNode, isRunTerminal, nodeSpecs, simplifiedSpecs, terminalOutcome, viewMode]);

  const recoveryBranchItems = useMemo(() => {
    const hasRecovery =
      (inferredMode === "execution" || inferredMode === "monitoring") &&
      events.some(
        (e) =>
          RECOVERY_BRANCH_NODES.some((r) => r.id === e.node_id)
      );
    if (!hasRecovery) return [];

    if (viewMode === "simplified") {
      return SIMPLIFIED_RECOVERY_BRANCH_STAGES.filter(stage => stage.nodeIds.some(id => (eventsByRawNode[id]?.length ?? 0) > 0)).map((stage) => {
        const mergedEvents = stage.nodeIds
          .flatMap((id) => eventsByRawNode[id] ?? [])
          .sort((a, b) => a.sequence_number - b.sequence_number);
        const childStatuses = stage.nodeIds.map((id) =>
          deriveNodeStatus(eventsByRawNode[id] ?? [], isRunTerminal, terminalOutcome)
        );
        const status = aggregateStageStatus(childStatuses, isRunTerminal);
        const totalDuration = mergedEvents.reduce((sum, evt) => sum + (evt.duration_ms ?? 0), 0);
        return {
          spec: (stage.id === "stage_rec_find" && !(eventsByRawNode.recovery_agent?.length)
            ? { ...stage, kind: "validation", role: "Check recorded and semantic evidence" }
            : stage) as PipelineNodeDefinition,
          events: mergedEvents,
          status,
          durationMs: totalDuration > 0 ? totalDuration : null,
        };
      });
    }

    return RECOVERY_BRANCH_NODES.filter(
      (spec) => spec.id === "recovery_manager" || (eventsByRawNode[spec.id]?.length ?? 0) > 0
    ).map((spec) => {
      const nodeEvents = eventsByRawNode[spec.id] ?? [];
      const status = deriveNodeStatus(nodeEvents, isRunTerminal, terminalOutcome);
      const completedEvt = [...nodeEvents]
        .reverse()
        .find((e) => e.event_type.endsWith(".completed") || e.duration_ms != null);
      return {
        spec,
        events: nodeEvents,
        status,
        durationMs: completedEvt?.duration_ms ?? null,
      };
    });
  }, [events, eventsByRawNode, inferredMode, isRunTerminal, terminalOutcome, viewMode]);

  const allDisplayedItems = useMemo(
    () => [...displayedItems, ...recoveryBranchItems],
    [displayedItems, recoveryBranchItems]
  );

  const { nodes, edges } = useMemo(() => {
    const specs = displayedItems.map((item) => item.spec);
    const positions = computeDirectedPositions(specs);

    const maxMainY = Object.values(positions).reduce((m, p) => Math.max(m, p.y), 84);
    const branchY = maxMainY + 176;
    const anchorSourceId = viewMode === "simplified" ? "stage_execute" : "step_runner";
    const anchorTargetId = viewMode === "simplified" ? "stage_verify" : "outcome_validation";
    const startX = Math.max(0, (positions[anchorSourceId]?.x ?? 284) - 80);

    recoveryBranchItems.forEach((item, idx) => {
      positions[item.spec.id] = {
        x: startX + idx * 276,
        y: branchY,
      };
    });

    const flowNodes: Node<PipelineNodeData>[] = allDisplayedItems.map((item) => ({
      id: item.spec.id,
      type: "pipelineNode",
      position: positions[item.spec.id] ?? { x: 0, y: 84 },
      selected: item.spec.id === selectedNodeId,
      data: {
        spec: item.spec,
        status: item.status,
        durationMs: item.durationMs,
      },
    }));

    const flowEdges: Edge[] = [];
    for (let i = 0; i < displayedItems.length - 1; i += 1) {
      const source = displayedItems[i];
      const target = displayedItems[i + 1];
      const sourcePos = positions[source.spec.id] ?? { x: 0, y: 0 };
      const targetPos = positions[target.spec.id] ?? { x: 0, y: 0 };
      const { sourceHandle, targetHandle, edgeType } = pickDirectedEdgeSpec(
        sourcePos,
        targetPos
      );

      const isActive =
        !isRunTerminal && (source.status === "running" || target.status === "running");
      const isSucceeded = source.status === "succeeded";
      const isFailed = source.status === "failed";

      const stroke = isFailed
        ? "var(--status-error)"
        : isActive
          ? "var(--accent)"
          : isSucceeded
            ? "var(--status-success)"
            : "var(--text-muted)";

      const markerId = isFailed
        ? "echo-arrow-error"
        : isActive
          ? "echo-arrow-accent"
          : isSucceeded
            ? "echo-arrow-success"
            : "echo-arrow-muted";

      const strokeWidth = isActive || isSucceeded || isFailed ? 2.25 : 1.75;

      flowEdges.push({
        id: `e_${source.spec.id}_${target.spec.id}`,
        source: source.spec.id,
        target: target.spec.id,
        sourceHandle,
        targetHandle,
        type: edgeType,
        animated: isActive,
        style: { stroke, strokeWidth },
        markerEnd: markerId,
      });
    }

    // Conditional Recovery Branch Edges (rendered only when recovery ran)
    if (recoveryBranchItems.length > 0 && positions[anchorSourceId]) {
      const firstRec = recoveryBranchItems[0];
      const lastRec = recoveryBranchItems[recoveryBranchItems.length - 1];
      const recResolved = recoveryBranchItems.some((r) => r.status === "succeeded");

      flowEdges.push({
        id: `e_recovery_entry_${firstRec.spec.id}`,
        source: anchorSourceId,
        target: firstRec.spec.id,
        sourceHandle: "src-bottom",
        targetHandle: "tgt-top",
        type: "smoothstep",
        label: "On failure",
        labelStyle: {
          fill: "var(--status-warning)",
          fontSize: 10,
          fontWeight: 600,
        },
        labelBgStyle: {
          fill: "var(--bg-surface)",
          stroke: "var(--status-warning-border)",
          strokeWidth: 1,
        },
        labelBgPadding: [6, 3],
        labelBgBorderRadius: 4,
        style: {
          stroke: "var(--status-warning)",
          strokeDasharray: "5 3",
          strokeWidth: 2,
        },
        markerEnd: "echo-arrow-warning",
      });

      for (let i = 0; i < recoveryBranchItems.length - 1; i += 1) {
        const src = recoveryBranchItems[i];
        const tgt = recoveryBranchItems[i + 1];
        const isActive = !isRunTerminal && (src.status === "running" || tgt.status === "running");
        const isDone = src.status === "succeeded";
        const isErr = src.status === "failed";
        const stroke = isErr
          ? "var(--status-error)"
          : isActive
            ? "var(--accent)"
            : isDone
              ? "var(--status-success)"
              : "var(--status-warning)";
        flowEdges.push({
          id: `e_rec_${src.spec.id}_${tgt.spec.id}`,
          source: src.spec.id,
          target: tgt.spec.id,
          sourceHandle: "src-right",
          targetHandle: "tgt-left",
          type: "default",
          animated: isActive,
          style: { stroke, strokeWidth: 2 },
          markerEnd: isErr
            ? "echo-arrow-error"
            : isActive
              ? "echo-arrow-accent"
              : isDone
                ? "echo-arrow-success"
                : "echo-arrow-warning",
        });
      }

      if (recResolved && positions[anchorTargetId]) {
        flowEdges.push({
          id: `e_recovery_resume_${lastRec.spec.id}`,
          source: lastRec.spec.id,
          target: anchorTargetId,
          sourceHandle: "src-top",
          targetHandle: "tgt-bottom",
          type: "smoothstep",
          label: "Resume",
          labelStyle: {
            fill: "var(--status-success)",
            fontSize: 10,
            fontWeight: 600,
          },
          labelBgStyle: {
            fill: "var(--bg-surface)",
            stroke: "var(--status-success-border)",
            strokeWidth: 1,
          },
          labelBgPadding: [6, 3],
          labelBgBorderRadius: 4,
          style: {
            stroke: "var(--status-success)",
            strokeWidth: 2,
          },
          markerEnd: "echo-arrow-success",
        });
      }
    }

    return { nodes: flowNodes, edges: flowEdges };
  }, [allDisplayedItems, displayedItems, recoveryBranchItems, selectedNodeId, viewMode]);

  const selectedItem =
    allDisplayedItems.find((item) => item.spec.id === selectedNodeId) ??
    allDisplayedItems[0] ??
    null;

  return (
    <div
      data-testid="agent-execution-canvas"
      className={cn(
        fullscreen
          ? "fixed inset-4 z-[var(--z-dialog)] flex flex-col rounded-modal border border-border-strong bg-app p-4 shadow-2xl"
          : "grid gap-4",
        !fullscreen && inspectorOpen ? "lg:grid-cols-12" : "grid-cols-1"
      )}
    >
      <div
        className={cn(
          "flex flex-col overflow-hidden rounded-panel border border-border bg-app",
          fullscreen ? "min-h-0 flex-1" : inspectorOpen ? "lg:col-span-8" : "w-full"
        )}
      >
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border bg-surface px-4 py-2.5">
          <div className="flex items-center gap-2.5">
            <span className="text-[13px] font-semibold text-ink-primary">{title}</span>
            {events.length > 0 ? (
              <span className="font-mono text-[11px] text-ink-muted">
                {events.length} update{events.length === 1 ? "" : "s"}
              </span>
            ) : null}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div
              role="group"
              aria-label="Canvas visualization mode"
              className="inline-flex items-center rounded-button border border-border bg-elevated p-0.5"
            >
              {simplifiedSpecs ? (
                <button
                  type="button"
                  onClick={() => setViewMode("simplified")}
                  data-testid="canvas-mode-simplified"
                  className={cn(
                    "rounded-[4px] px-2.5 py-1 text-[11px] font-medium transition-surface",
                    viewMode === "simplified"
                      ? "bg-surface text-ink-primary shadow-sm"
                      : "text-ink-muted hover:text-ink-primary"
                  )}
                >
                  Simplified
                </button>
              ) : null}
              <button
                type="button"
                onClick={() => setViewMode("detailed")}
                data-testid="canvas-mode-detailed"
                className={cn(
                  "rounded-[4px] px-2.5 py-1 text-[11px] font-medium transition-surface",
                  viewMode === "detailed"
                    ? "bg-surface text-ink-primary shadow-sm"
                    : "text-ink-muted hover:text-ink-primary"
                )}
              >
                Detailed Trace
              </button>
              <button
                type="button"
                onClick={() => setViewMode("list")}
                data-testid="canvas-mode-list"
                className={cn(
                  "inline-flex items-center gap-1 rounded-[4px] px-2.5 py-1 text-[11px] font-medium transition-surface",
                  viewMode === "list"
                    ? "bg-surface text-ink-primary shadow-sm"
                    : "text-ink-muted hover:text-ink-primary"
                )}
              >
                <ListTree className="h-3 w-3" aria-hidden="true" />
                <span>List</span>
              </button>
            </div>

            <Button
              variant="outline"
              size="sm"
              className="h-7 px-2.5 text-[12px]"
              onClick={() => setFullscreen((prev) => !prev)}
              aria-label={fullscreen ? "Exit fullscreen canvas" : "Expand canvas fullscreen"}
              data-testid="toggle-fullscreen-btn"
            >
              {fullscreen ? (
                <Minimize2 className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <Maximize2 className="h-3.5 w-3.5" aria-hidden="true" />
              )}
            </Button>

            {!fullscreen ? (
              <Button
                variant="outline"
                size="sm"
                className="h-7 px-2.5 text-[12px]"
                onClick={() => setInspectorOpen((prev) => !prev)}
                data-testid="toggle-inspector-btn"
              >
                {inspectorOpen ? (
                  <>
                    <PanelRightClose className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Hide Inspector</span>
                  </>
                ) : (
                  <>
                    <PanelRightOpen className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Inspector</span>
                  </>
                )}
              </Button>
            ) : null}
          </div>
        </div>

        {viewMode === "list" ? (
          <div
            data-testid="canvas-list-view"
            className="divide-y divide-border overflow-y-auto bg-surface"
          >
            {allDisplayedItems.map((item, idx) => {
              const isSelected = selectedItem?.spec.id === item.spec.id;
              return (
                <button
                  key={item.spec.id}
                  type="button"
                  onClick={() => {
                    setSelectedNodeId(item.spec.id);
                    if (!fullscreen) setInspectorOpen(true);
                  }}
                  className={cn(
                    "flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition-surface hover:bg-hover/60",
                    isSelected && "bg-elevated"
                  )}
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <span className="w-5 font-mono text-[11px] tabular-nums text-ink-muted">
                      {idx + 1}.
                    </span>
                    {item.status === "succeeded" ? (
                      <CheckCircle2 className="h-4 w-4 shrink-0 text-status-success" aria-hidden="true" />
                    ) : item.status === "failed" ? (
                      <XCircle className="h-4 w-4 shrink-0 text-status-error" aria-hidden="true" />
                    ) : item.status === "running" ? (
                      <Loader2 className="h-4 w-4 shrink-0 animate-spin text-accent-text" aria-hidden="true" />
                    ) : item.spec.kind === "agent" ? (
                      <Workflow className="h-4 w-4 shrink-0 text-accent-text" aria-hidden="true" />
                    ) : (
                      <Clock className="h-4 w-4 shrink-0 text-ink-muted" aria-hidden="true" />
                    )}
                    <div className="min-w-0">
                      <p className="text-[13px] font-medium text-ink-primary">
                        {item.spec.label}
                      </p>
                      <p className="text-[12px] text-ink-secondary">{item.spec.role}</p>
                    </div>
                  </div>
                  <div className="flex shrink-0 items-center gap-3 text-[12px] text-ink-muted">
                    {item.durationMs !== null ? (
                      <span className="font-mono tabular-nums">
                        {formatDurationMs(item.durationMs)}
                      </span>
                    ) : null}
                    <span className="capitalize">{item.status}</span>
                  </div>
                </button>
              );
            })}
          </div>
        ) : (
            <div
            className={cn(
              "relative w-full",
              fullscreen
                ? "min-h-0 flex-1"
                : recoveryBranchItems.length > 0
                  ? "h-[460px] sm:h-[500px]"
                  : viewMode === "simplified"
                    ? "h-[300px] sm:h-[320px]"
                    : "h-[400px] sm:h-[440px]"
            )}
          >
            <svg className="pointer-events-none absolute h-0 w-0" aria-hidden="true">
              <defs>
                {ARROW_MARKERS.map((marker) => (
                  <marker
                    key={marker.id}
                    id={marker.id}
                    viewBox="0 0 12 12"
                    refX="10.5"
                    refY="6"
                    markerWidth="12"
                    markerHeight="12"
                    markerUnits="userSpaceOnUse"
                    orient="auto-start-reverse"
                  >
                    <path d="M 1.5 1.75 L 10.5 6 L 1.5 10.25 L 3.8 6 Z" fill={marker.color} />
                  </marker>
                ))}
              </defs>
            </svg>
            <ReactFlow
              nodes={nodes}
              edges={edges}
              nodeTypes={NODE_TYPES}
              onNodeClick={(_event, node) => {
                setSelectedNodeId(node.id);
                if (!fullscreen) setInspectorOpen(true);
              }}
              fitView
              fitViewOptions={{ padding: 0.18, maxZoom: 1.05 }}
              nodesDraggable={false}
              nodesConnectable={false}
              proOptions={{ hideAttribution: true }}
            >
              <Background
                variant={BackgroundVariant.Dots}
                gap={18}
                size={1}
                color="var(--border-primary)"
              />
              <CanvasViewportToolbar viewKey={viewMode} fullscreen={fullscreen} />
            </ReactFlow>
          </div>
        )}
      </div>

      {!fullscreen && inspectorOpen ? (
        <div className="lg:col-span-4">
          <NodeInspectorPanel
            nodeSpec={selectedItem?.spec ?? null}
            status={selectedItem?.status ?? "pending"}
            events={selectedItem?.events ?? []}
            onClose={() => setInspectorOpen(false)}
          />
        </div>
      ) : null}
    </div>
  );
}
