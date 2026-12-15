"use client";

import { Download, ExternalLink, Globe } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { ExtractedOutput } from "@/types/execution";
import { formatTimestamp } from "@/utils/format";

function isSafeHttpUrl(val: string | null | undefined): val is string {
  if (!val) return false;
  try {
    const parsed = new URL(val);
    return parsed.protocol === "http:" || parsed.protocol === "https:";
  } catch {
    return false;
  }
}

function escapeCsvCell(value: unknown): string {
  const str = value === null || value === undefined ? "" : String(value);
  if (/[",\n\r]/.test(str)) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

function downloadCsv(filename: string, rows: Record<string, unknown>[]) {
  if (rows.length === 0) return;
  const cols = Array.from(new Set(rows.flatMap((r) => Object.keys(r))));
  const lines = [
    cols.map(escapeCsvCell).join(","),
    ...rows.map((r) => cols.map((c) => escapeCsvCell(r[c])).join(",")),
  ];
  const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

function formatCompactSource(url: string): string {
  try {
    const parsed = new URL(url);
    const path = parsed.pathname === "/" && !parsed.search ? "" : `${parsed.pathname}${parsed.search}`;
    return `${parsed.host}${path}`;
  } catch {
    return url;
  }
}

function formatCell(val: unknown): string {
  if (val === null || val === undefined || val === "") return "—";
  if (typeof val === "boolean") return val ? "Yes" : "No";
  if (typeof val === "object") return JSON.stringify(val);
  return String(val);
}

function AnnouncementList({ items }: { items: Record<string, unknown>[] }) {
  return (
    <ul className="divide-y divide-border overflow-hidden rounded-button border border-border bg-app">
      {items.map((item, idx) => {
        const title = String(item.title ?? item.name ?? `Item ${idx + 1}`);
        const date = item.published_at ?? item.date;
        const summary = item.summary ?? item.description;
        const status = item.status ?? item.category;
        return (
          <li key={`${title}-${idx}`} className="space-y-1 px-4 py-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-[14px] font-semibold text-ink-primary">{title}</span>
              <div className="flex items-center gap-2">
                {status ? <Badge variant="secondary">{String(status)}</Badge> : null}
                {date ? (
                  <span className="text-[12px] tabular-nums text-ink-muted">
                    {String(date)}
                  </span>
                ) : null}
              </div>
            </div>
            {summary ? (
              <p className="text-[13px] text-ink-secondary">{String(summary)}</p>
            ) : null}
          </li>
        );
      })}
    </ul>
  );
}

function ObjectTable({ rows }: { rows: Record<string, unknown>[] }) {
  const columns = Array.from(new Set(rows.flatMap((r) => Object.keys(r)))).slice(0, 8);
  return (
    <div className="overflow-x-auto rounded-button border border-border bg-app">
      <Table>
        <TableHeader>
          <TableRow>
            {columns.map((col) => (
              <TableHead key={col} className="capitalize">
                {col.replaceAll("_", " ")}
              </TableHead>
            ))}
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((row, idx) => (
            <TableRow key={idx}>
              {columns.map((col) => (
                <TableCell key={col} className="text-[13px] text-ink-primary">
                  {formatCell(row[col])}
                </TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}

export function ResultRenderer({ output }: { output: ExtractedOutput }) {
  const val = output.value;
  const isArrayOfObjects =
    Array.isArray(val) &&
    val.length > 0 &&
    val.every((item) => item !== null && typeof item === "object" && !Array.isArray(item));

  const objectRows = isArrayOfObjects ? (val as Record<string, unknown>[]) : [];
  const looksLikeAnnouncement =
    objectRows.length > 0 &&
    Boolean(objectRows[0].title) &&
    Boolean(objectRows[0].summary || objectRows[0].published_at);

  const singleTextObject =
    !Array.isArray(val) &&
    val !== null &&
    typeof val === "object" &&
    Object.keys(val as Record<string, unknown>).length === 1 &&
    typeof (val as Record<string, unknown>).text === "string"
      ? String((val as Record<string, unknown>).text).trim()
      : null;

  return (
    <section
      data-testid={`result-card-${output.output_id}`}
      className="space-y-3 rounded-panel border border-border bg-surface p-5"
    >
      {!output.valid && <div role="alert" className="rounded-button border border-border p-3 text-[13px] text-status-error"><strong>Incomplete extraction</strong><p>{output.validation_error || "Required data could not be validated."}</p><p>Partial values are shown for inspection. This output cannot establish a monitoring baseline.</p></div>}
      {output.valid && output.completeness === "empty" && <p className="text-[13px] text-ink-secondary">Validated empty collection: the collection container was visible.</p>}
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-[16px] font-semibold text-ink-primary">{output.name}</h3>
            {Array.isArray(val) ? (
              <Badge variant="secondary">{val.length} items</Badge>
            ) : null}
          </div>
          <div className="mt-1 flex flex-wrap items-center gap-3 text-[12px] text-ink-muted">
            {isSafeHttpUrl(output.source_url) ? (
              <a
                href={output.source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 text-accent-text hover:underline"
              >
                <Globe className="h-3 w-3" aria-hidden="true" />
                <span className="max-w-md truncate">{formatCompactSource(output.source_url)}</span>
                <ExternalLink className="h-3 w-3" aria-hidden="true" />
              </a>
            ) : null}
            <span>Collected {formatTimestamp(output.extracted_at)}</span>
          </div>
        </div>

        {isArrayOfObjects ? (
          <Button
            variant="outline"
            size="sm"
            onClick={() => downloadCsv(`${output.output_id}.csv`, objectRows)}
            data-testid={`export-csv-${output.output_id}`}
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Export CSV</span>
          </Button>
        ) : null}
      </div>

      {Array.isArray(val) && val.length === 0 ? (
        <p className="rounded-button border border-dashed border-border bg-app px-4 py-3 text-[13px] text-ink-muted">
          No matching records were found for this output.
        </p>
      ) : looksLikeAnnouncement ? (
        <AnnouncementList items={objectRows} />
      ) : isArrayOfObjects ? (
        <ObjectTable rows={objectRows} />
      ) : Array.isArray(val) ? (
        <ul className="list-disc space-y-1 pl-5 text-[13.5px] text-ink-primary">
          {val.map((item, idx) => (
            <li key={idx}>{formatCell(item)}</li>
          ))}
        </ul>
      ) : singleTextObject !== null ? (
        <div
          data-testid={`result-text-${output.output_id}`}
          className="rounded-button border border-border bg-app px-4 py-3.5 text-[14px] leading-relaxed text-ink-primary"
        >
          {singleTextObject || "No text captured."}
        </div>
      ) : val !== null && typeof val === "object" ? (
        (() => {
          const entries = Object.entries(val as Record<string, unknown>);
          const hasMeaningfulValue = entries.some(
            ([, v]) => v !== null && v !== undefined && v !== ""
          );
          if (entries.length === 0 || !hasMeaningfulValue) {
            return (
              <p
                data-testid={`result-empty-${output.output_id}`}
                className="rounded-button border border-dashed border-border bg-app px-4 py-3 text-[13.5px] text-ink-secondary"
              >
                No fields were captured on this step — make sure the extraction step runs after the content is visible.
              </p>
            );
          }
          return (
            <dl className="divide-y divide-border overflow-hidden rounded-button border border-border bg-app text-[14px]">
              {entries.map(([k, v]) => (
                <div key={k} className="grid grid-cols-3 gap-3 px-4 py-3">
                  <dt className="font-medium capitalize text-ink-secondary">
                    {k.replaceAll("_", " ")}
                  </dt>
                  <dd className="col-span-2 text-ink-primary">{formatCell(v)}</dd>
                </div>
              ))}
            </dl>
          );
        })()
      ) : (
        <div className="rounded-button border border-border bg-app px-4 py-3 text-[14px] text-ink-primary">
          {formatCell(val)}
        </div>
      )}
    </section>
  );
}
