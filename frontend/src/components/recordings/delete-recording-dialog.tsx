"use client";

import { useState } from "react";
import { Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";

export function DeleteRecordingDialog({
  recordingName,
  deleting,
  onConfirmDelete,
  iconOnly = false,
}: {
  recordingName: string;
  deleting: boolean;
  onConfirmDelete: () => Promise<void>;
  iconOnly?: boolean;
}) {
  const [open, setOpen] = useState(false);

  async function handleConfirm() {
    await onConfirmDelete();
    setOpen(false);
  }

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        {iconOnly ? (
          <Button
            variant="ghost"
            size="icon"
            aria-label={`Delete ${recordingName}`}
            className="text-ink-muted hover:text-status-error"
          >
            <Trash2 className="h-4 w-4" aria-hidden="true" />
          </Button>
        ) : (
          <Button variant="destructive" size="sm">
            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Delete Recording</span>
          </Button>
        )}
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Delete recording permanently?</DialogTitle>
          <DialogDescription>
            This removes{" "}
            <span className="font-medium text-ink-primary">{recordingName}</span>{" "}
            from the local Echo repository. This action cannot be undone.
          </DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <DialogClose asChild>
            <Button variant="outline" disabled={deleting}>
              Cancel
            </Button>
          </DialogClose>
          <Button
            variant="destructive"
            disabled={deleting}
            onClick={() => void handleConfirm()}
          >
            {deleting ? "Deleting..." : "Confirm Delete"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
