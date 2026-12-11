import { Position } from "@xyflow/react";
import type { PipelineNodeDefinition } from "@/types/events";

export type CanvasLayoutId = "cascade" | "serpentine" | "chevron" | "hub";

export interface CanvasLayoutMeta {
  id: CanvasLayoutId;
  label: string;
  edgeType: "default" | "smoothstep";
}

export interface NodePlacement {
  x: number;
  y: number;
  targetPosition: Position;
  sourcePosition: Position;
}

export const CANVAS_LAYOUTS: CanvasLayoutMeta[] = [
  { id: "serpentine", label: "S-Curve Snake", edgeType: "smoothstep" },
  { id: "cascade", label: "Compact Wave", edgeType: "default" },
  { id: "chevron", label: "Diamond Loop", edgeType: "default" },
  { id: "hub", label: "Horseshoe Arc", edgeType: "default" },
];

export function pickLayoutForSeed(seed?: string): CanvasLayoutId {
  if (!seed) return "serpentine";
  let hash = 5381;
  for (let i = 0; i < seed.length; i += 1) {
    hash = (hash * 33) ^ seed.charCodeAt(i);
  }
  const idx = Math.abs(hash) % CANVAS_LAYOUTS.length;
  return CANVAS_LAYOUTS[idx].id;
}

export function getNextLayout(current: CanvasLayoutId): CanvasLayoutId {
  const idx = CANVAS_LAYOUTS.findIndex((item) => item.id === current);
  return CANVAS_LAYOUTS[(idx + 1) % CANVAS_LAYOUTS.length].id;
}

export function getLayoutMeta(id: CanvasLayoutId): CanvasLayoutMeta {
  return CANVAS_LAYOUTS.find((item) => item.id === id) ?? CANVAS_LAYOUTS[0];
}

export function computeNodePositions(
  specs: PipelineNodeDefinition[],
  layout: CanvasLayoutId
): Record<string, NodePlacement> {
  const placements: Record<string, NodePlacement> = {};
  const active = specs.filter((s) => s.phase !== "phase3");
  const future = specs.filter((s) => s.phase === "phase3");

  if (layout === "serpentine") {
    // Compact 3-column boustrophedon S-Curve Snake (~810px wide)
    const rowSize = 3;
    active.forEach((spec, idx) => {
      const row = Math.floor(idx / rowSize);
      const posInRow = idx % rowSize;
      const reversed = row % 2 === 1;
      const col = reversed ? rowSize - 1 - posInRow : posInRow;
      const isRowStart = posInRow === 0;
      const isRowEnd = posInRow === rowSize - 1;

      const targetPosition =
        row > 0 && isRowStart
          ? Position.Top
          : reversed
            ? Position.Right
            : Position.Left;
      const sourcePosition = isRowEnd
        ? Position.Bottom
        : reversed
          ? Position.Left
          : Position.Right;

      placements[spec.id] = {
        x: col * 290,
        y: row * 170,
        targetPosition,
        sourcePosition,
      };
    });

    const anchor = placements.outcome_validation;
    future.forEach((spec, idx) => {
      placements[spec.id] = {
        x: (anchor?.x ?? 0) - 295,
        y: (anchor?.y ?? 170) - 55 + idx * 140,
        targetPosition: Position.Right,
        sourcePosition: Position.Right,
      };
    });
    return placements;
  }

  if (layout === "cascade") {
    // 2-band sinusoidal Compact Wave (~1,150px wide)
    const split = Math.ceil(active.length / 2); // 5 on top, 4 on bottom
    active.forEach((spec, idx) => {
      if (idx < split) {
        const waveY = Math.round(Math.sin(idx * 1.1) * 44);
        placements[spec.id] = {
          x: idx * 265,
          y: 44 + waveY,
          targetPosition: Position.Left,
          sourcePosition: idx === split - 1 ? Position.Bottom : Position.Right,
        };
      } else {
        const bottomIdx = idx - split;
        const revCol = split - 1 - bottomIdx;
        const waveY = Math.round(Math.sin(revCol * 1.1) * 40);
        placements[spec.id] = {
          x: revCol * 265,
          y: 235 + waveY,
          targetPosition: bottomIdx === 0 ? Position.Top : Position.Right,
          sourcePosition: Position.Left,
        };
      }
    });

    const anchor = placements.outcome_validation;
    future.forEach((spec, idx) => {
      placements[spec.id] = {
        x: (anchor?.x ?? 1060) + 275,
        y: (anchor?.y ?? 235) - 65 + idx * 140,
        targetPosition: Position.Left,
        sourcePosition: Position.Right,
      };
    });
    return placements;
  }

  if (layout === "chevron") {
    // Diamond Loop: upper ridge L->R, right apex Top->Bottom, lower ridge R->L
    const upperCoords = [
      { x: 0, y: 145 },
      { x: 260, y: 55 },
      { x: 520, y: 0 },
      { x: 780, y: 55 },
    ];
    const apexCoord = { x: 950, y: 175 };
    const lowerCoords = [
      { x: 780, y: 295 },
      { x: 520, y: 350 },
      { x: 260, y: 295 },
      { x: 0, y: 295 },
    ];

    active.forEach((spec, idx) => {
      if (idx < 4) {
        const pt = upperCoords[idx];
        placements[spec.id] = {
          x: pt.x,
          y: pt.y,
          targetPosition: Position.Left,
          sourcePosition: Position.Right,
        };
      } else if (idx === 4) {
        placements[spec.id] = {
          x: apexCoord.x,
          y: apexCoord.y,
          targetPosition: Position.Top,
          sourcePosition: Position.Bottom,
        };
      } else {
        const lowIdx = idx - 5;
        const pt = lowerCoords[lowIdx] ?? { x: Math.max(0, 780 - lowIdx * 260), y: 295 };
        placements[spec.id] = {
          x: pt.x,
          y: pt.y,
          targetPosition: lowIdx === 0 ? Position.Right : Position.Right,
          sourcePosition: Position.Left,
        };
      }
    });

    const anchor = placements.outcome_validation;
    future.forEach((spec, idx) => {
      placements[spec.id] = {
        x: (anchor?.x ?? 780) + idx * 265,
        y: (anchor?.y ?? 295) + 170,
        targetPosition: Position.Top,
        sourcePosition: Position.Right,
      };
    });
    return placements;
  }

  // "hub": Horseshoe Arc (~1,080px wide)
  const topArc = [
    { x: 0, y: 50 },
    { x: 260, y: 0 },
    { x: 520, y: 0 },
    { x: 780, y: 50 },
  ];
  const bend = { x: 960, y: 175 };
  const bottomArc = [
    { x: 780, y: 300 },
    { x: 520, y: 350 },
    { x: 260, y: 350 },
    { x: 0, y: 300 },
  ];

  active.forEach((spec, idx) => {
    if (idx < 4) {
      const pt = topArc[idx];
      placements[spec.id] = {
        x: pt.x,
        y: pt.y,
        targetPosition: Position.Left,
        sourcePosition: Position.Right,
      };
    } else if (idx === 4) {
      placements[spec.id] = {
        x: bend.x,
        y: bend.y,
        targetPosition: Position.Top,
        sourcePosition: Position.Bottom,
      };
    } else {
      const bIdx = idx - 5;
      const pt = bottomArc[bIdx] ?? { x: Math.max(0, 780 - bIdx * 260), y: 300 };
      placements[spec.id] = {
        x: pt.x,
        y: pt.y,
        targetPosition: Position.Right,
        sourcePosition: Position.Left,
      };
    }
  });

  const anchor = placements.outcome_validation;
  future.forEach((spec, idx) => {
    placements[spec.id] = {
      x: (anchor?.x ?? 780) + idx * 265,
      y: (anchor?.y ?? 300) + 170,
      targetPosition: Position.Top,
      sourcePosition: Position.Right,
    };
  });
  return placements;
}
