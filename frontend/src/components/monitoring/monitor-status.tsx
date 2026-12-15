"use client";

import {
  AlertTriangle,
  CheckCircle2,
  Loader2,
  PauseCircle,
  ShieldAlert,
  Slash,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { MonitorActivityStatus, MonitorLifecycleStatus } from "@/types/phase4";

export function MonitorStatusBadge({
  lifecycle,
  activity = "idle",
}: {
  lifecycle: MonitorLifecycleStatus;
  activity?: MonitorActivityStatus;
}) {
  if (activity && activity !== "idle") {
    return (
      <Badge variant="default" className="gap-1">
        <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" />
        <span className="capitalize">{activity.replaceAll("_", " ")}</span>
      </Badge>
    );
  }

  switch (lifecycle) {
    case "active":
      return (
        <Badge variant="success" className="gap-1">
          <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
          <span>Active</span>
        </Badge>
      );
    case "paused":
      return (
        <Badge variant="secondary" className="gap-1">
          <PauseCircle className="h-3 w-3" aria-hidden="true" />
          <span>Paused</span>
        </Badge>
      );
    case "completed":
      return (
        <Badge variant="info" className="gap-1">
          <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
          <span>Completed</span>
        </Badge>
      );
    case "requires_review":
      return (
        <Badge variant="warning" className="gap-1">
          <ShieldAlert className="h-3 w-3" aria-hidden="true" />
          <span>Review required</span>
        </Badge>
      );
    case "requires_attention":
      return (
        <Badge variant="destructive" className="gap-1">
          <AlertTriangle className="h-3 w-3" aria-hidden="true" />
          <span>Requires attention</span>
        </Badge>
      );
    default:
      return (
        <Badge variant="secondary" className="gap-1">
          <Slash className="h-3 w-3" aria-hidden="true" />
          <span>Disabled</span>
        </Badge>
      );
  }
}
