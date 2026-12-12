import type { PipelineNodeDefinition } from "@/types/events";

export type HandleSide = "top" | "right" | "bottom" | "left";

export const NODE_WIDTH = 224;
export const NODE_HEIGHT = 96;

const HANDLE_SIDES: HandleSide[] = ["top", "right", "bottom", "left"];

export interface NodePlacement {
  x: number;
  y: number;
}

export function getSideAnchor(
  pos: NodePlacement,
  side: HandleSide
): { x: number; y: number } {
  switch (side) {
    case "top":
      return { x: pos.x + NODE_WIDTH / 2, y: pos.y };
    case "right":
      return { x: pos.x + NODE_WIDTH, y: pos.y + NODE_HEIGHT / 2 };
    case "bottom":
      return { x: pos.x + NODE_WIDTH / 2, y: pos.y + NODE_HEIGHT };
    case "left":
      return { x: pos.x, y: pos.y + NODE_HEIGHT / 2 };
  }
}

export function pickShortestHandles(
  sourcePos: NodePlacement,
  targetPos: NodePlacement
): { sourceHandle: string; targetHandle: string } {
  let bestSource: HandleSide = "right";
  let bestTarget: HandleSide = "left";
  let bestDistSq = Number.POSITIVE_INFINITY;

  for (const sSide of HANDLE_SIDES) {
    const sPt = getSideAnchor(sourcePos, sSide);
    for (const tSide of HANDLE_SIDES) {
      const tPt = getSideAnchor(targetPos, tSide);
      const dx = tPt.x - sPt.x;
      const dy = tPt.y - sPt.y;
      const distSq = dx * dx + dy * dy;
      if (distSq < bestDistSq) {
        bestDistSq = distSq;
        bestSource = sSide;
        bestTarget = tSide;
      }
    }
  }

  return {
    sourceHandle: `src-${bestSource}`,
    targetHandle: `tgt-${bestTarget}`,
  };
}

/**
 * Deterministic left-to-right directed graph placement.
 * - Up to 5 nodes: single crisp left-to-right row.
 * - More than 5 nodes (Detailed Trace): two left-to-right rows so reading
 *   direction stays consistently left-to-right without reversing snakes.
 */
export function computeDirectedPositions(
  specs: PipelineNodeDefinition[]
): Record<string, NodePlacement> {
  const placements: Record<string, NodePlacement> = {};
  const colStep = 284;

  if (specs.length <= 5) {
    specs.forEach((spec, idx) => {
      placements[spec.id] = {
        x: idx * colStep,
        y: 84,
      };
    });
    return placements;
  }

  const topCount = Math.ceil(specs.length / 2);
  const bottomCount = specs.length - topCount;
  const bottomOffsetX = ((topCount - bottomCount) * colStep) / 2;

  specs.forEach((spec, idx) => {
    if (idx < topCount) {
      placements[spec.id] = {
        x: idx * colStep,
        y: 36,
      };
    } else {
      const col = idx - topCount;
      placements[spec.id] = {
        x: col * colStep + bottomOffsetX,
        y: 212,
      };
    }
  });

  return placements;
}

export function pickDirectedEdgeSpec(
  sourcePos: NodePlacement,
  targetPos: NodePlacement
): {
  sourceHandle: string;
  targetHandle: string;
  edgeType: "default" | "smoothstep";
} {
  // Consistent L->R flow within a row uses smooth Bezier curves
  if (Math.abs(sourcePos.y - targetPos.y) < 16 && targetPos.x > sourcePos.x) {
    return {
      sourceHandle: "src-right",
      targetHandle: "tgt-left",
      edgeType: "default",
    };
  }
  // Row-to-row transition drops cleanly from bottom of row 1 to top of row 2
  if (targetPos.y > sourcePos.y + 16) {
    return {
      sourceHandle: "src-bottom",
      targetHandle: "tgt-top",
      edgeType: "smoothstep",
    };
  }
  const shortest = pickShortestHandles(sourcePos, targetPos);
  return {
    ...shortest,
    edgeType: "smoothstep",
  };
}
