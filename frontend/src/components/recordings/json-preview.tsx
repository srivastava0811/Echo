"use client";

import { JsonViewer } from "@/components/shared/json-viewer";

export function JsonPreview({
  data,
  filename,
}: {
  data: unknown;
  filename?: string;
}) {
  return (
    <JsonViewer
      data={data}
      filename={filename}
      title="Structured RecordingSession JSON"
    />
  );
}
