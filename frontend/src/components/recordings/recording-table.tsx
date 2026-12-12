"use client";

import { useState } from "react";
import Link from "next/link";
import { Download, Eye, GitBranch } from "lucide-react";
import { DeleteRecordingDialog } from "@/components/recordings/delete-recording-dialog";
import { StatusIndicator } from "@/components/shared/status-indicator";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useToast } from "@/components/ui/toast";
import { deleteRecordingById, getRecordingById } from "@/services/recordings-service";
import type { RecordingSummary } from "@/types/recording";
import { formatDurationMs, formatTimestamp } from "@/utils/format";

export function RecordingTable({
  recordings,
  onDeleted,
}: {
  recordings: RecordingSummary[];
  onDeleted?: () => Promise<void> | void;
}) {
  const { notify } = useToast();
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [exportingId, setExportingId] = useState<string | null>(null);

  async function handleExport(rec: RecordingSummary) {
    setExportingId(rec.id);
    try {
      const full = await getRecordingById(rec.id);
      const blob = new Blob([JSON.stringify(full, null, 2)], {
        type: "application/json",
      });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `${rec.id}.json`;
      link.click();
      URL.revokeObjectURL(url);
      notify({ title: `Exported ${rec.id}.json`, tone: "success" });
    } catch (err) {
      notify({
        title: "Export failed",
        description: err instanceof Error ? err.message : "Could not fetch recording JSON.",
        tone: "error",
      });
    } finally {
      setExportingId(null);
    }
  }

  async function handleDelete(rec: RecordingSummary) {
    setDeletingId(rec.id);
    try {
      await deleteRecordingById(rec.id);
      notify({ title: `Deleted "${rec.name}"`, tone: "success" });
      await onDeleted?.();
    } catch (err) {
      notify({
        title: "Delete failed",
        description: err instanceof Error ? err.message : "Could not delete recording.",
        tone: "error",
      });
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <div className="overflow-hidden rounded-panel border border-border bg-surface">
      <Table>
        <TableHeader>
          <TableRow className="hover:bg-transparent">
            <TableHead>Demonstration</TableHead>
            <TableHead>Website</TableHead>
            <TableHead>Actions</TableHead>
            <TableHead>Duration</TableHead>
            <TableHead>Created</TableHead>
            <TableHead>Status</TableHead>
            <TableHead className="text-right">Workflow</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {recordings.map((rec) => {
            let host = rec.authorized_origin;
            try {
              host = new URL(rec.authorized_origin).host;
            } catch {
              // preserve full origin if unparseable
            }
            return (
              <TableRow key={rec.id}>
                <TableCell>
                  <Link
                    href={`/recordings/${encodeURIComponent(rec.id)}`}
                    className="block font-medium text-ink-primary transition-surface hover:text-accent-text"
                  >
                    {rec.name}
                  </Link>
                  <span className="text-[11px] text-ink-muted">
                    {rec.description || "Browser demonstration"}
                  </span>
                </TableCell>
                <TableCell className="text-[13px] text-ink-secondary">{host}</TableCell>
                <TableCell className="text-[13px] tabular-nums text-ink-primary">
                  {rec.event_count}
                </TableCell>
                <TableCell className="text-[13px] tabular-nums text-ink-secondary">
                  {formatDurationMs(rec.duration_ms)}
                </TableCell>
                <TableCell className="text-[12px] tabular-nums text-ink-secondary">
                  {formatTimestamp(rec.created_at)}
                </TableCell>
                <TableCell>
                  <StatusIndicator status={rec.status} />
                </TableCell>
                <TableCell>
                  <div className="flex items-center justify-end gap-1">
                    <Button variant="ghost" size="icon" asChild aria-label={`View ${rec.name}`}>
                      <Link href={`/recordings/${encodeURIComponent(rec.id)}`}>
                        <Eye className="h-4 w-4" aria-hidden="true" />
                      </Link>
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label={`Export ${rec.name} JSON`}
                      disabled={exportingId === rec.id}
                      onClick={() => void handleExport(rec)}
                    >
                      <Download className="h-4 w-4" aria-hidden="true" />
                    </Button>
                    <DeleteRecordingDialog
                      recordingName={rec.name}
                      deleting={deletingId === rec.id}
                      onConfirmDelete={() => handleDelete(rec)}
                      iconOnly
                    />
                    <Button size="sm" asChild className="ml-1">
                      <Link href={`/recordings/${encodeURIComponent(rec.id)}?action=build`}>
                        <GitBranch className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>Create Workflow</span>
                      </Link>
                    </Button>
                  </div>
                </TableCell>
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
    </div>
  );
}
