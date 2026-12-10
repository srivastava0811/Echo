import { cn } from "@/lib/utils";

export interface EchoLogoProps {
  variant?: "auto" | "dark" | "light" | "mono";
  showWordmark?: boolean;
  size?: "sm" | "md" | "lg";
  className?: string;
}

const SIZE_MAP = {
  sm: { icon: 22, text: "text-[14px]" },
  md: { icon: 26, text: "text-[15px]" },
  lg: { icon: 32, text: "text-[17px]" },
};

export function EchoLogo({
  variant = "auto",
  showWordmark = true,
  size = "md",
  className,
}: EchoLogoProps) {
  const dims = SIZE_MAP[size];

  const markColors =
    variant === "mono"
      ? {
          bg: "currentColor",
          bgOpacity: "0.08",
          border: "currentColor",
          borderOpacity: "0.28",
          node: "currentColor",
          arc: "currentColor",
        }
      : variant === "light"
        ? {
            bg: "#FFFFFF",
            bgOpacity: "1",
            border: "#DDDDE5",
            borderOpacity: "1",
            node: "#7C3AED",
            arc: "#18181B",
          }
        : variant === "dark"
          ? {
              bg: "#141419",
              bgOpacity: "1",
              border: "#2B2B35",
              borderOpacity: "1",
              node: "#8B5CF6",
              arc: "#F4F4F5",
            }
          : {
              bg: "var(--bg-surface)",
              bgOpacity: "1",
              border: "var(--border-strong)",
              borderOpacity: "1",
              node: "var(--accent)",
              arc: "var(--text-primary)",
            };

  return (
    <span className={cn("inline-flex items-center gap-2.5 select-none", className)}>
      <svg
        width={dims.icon}
        height={dims.icon}
        viewBox="0 0 28 28"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
        className="shrink-0"
      >
        <rect
          x="1"
          y="1"
          width="26"
          height="26"
          rx="7"
          fill={markColors.bg}
          fillOpacity={markColors.bgOpacity}
          stroke={markColors.border}
          strokeOpacity={markColors.borderOpacity}
          strokeWidth="1.25"
        />
        {/* Signal origin node */}
        <circle cx="9.5" cy="18.5" r="2.35" fill={markColors.node} />
        {/* Concentric echo signal arcs */}
        <path
          d="M9.5 12.25C12.95 12.25 15.75 15.05 15.75 18.5"
          stroke={markColors.arc}
          strokeWidth="1.9"
          strokeLinecap="round"
        />
        <path
          d="M9.5 7.5C15.575 7.5 20.5 12.425 20.5 18.5"
          stroke={markColors.node}
          strokeWidth="1.9"
          strokeLinecap="round"
          strokeOpacity="0.9"
        />
      </svg>

      {showWordmark ? (
        <span
          className={cn(
            "font-semibold tracking-[-0.02em] text-ink-primary",
            dims.text
          )}
        >
          Echo
        </span>
      ) : null}
    </span>
  );
}
