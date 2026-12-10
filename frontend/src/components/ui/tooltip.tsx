"use client";

import * as React from "react";
import { cn } from "@/lib/utils";

export function Tooltip({
  label,
  side = "right",
  disabled = false,
  children,
}: {
  label: string;
  side?: "right" | "bottom" | "top";
  disabled?: boolean;
  children: React.ReactNode;
}) {
  const [visible, setVisible] = React.useState(false);

  if (disabled) {
    return <>{children}</>;
  }

  return (
    <div
      className="relative inline-flex"
      onMouseEnter={() => setVisible(true)}
      onMouseLeave={() => setVisible(false)}
      onFocus={() => setVisible(true)}
      onBlur={() => setVisible(false)}
    >
      {children}
      {visible ? (
        <span
          role="tooltip"
          className={cn(
            "glass-popover pointer-events-none absolute z-[var(--z-tooltip)] whitespace-nowrap rounded-button border border-border-strong px-2.5 py-1 text-[12px] font-medium text-ink-primary",
            side === "right" && "left-full top-1/2 ml-2 -translate-y-1/2",
            side === "bottom" && "left-1/2 top-full mt-2 -translate-x-1/2",
            side === "top" && "bottom-full left-1/2 mb-2 -translate-x-1/2"
          )}
        >
          {label}
        </span>
      ) : null}
    </div>
  );
}
