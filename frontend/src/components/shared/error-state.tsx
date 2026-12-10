import { AlertTriangle, RotateCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export function ErrorState({
  title = "Unable to load data",
  message,
  troubleshooting,
  onRetry,
  className,
}: {
  title?: string;
  message: string;
  troubleshooting?: string;
  onRetry?: () => void;
  className?: string;
}) {
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-col justify-between gap-4 rounded-panel border border-[var(--status-error-border)] bg-[var(--status-error-bg)] p-4 sm:flex-row sm:items-center",
        className
      )}
    >
      <div className="flex items-start gap-3">
        <AlertTriangle
          className="mt-0.5 h-4 w-4 shrink-0 text-status-error"
          aria-hidden="true"
        />
        <div>
          <p className="text-[14px] font-semibold text-ink-primary">{title}</p>
          <p className="mt-0.5 text-[13px] text-ink-secondary">{message}</p>
          {troubleshooting ? (
            <p className="mt-1 text-[12px] text-ink-muted">{troubleshooting}</p>
          ) : null}
        </div>
      </div>
      {onRetry ? (
        <Button variant="outline" size="sm" onClick={onRetry} className="shrink-0">
          <RotateCw className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Retry</span>
        </Button>
      ) : null}
    </div>
  );
}
