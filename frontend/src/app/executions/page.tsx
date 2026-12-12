"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Activity, Eye, RefreshCw, RotateCcw, SearchX } from "lucide-react";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { PageHeader } from "@/components/shared/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { SearchInput } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { executionsService } from "@/services/executions-service";
import type { ExecutionStatus, ExecutionSummaryItem } from "@/types/execution";
import { formatDurationMs, formatTimestamp } from "@/utils/format";

type ExecutionSortKey = "newest" | "oldest" | "longest";

function executionBadgeVariant(
  status: ExecutionStatus
): "default" | "success" | "warning" | "destructive" | "info" | "secondary" {
  switch (status) {
    case "completed":
    case "succeeded":
      return "success";
    case "failed":
      return "destructive";
    case "cancelled":
    case "outcome_uncertain":
      return "warning";
    case "running":
    case "queued":
      return "info";
    default:
      return "secondary";
  }
}

export default function ExecutionsPage() {
  const [items, setItems] = useState<ExecutionSummaryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [sortBy, setSortBy] = useState<ExecutionSortKey>("newest");

  const loadExecutions = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await executionsService.list();
      setItems(res.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load executions.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadExecutions();
  }, [loadExecutions]);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const list = items.filter((item) => {
      if (statusFilter === "completed") {
        if (item.status !== "completed" && item.status !== "succeeded") return false;
      } else if (statusFilter !== "all" && item.status !== statusFilter) {
        return false;
      }
      if (!needle) return true;
      return (
        item.workflow_name.toLowerCase().includes(needle) ||
        item.execution_id.toLowerCase().includes(needle)
      );
    });

    const sorted = [...list];
    sorted.sort((a, b) => {
      switch (sortBy) {
        case "oldest":
          return Date.parse(a.started_at) - Date.parse(b.started_at);
        case "longest":
          return b.duration_ms - a.duration_ms;
        case "newest":
        default:
          return Date.parse(b.started_at) - Date.parse(a.started_at);
      }
    });
    return sorted;
  }, [items, query, sortBy, statusFilter]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Executions"
        description="History of Playwright automation runs, validation status, extracted outputs, and snapshots."
        meta={
          !loading ? (
            <Badge variant="secondary" className="tabular-nums">
              {items.length} runs
            </Badge>
          ) : null
        }
        actions={
          <Button variant="outline" size="sm" onClick={() => void loadExecutions()}>
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Refresh</span>
          </Button>
        }
      />

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-1 flex-wrap items-center gap-2.5">
          <SearchInput
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onClear={() => setQuery("")}
            placeholder="Search by automation name..."
            aria-label="Search executions"
            className="w-full sm:w-72"
          />
          <Select
            aria-label="Filter execution status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="w-full sm:w-44"
          >
            <option value="all">All statuses</option>
            <option value="completed">Completed</option>
            <option value="failed">Failed</option>
            <option value="running">Running</option>
            <option value="cancelled">Cancelled</option>
          </Select>
        </div>

        <div className="flex items-center gap-2">
          <label htmlFor="executions-sort" className="text-[12px] text-ink-secondary">
            Sort
          </label>
          <Select
            id="executions-sort"
            aria-label="Sort executions"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as ExecutionSortKey)}
            className="w-40"
          >
            <option value="newest">Newest first</option>
            <option value="oldest">Oldest first</option>
            <option value="longest">Longest run</option>
          </Select>
        </div>
      </div>

      {loading ? (
        <div className="space-y-2 rounded-panel border border-border bg-surface p-4">
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-10 w-full" />
        </div>
      ) : error ? (
        <ErrorState
          title="Could not load executions"
          message={error}
          onRetry={() => void loadExecutions()}
        />
      ) : items.length === 0 ? (
        <EmptyState
          icon={Activity}
          title="No executions recorded yet"
          description="Approve a workflow and run it to view execution progress, extracted data, and snapshots."
          action={
            <Button size="sm" asChild>
              <Link href="/workflows">Open Workflows</Link>
            </Button>
          }
        />
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={SearchX}
          title="No matching executions"
          description="No runs match the active search query or status filter."
          action={
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setQuery("");
                setStatusFilter("all");
              }}
            >
              Clear filters
            </Button>
          }
        />
      ) : (
        <div className="overflow-hidden rounded-panel border border-border bg-surface">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Automation</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Mode</TableHead>
                <TableHead>Steps</TableHead>
                <TableHead>Outputs</TableHead>
                <TableHead>Duration</TableHead>
                <TableHead>Started</TableHead>
                <TableHead className="text-right">Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {filtered.map((item) => (
                <TableRow key={item.execution_id}>
                  <TableCell>
                    <Link
                      href={`/executions/${encodeURIComponent(item.execution_id)}`}
                      className="font-medium text-ink-primary hover:text-accent-text hover:underline"
                    >
                      {item.workflow_name}
                    </Link>
                    <div className="text-[11px] text-ink-muted">
                      v{item.workflow_version} · {item.trigger_type}
                    </div>
                  </TableCell>
                  <TableCell>
                    <Badge variant={executionBadgeVariant(item.status)}>{item.status}</Badge>
                  </TableCell>
                  <TableCell className="text-[13px] text-ink-secondary">
                    {item.execution_mode === "headed" ? "Watch browser" : "Background"}
                  </TableCell>
                  <TableCell className="text-[13px] tabular-nums text-ink-secondary">
                    {item.completed_step_count}/{item.total_steps}
                  </TableCell>
                  <TableCell className="text-[13px] tabular-nums text-ink-secondary">
                    {item.output_count}
                    {item.snapshot_id ? " · snapshot" : ""}
                  </TableCell>
                  <TableCell className="text-[13px] tabular-nums text-ink-secondary">
                    {formatDurationMs(item.duration_ms)}
                  </TableCell>
                  <TableCell className="text-[12px] tabular-nums text-ink-muted">
                    {formatTimestamp(item.started_at)}
                  </TableCell>
                  <TableCell className="text-right">
                    <div className="inline-flex items-center gap-1">
                      <Button variant="ghost" size="sm" asChild>
                        <Link href={`/workflows/${encodeURIComponent(item.workflow_id)}`}>
                          <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>Run again</span>
                        </Link>
                      </Button>
                      <Button variant="outline" size="sm" asChild>
                        <Link href={`/executions/${encodeURIComponent(item.execution_id)}`}>
                          <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>Open</span>
                        </Link>
                      </Button>
                    </div>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </div>
  );
}
