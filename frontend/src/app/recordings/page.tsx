"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { FileVideo2, RefreshCw, SearchX } from "lucide-react";
import { RecordingTable } from "@/components/recordings/recording-table";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { NewAutomationDialog } from "@/components/studio/new-automation-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { SearchInput } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useRecordings } from "@/hooks/use-recordings";

type SortKey = "newest" | "oldest" | "events_desc" | "duration_desc" | "name_asc";

export default function RecordingsPage() {
  const { recordings, total, loading, error, refresh } = useRecordings();
  const [query, setQuery] = useState("");
  const [originFilter, setOriginFilter] = useState("all");
  const [sortBy, setSortBy] = useState<SortKey>("newest");

  const availableOrigins = useMemo(() => {
    return Array.from(new Set(recordings.map((rec) => rec.authorized_origin))).sort();
  }, [recordings]);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const list = recordings.filter((rec) => {
      if (originFilter !== "all" && rec.authorized_origin !== originFilter) {
        return false;
      }
      if (!needle) return true;
      return (
        rec.name.toLowerCase().includes(needle) ||
        rec.id.toLowerCase().includes(needle) ||
        rec.authorized_origin.toLowerCase().includes(needle)
      );
    });

    const sorted = [...list];
    sorted.sort((a, b) => {
      switch (sortBy) {
        case "oldest":
          return Date.parse(a.created_at) - Date.parse(b.created_at);
        case "events_desc":
          return b.event_count - a.event_count;
        case "duration_desc":
          return b.duration_ms - a.duration_ms;
        case "name_asc":
          return a.name.localeCompare(b.name);
        case "newest":
        default:
          return Date.parse(b.created_at) - Date.parse(a.created_at);
      }
    });
    return sorted;
  }, [recordings, query, originFilter, sortBy]);

  const hasActiveFilters = query.trim().length > 0 || originFilter !== "all";

  return (
    <div className="space-y-6">
      <PageHeader
        title="Recordings"
        description="Browser demonstrations captured with the Echo extension, ready to turn into automations."
        meta={
          !loading ? (
            <Badge variant="secondary" className="tabular-nums">
              {total} total
            </Badge>
          ) : null
        }
        actions={
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => void refresh()}
              disabled={loading}
            >
              <RefreshCw
                className={loading ? "h-3.5 w-3.5 animate-spin" : "h-3.5 w-3.5"}
                aria-hidden="true"
              />
              <span>Refresh</span>
            </Button>
            <NewAutomationDialog size="sm" />
          </div>
        }
      />

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-1 flex-wrap items-center gap-2.5">
          <SearchInput
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onClear={() => setQuery("")}
            placeholder="Search by name, ID, or website..."
            aria-label="Filter recordings"
            className="w-full sm:w-72"
          />

          <Select
            aria-label="Filter by website"
            value={originFilter}
            onChange={(e) => setOriginFilter(e.target.value)}
            className="w-full sm:w-48"
          >
            <option value="all">All websites</option>
            {availableOrigins.map((origin) => (
              <option key={origin} value={origin}>
                {origin}
              </option>
            ))}
          </Select>

          {hasActiveFilters ? (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setQuery("");
                setOriginFilter("all");
              }}
            >
              Reset filters
            </Button>
          ) : null}
        </div>

        <div className="flex items-center gap-2">
          <label htmlFor="recordings-sort" className="text-[12px] text-ink-secondary">
            Sort
          </label>
          <Select
            id="recordings-sort"
            aria-label="Sort recordings"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as SortKey)}
            className="w-44"
          >
            <option value="newest">Newest first</option>
            <option value="oldest">Oldest first</option>
            <option value="events_desc">Most events</option>
            <option value="duration_desc">Longest duration</option>
            <option value="name_asc">Name (A–Z)</option>
          </Select>
        </div>
      </div>

      {loading ? (
        <div
          className="space-y-2 rounded-panel border border-border bg-surface p-4"
          data-testid="recordings-loading"
        >
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-12 w-full" />
          <Skeleton className="h-12 w-full" />
          <Skeleton className="h-12 w-full" />
        </div>
      ) : error ? (
        <ErrorState
          title="Failed to load recordings"
          message={error}
          troubleshooting="Ensure the FastAPI server is running and reachable at the configured API base URL."
          onRetry={() => void refresh()}
        />
      ) : recordings.length === 0 ? (
        <EmptyState
          icon={FileVideo2}
          title="No recordings found"
          description="Record an authorized demonstration session using the Echo Chrome extension to inspect it here."
          action={<NewAutomationDialog size="sm" />}
        />
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={SearchX}
          title="No matching recordings"
          description="No stored recordings match the current search query or website filter."
          action={
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setQuery("");
                setOriginFilter("all");
              }}
            >
              Clear filters
            </Button>
          }
        />
      ) : (
        <RecordingTable recordings={filtered} onDeleted={refresh} />
      )}
    </div>
  );
}
