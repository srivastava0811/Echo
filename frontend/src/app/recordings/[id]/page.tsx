"use client";

import { useParams } from "next/navigation";
import { RecordingDetailView } from "@/components/recordings/recording-detail-view";

export default function RecordingDetailPage() {
  const params = useParams<{ id: string }>();
  const recordingId = decodeURIComponent(params.id || "");
  return <RecordingDetailView recordingId={recordingId} />;
}
