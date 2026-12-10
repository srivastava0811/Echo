import { AlertCircle, CheckCircle2, Clock, Loader2, PauseCircle, Radio } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { RecordingStatus } from "@/types/recording";

const STATUS_MAP: Record<
  RecordingStatus,
  {
    label: string;
    variant: "default" | "success" | "warning" | "destructive" | "info" | "secondary";
    icon: React.ComponentType<{ className?: string }>;
  }
> = {
  idle: { label: "Idle", variant: "secondary", icon: Clock },
  recording: { label: "Recording", variant: "destructive", icon: Radio },
  paused: { label: "Paused", variant: "warning", icon: PauseCircle },
  processing: { label: "Processing", variant: "info", icon: Loader2 },
  completed: { label: "Completed", variant: "success", icon: CheckCircle2 },
  error: { label: "Error", variant: "destructive", icon: AlertCircle },
};

export function StatusIndicator({ status }: { status: RecordingStatus }) {
  const cfg = STATUS_MAP[status] || STATUS_MAP.idle;
  const Icon = cfg.icon;
  return (
    <Badge variant={cfg.variant}>
      <Icon
        className={status === "processing" ? "h-3 w-3 animate-spin" : "h-3 w-3"}
        aria-hidden="true"
      />
      <span>{cfg.label}</span>
    </Badge>
  );
}
