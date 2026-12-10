import Link from "next/link";
import { ChevronRight } from "lucide-react";

export interface BreadcrumbSegment {
  label: string;
  href?: string;
}

export function Breadcrumbs({ segments }: { segments: BreadcrumbSegment[] }) {
  return (
    <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-1.5 text-[13px]">
      {segments.map((segment, index) => {
        const isLast = index === segments.length - 1;
        return (
          <div key={`${segment.label}-${index}`} className="flex min-w-0 items-center gap-1.5">
            {index > 0 ? (
              <ChevronRight
                className="h-3.5 w-3.5 shrink-0 text-ink-muted"
                aria-hidden="true"
              />
            ) : null}
            {segment.href && !isLast ? (
              <Link
                href={segment.href}
                className="truncate text-ink-secondary transition-surface hover:text-ink-primary"
              >
                {segment.label}
              </Link>
            ) : (
              <span
                aria-current={isLast ? "page" : undefined}
                className={
                  isLast
                    ? "truncate font-medium text-ink-primary"
                    : "truncate text-ink-secondary"
                }
              >
                {segment.label}
              </span>
            )}
          </div>
        );
      })}
    </nav>
  );
}
