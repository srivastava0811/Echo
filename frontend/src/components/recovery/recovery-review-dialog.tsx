"use client";

import { AlertTriangle, CheckCircle2, Shield, XCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import type { PendingRecoveryApproval } from "@/types/phase3";

export function RecoveryReviewDialog({
  pending,
  submitting,
  onDecision,
}: {
  pending: PendingRecoveryApproval | null;
  submitting: boolean;
  onDecision: (decision: "approve" | "reject" | "cancel") => void;
}) {
  if (!pending) return null;

  return (
    <Dialog open={Boolean(pending)}>
      <DialogContent className="max-w-lg" data-testid="recovery-approval-dialog">
        <DialogHeader>
          <div className="flex items-center gap-2 text-status-warning">
            <AlertTriangle className="h-4 w-4" aria-hidden="true" />
            <span className="text-[12px] font-semibold uppercase tracking-wide">
              Recovery Review Required
            </span>
          </div>
          <DialogTitle className="mt-1">
            Confirm replacement for &quot;{pending.step_name}&quot;
          </DialogTitle>
          <DialogDescription>
            Echo detected a website change and identified a candidate replacement that requires your approval before continuing.
          </DialogDescription>
        </DialogHeader>

        <div className="mt-4 space-y-3 text-[13px]">
          <div className="rounded-button border border-border bg-app p-3">
            <p className="text-[11px] font-medium text-ink-muted">Original intended action</p>
            <p className="mt-0.5 text-ink-primary">{pending.original_intent}</p>
            <p className="mt-1.5 text-[12px] text-status-error">{pending.failure_reason}</p>
          </div>

          <div className="rounded-button border border-[var(--accent-border)] bg-[var(--accent-subtle)] p-3">
            <p className="text-[11px] font-medium text-accent-text">Proposed replacement</p>
            <p className="mt-0.5 font-semibold text-ink-primary">
              {pending.candidate_label}
            </p>
            <p className="mt-1 text-[12px] text-ink-secondary">{pending.explanation}</p>
            <p className="mt-1.5 font-mono text-[11px] text-ink-muted">
              locator: {pending.proposed_locator}
            </p>
          </div>

          {pending.uncertainty ? (
            <div className="rounded-button border border-[var(--status-warning-border)] bg-[var(--status-warning-bg)] p-3 text-[12px] text-ink-primary">
              <strong>Why review was requested:</strong> {pending.uncertainty}
            </div>
          ) : null}

          <div className="flex items-center gap-2 text-[12px] text-ink-muted">
            <Shield className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>
              Restricted to authorized origin(s):{" "}
              <span className="font-mono text-ink-secondary">
                {pending.allowed_origins.join(", ")}
              </span>
            </span>
          </div>
        </div>

        <DialogFooter className="flex-wrap gap-2">
          <Button
            variant="ghost"
            size="sm"
            disabled={submitting}
            onClick={() => onDecision("cancel")}
            data-testid="recovery-cancel-btn"
          >
            Cancel Execution
          </Button>
          <Button
            variant="outline"
            size="sm"
            disabled={submitting}
            onClick={() => onDecision("reject")}
            data-testid="recovery-reject-btn"
          >
            <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Reject</span>
          </Button>
          <Button
            size="sm"
            disabled={submitting}
            onClick={() => onDecision("approve")}
            data-testid="recovery-approve-btn"
          >
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Approve Recovery</span>
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
