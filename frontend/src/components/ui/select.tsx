import * as React from "react";
import { ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";

const Select = React.forwardRef<
  HTMLSelectElement,
  React.SelectHTMLAttributes<HTMLSelectElement>
>(({ className, children, ...props }, ref) => {
  return (
    <div className="relative inline-flex items-center">
      <select
        ref={ref}
        className={cn(
          "h-9 w-full appearance-none rounded-input border border-border bg-surface pl-3 pr-8 text-[13px] text-ink-primary transition-surface hover:border-border-strong focus-visible:border-accent focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-50",
          className
        )}
        {...props}
      >
        {children}
      </select>
      <ChevronDown
        className="pointer-events-none absolute right-2.5 h-3.5 w-3.5 text-ink-muted"
        aria-hidden="true"
      />
    </div>
  );
});
Select.displayName = "Select";

export { Select };
