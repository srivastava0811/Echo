import { StatusIndicator } from "@/components/shared/status-indicator";
import type { RecordingStatus } from "@/types/recording";

export function RecordingStatusBadge({ status }: { status: RecordingStatus }) {
  return <StatusIndicator status={status} />;
}
