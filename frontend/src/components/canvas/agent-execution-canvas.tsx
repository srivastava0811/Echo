"use client";

import { useEffect, useMemo, useState } from "react";
import { PanelRightClose, PanelRightOpen, Shuffle } from "lucide-react";
import {
  Background,
  BackgroundVariant,
  Controls,
  MarkerType,
  ReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import {
  type CanvasLayoutId,
  computeNodePositions,
  getLayoutMeta,
  getNextLayout,
  pickLayoutForSeed,
} from "@/components/canvas/canvas-layouts";
import { NodeInspectorPanel } from "@/components/canvas/node-inspector-panel";
import {
  PipelineNode,
  type CanvasNodeStatus,
  type PipelineNodeData,
} from "@/components/canvas/pipeline-node";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { ExecutionEvent, PipelineNodeDefinition } from "@/types/events";

const NODE_TYPES = {
  pipelineNode: PipelineNode,
};

function deriveNodeStatus(
  spec: PipelineNodeDefinition,
  nodeEvents: ExecutionEvent[]
): CanvasNodeStatus {
  if (spec.phase === "phase3" && nodeEvents.length === 0) {
    return "future";
  }
  if (nodeEvents.length === 0) {
    return "pending";
  }
  const latest = nodeEvents[nodeEvents.length - 1];
  const st = latest.status.toLowerCase();
  if (st === "running" || st === "retrying") return "running";
  if (st === "failed" || st === "error") return "failed";
  if (st === "waiting") return "waiting";
  if (st === "cancelled") return "cancelled";
  if (st === "skipped") return "skipped";
  if (st === "succeeded" || st === "completed") return "succeeded";
  return "pending";
}

export function AgentExecutionCanvas({
  title,
  nodeSpecs,
  events,
  layoutSeed,
}: {
  title: string;
  nodeSpecs: PipelineNodeDefinition[];
  events: ExecutionEvent[];
  layoutSeed?: string;
}) {
  const [selectedNodeId, setSelectedNodeId] = useState<string>(
    nodeSpecs[0]?.id ?? "recording_input"
  );
  const [inspectorOpen, setInspectorOpen] = useState(false);
  const [manualLayout, setManualLayout] = useState<CanvasLayoutId | null>(null);

  useEffect(() => {
    setManualLayout(null);
  }, [layoutSeed]);

  const activeLayout = manualLayout ?? pickLayoutForSeed(layoutSeed ?? title);
  const layoutMeta = getLayoutMeta(activeLayout);

  const eventsByNode = useMemo(() => {
    const grouped: Record<string, ExecutionEvent[]> = {};
    for (const evt of events) {
      if (!grouped[evt.node_id]) grouped[evt.node_id] = [];
      grouped[evt.node_id].push(evt);
    }
    return grouped;
  }, [events]);

  const { nodes, edges } = useMemo(() => {
    const positions = computeNodePositions(nodeSpecs, activeLayout);

    const flowNodes: Node<PipelineNodeData>[] = nodeSpecs.map((spec) => {
      const nodeEvents = eventsByNode[spec.id] ?? [];
      const status = deriveNodeStatus(spec, nodeEvents);
      const latest = nodeEvents[nodeEvents.length - 1];
      const completedEvt = [...nodeEvents]
        .reverse()
        .find((e) => e.duration_ms != null || typeof e.metadata?.model === "string");
      const placement = positions[spec.id];

      return {
        id: spec.id,
        type: "pipelineNode",
        position: placement ? { x: placement.x, y: placement.y } : { x: 0, y: 0 },
        targetPosition: placement?.targetPosition,
        sourcePosition: placement?.sourcePosition,
        selected: spec.id === selectedNodeId,
        data: {
          spec,
          status,
          durationMs: completedEvt?.duration_ms ?? latest?.duration_ms ?? null,
          modelName:
            typeof completedEvt?.metadata?.model === "string"
              ? completedEvt.metadata.model
              : null,
          summaryMessage: latest?.message ?? null,
          eventCount: nodeEvents.length,
          targetPosition: placement?.targetPosition,
          sourcePosition: placement?.sourcePosition,
        },
      };
    });

    const activeSpecs = nodeSpecs.filter((s) => s.phase !== "phase3");
    const flowEdges: Edge[] = [];
    for (let i = 0; i < activeSpecs.length - 1; i += 1) {
      const source = activeSpecs[i];
      const target = activeSpecs[i + 1];
      const sourceStatus = deriveNodeStatus(source, eventsByNode[source.id] ?? []);
      const stroke =
        sourceStatus === "succeeded"
          ? "var(--status-success)"
          : sourceStatus === "failed"
            ? "var(--status-error)"
            : sourceStatus === "running"
              ? "var(--accent)"
              : "var(--text-muted)";
      const strokeWidth =
        sourceStatus === "running" || sourceStatus === "succeeded" ? 3 : 2.5;

      flowEdges.push({
        id: `e_${source.id}_${target.id}`,
        source: source.id,
        target: target.id,
        type: layoutMeta.edgeType,
        animated: sourceStatus === "running",
        label: String(i + 1),
        labelStyle: {
          fill: "var(--text-primary)",
          fontSize: 10,
          fontWeight: 600,
          fontFamily: "var(--font-geist-mono), monospace",
        },
        labelBgStyle: {
          fill: "var(--bg-elevated)",
          fillOpacity: 0.95,
          stroke: stroke,
          strokeWidth: 1,
        },
        labelBgPadding: [5, 2],
        labelBgBorderRadius: 4,
        style: { stroke, strokeWidth },
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: stroke,
          width: 18,
          height: 18,
        },
      });
    }

    // Connect conditional Phase 3 standby nodes with dashed edges from outcome_validation
    const outcomeNode = nodeSpecs.find((s) => s.id === "outcome_validation");
    if (outcomeNode) {
      for (const futureSpec of nodeSpecs.filter((s) => s.phase === "phase3")) {
        flowEdges.push({
          id: `e_future_${outcomeNode.id}_${futureSpec.id}`,
          source: outcomeNode.id,
          target: futureSpec.id,
          type: layoutMeta.edgeType,
          style: {
            stroke: "var(--text-muted)",
            strokeDasharray: "6 4",
            strokeWidth: 2,
          },
          markerEnd: {
            type: MarkerType.ArrowClosed,
            color: "var(--text-muted)",
            width: 16,
            height: 16,
          },
        });
      }
    }

    return { nodes: flowNodes, edges: flowEdges };
  }, [activeLayout, eventsByNode, layoutMeta.edgeType, nodeSpecs, selectedNodeId]);

  const selectedSpec =
    nodeSpecs.find((s) => s.id === selectedNodeId) ?? nodeSpecs[0] ?? null;
  const selectedEvents = selectedSpec ? (eventsByNode[selectedSpec.id] ?? []) : [];
  const selectedStatus = selectedSpec
    ? deriveNodeStatus(selectedSpec, selectedEvents)
    : "pending";

  return (
    <div
      data-testid="agent-execution-canvas"
      className={cn("grid gap-4", inspectorOpen ? "lg:grid-cols-12" : "grid-cols-1")}
    >
      <div
        className={cn(
          "overflow-hidden rounded-panel border border-border bg-app",
          inspectorOpen ? "lg:col-span-8" : "w-full"
        )}
      >
        <div className="flex items-center justify-between border-b border-border bg-surface px-4 py-2.5">
          <span className="text-[13px] font-semibold text-ink-primary">{title}</span>
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-[11px] text-ink-muted">
              {events.length} event{events.length === 1 ? "" : "s"} observed
            </span>
            <Button
              variant="outline"
              size="sm"
              className="h-7 px-2.5 text-[12px]"
              onClick={() => setManualLayout(getNextLayout(activeLayout))}
              data-testid="cycle-layout-btn"
            >
              <Shuffle className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{layoutMeta.label}</span>
            </Button>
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
          </div>
        </div>

        <div className="h-[540px] w-full lg:h-[600px]">
          <ReactFlow
            key={activeLayout}
            nodes={nodes}
            edges={edges}
            nodeTypes={NODE_TYPES}
            onNodeClick={(_event, node) => {
              setSelectedNodeId(node.id);
              setInspectorOpen(true);
            }}
            fitView
            fitViewOptions={{ padding: 0.16 }}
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
            <Controls
              showInteractive={false}
              className="!border-border !bg-surface !text-ink-primary"
            />
          </ReactFlow>
        </div>
      </div>

      {inspectorOpen ? (
        <div className="lg:col-span-4">
          <NodeInspectorPanel
            nodeSpec={selectedSpec}
            status={selectedStatus}
            events={selectedEvents}
            onClose={() => setInspectorOpen(false)}
          />
        </div>
      ) : null}
    </div>
  );
}
