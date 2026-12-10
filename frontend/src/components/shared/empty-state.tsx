import { cn } from "@/lib/utils";

export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
  className,
}: {
  icon?: React.ComponentType<{ className?: string }>;
  title: string;
  description: string;
  action?: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-panel border border-dashed border-border bg-surface px-6 py-12 text-center",
        className
      )}
    >
      {Icon ? (
        <div className="mb-3 flex h-9 w-9 items-center justify-center rounded-button border border-border bg-elevated text-ink-secondary">
          <Icon className="h-4 w-4" aria-hidden="true" />
        </div>
      ) : null}
      <h2 className="text-[15px] font-semibold text-ink-primary">{title}</h2>
      <p className="mt-1 max-w-md text-[13px] text-ink-secondary">{description}</p>
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}
