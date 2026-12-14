"use client";

import { useState } from "react";
import {
  AlertTriangle,
  Bot,
  Check,
  CheckCircle2,
  Copy,
  Download,
  ExternalLink,
  FileText,
  Globe,
  Loader2,
  RefreshCw,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useToast } from "@/components/ui/toast";
import type { ExecutionReport, ReportFinding } from "@/types/phase3";
import { formatDurationMs, formatTimestamp } from "@/utils/format";

function isSafeHttpUrl(url: string): boolean {
  try {
    const parsed = new URL(url);
    return parsed.protocol === "http:" || parsed.protocol === "https:";
  } catch {
    return false;
  }
}

function formatCompactUrl(url: string): string {
  try {
    const parsed = new URL(url);
    const path = parsed.pathname === "/" && !parsed.search ? "" : `${parsed.pathname}${parsed.search}`;
    return `${parsed.host}${path}`;
  } catch {
    return url;
  }
}

function formatCleanTitle(raw: string): string {
  return raw.replace(/\s*(?:[—–-]\s*)?Execution Report$/i, "").trim() || raw;
}

function formatCategoryBadge(category: ReportFinding["category"]): {
  label: string;
  variant: "default" | "secondary" | "info" | "warning" | "success";
} {
  switch (category) {
    case "change":
      return { label: "Change Detected", variant: "info" };
    case "recovery":
      return { label: "Self-Healing", variant: "success" };
    case "warning":
      return { label: "Warning", variant: "warning" };
    case "completion":
      return { label: "Completed", variant: "secondary" };
    default:
      return { label: "Collected", variant: "secondary" };
  }
}

function buildMarkdownReport(report: ExecutionReport): string {
  const lines = [
    `# ${formatCleanTitle(report.title)}`,
    "",
    `**Mode:** ${report.generation_mode === "ai" ? "Reporter Agent (AI)" : "Execution Summary"}  `,
    `**Status:** ${report.execution_status}  `,
    `**Generated:** ${report.generated_at}`,
    "",
    "## What Happened",
    report.executive_summary,
    "",
  ];
  if (report.key_findings.length > 0) {
    lines.push("## Key Findings");
    for (const f of report.key_findings) {
      lines.push(`- **${f.title}**: ${f.description}`);
    }
    lines.push("");
  }
  if (report.detected_changes.length > 0) {
    lines.push("## Detected Changes");
    for (const c of report.detected_changes) {
      lines.push(`- ${c}`);
    }
    lines.push("");
  }
  if (report.incomplete_work.length > 0) {
    lines.push("## Incomplete Work");
    for (const w of report.incomplete_work) {
      lines.push(`- ${w}`);
    }
    lines.push("");
  }
  if (report.source_references.length > 0) {
    lines.push("## Sources");
    for (const s of report.source_references) {
      lines.push(`- ${s}`);
    }
  }
  return lines.join("\n");
}

export function ReportView({
  report,
  loading,
  generating,
  error,
  onGenerateAiReport,
}: {
  report: ExecutionReport | null;
  loading: boolean;
  generating: boolean;
  error: string | null;
  onGenerateAiReport: (regenerate: boolean) => void;
}) {
  const { notify } = useToast();
  const [copied, setCopied] = useState(false);

  async function handleCopyMarkdown() {
    if (!report || typeof navigator === "undefined" || !navigator.clipboard) return;
    await navigator.clipboard.writeText(buildMarkdownReport(report));
    setCopied(true);
    notify({ title: "Report copied as Markdown", tone: "success" });
    window.setTimeout(() => setCopied(false), 1500);
  }

  function handleExport(kind: "md" | "json") {
    if (!report) return;
    const content =
      kind === "md"
        ? buildMarkdownReport(report)
        : JSON.stringify(report, null, 2);
    const mime = kind === "md" ? "text/markdown" : "application/json";
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${report.execution_id}-report.${kind}`;
    link.click();
    URL.revokeObjectURL(url);
  }

  if (loading) {
    return (
      <div className="rounded-panel border border-border bg-surface p-5 text-[13px] text-ink-muted">
        Loading execution report...
      </div>
    );
  }

  if (error && !report) {
    return (
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-panel border border-[var(--status-error-border)] bg-[var(--status-error-bg)] p-4 text-[13px]">
        <span className="text-ink-primary">{error}</span>
        <Button size="sm" variant="outline" onClick={() => onGenerateAiReport(true)}>
          Generate Report
        </Button>
      </div>
    );
  }

  if (!report) return null;

  const isAi = report.generation_mode === "ai";
  const cleanTitle = formatCleanTitle(report.title);

  return (
    <article
      aria-label="Execution report"
      data-testid="execution-report-view"
      className="space-y-4 rounded-panel border border-border bg-surface p-6"
    >
      <div className="flex flex-col justify-between gap-3 border-b border-border pb-4 sm:flex-row sm:items-start">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant={isAi ? "default" : "secondary"} className="gap-1">
              {isAi ? (
                <Bot className="h-3 w-3" aria-hidden="true" />
              ) : (
                <FileText className="h-3 w-3" aria-hidden="true" />
              )}
              <span>{isAi ? "AI Report" : "Execution Summary"}</span>
            </Badge>
            <span className="text-[12px] text-ink-muted tabular-nums">
              {formatTimestamp(report.generated_at)}
              {report.duration_ms > 0 ? ` · ${formatDurationMs(report.duration_ms)}` : ""}
            </span>
          </div>
          <h2 className="text-[22px] font-semibold tracking-[-0.015em] text-ink-primary">
            {cleanTitle}
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => void handleCopyMarkdown()}>
            {copied ? (
              <Check className="h-3.5 w-3.5 text-status-success" aria-hidden="true" />
            ) : (
              <Copy className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            <span>Copy</span>
          </Button>
          <Button variant="outline" size="sm" onClick={() => handleExport("md")}>
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Export</span>
          </Button>
          <Button
            size="sm"
            variant={isAi ? "outline" : "default"}
            disabled={generating}
            onClick={() => onGenerateAiReport(true)}
            data-testid="generate-ai-report-btn"
          >
            {generating ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            <span>
              {generating
                ? "Analyzing..."
                : isAi
                  ? "Regenerate AI Report"
                  : "Generate AI Report"}
            </span>
          </Button>
        </div>
      </div>

      {report.error_message ? (
        <div className="flex items-start gap-2 rounded-button border border-[var(--status-warning-border)] bg-[var(--status-warning-bg)] px-3.5 py-2.5 text-[12.5px] text-ink-primary">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-status-warning" aria-hidden="true" />
          <span>
            AI reporting could not run ({report.error_message}); showing verified summary instead.
          </span>
        </div>
      ) : null}

      <div className="space-y-1.5 rounded-button border border-border bg-app px-5 py-4">
        <p className="text-[12px] font-semibold uppercase tracking-wide text-ink-muted">
          What happened
        </p>
        <p className="max-w-4xl text-[16px] leading-7 text-ink-primary sm:text-[17px]">
          {report.executive_summary}
        </p>
      </div>

      {report.key_findings.length > 0 ? (
        <div className="space-y-2.5 pt-1">
          <h3 className="text-[12px] font-semibold uppercase tracking-wide text-ink-muted">
            Key Findings ({report.key_findings.length})
          </h3>
          <ul
            className={
              report.key_findings.length > 1
                ? "grid grid-cols-1 gap-3 md:grid-cols-2"
                : "grid grid-cols-1 gap-3"
            }
          >
            {report.key_findings.map((finding) => {
              const cat = formatCategoryBadge(finding.category);
              const safeUrls = finding.source_urls.filter(isSafeHttpUrl);
              return (
                <li
                  key={finding.id}
                  className="space-y-2 rounded-button border border-border bg-app p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-[15.5px] font-semibold text-ink-primary">
                      {finding.title}
                    </span>
                    <Badge variant={cat.variant}>{cat.label}</Badge>
                  </div>
                  <p className="text-[14px] leading-relaxed text-ink-secondary">
                    {finding.description}
                  </p>
                  {finding.uncertainty ? (
                    <p className="text-[12.5px] text-status-warning">
                      Note: {finding.uncertainty}
                    </p>
                  ) : null}
                  {safeUrls.length > 0 ? (
                    <div className="flex flex-wrap items-center gap-3 pt-0.5 text-[12.5px]">
                      {safeUrls.map((url) => (
                        <a
                          key={url}
                          href={url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 text-accent-text hover:underline"
                        >
                          <Globe className="h-3 w-3" aria-hidden="true" />
                          <span className="max-w-md truncate">{formatCompactUrl(url)}</span>
                          <ExternalLink className="h-3 w-3" aria-hidden="true" />
                        </a>
                      ))}
                    </div>
                  ) : null}
                </li>
              );
            })}
          </ul>
        </div>
      ) : null}

      {report.incomplete_work.length > 0 || report.warnings.length > 0 ? (
        <div className="rounded-button border border-[var(--status-warning-border)] bg-[var(--status-warning-bg)] p-4 text-[14px]">
          <p className="font-semibold text-ink-primary">Attention Needed</p>
          <ul className="mt-1.5 list-disc space-y-1 pl-5 text-ink-secondary">
            {report.incomplete_work.map((item, idx) => (
              <li key={`inc-${idx}`}>{item}</li>
            ))}
            {report.warnings.map((item, idx) => (
              <li key={`warn-${idx}`}>{item}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {report.recommended_next_steps.length > 0 ? (
        <div className="space-y-1.5 text-[14px] text-ink-secondary">
          <p className="text-[12px] font-semibold uppercase tracking-wide text-ink-muted">
            Next Steps
          </p>
          <ul className="list-disc space-y-1 pl-5">
            {report.recommended_next_steps.map((step, idx) => (
              <li key={idx}>{step}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {report.accomplishments.length > 0 ? (
        <details className="rounded-button border border-border bg-app px-4 py-3 text-[13.5px]">
          <summary className="cursor-pointer font-medium text-ink-secondary hover:text-ink-primary">
            Steps performed ({report.accomplishments.length} completed)
          </summary>
          <ul className="mt-2.5 space-y-1.5 border-t border-border pt-2.5 text-[14px] text-ink-secondary">
            {report.accomplishments.map((item, idx) => (
              <li key={idx} className="flex items-start gap-2">
                <CheckCircle2
                  className="mt-0.5 h-3.5 w-3.5 shrink-0 text-status-success"
                  aria-hidden="true"
                />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </details>
      ) : null}

      {report.source_references.filter(isSafeHttpUrl).length > 0 ? (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-border pt-3 text-[12px] text-ink-muted">
          <span className="font-medium text-ink-secondary">Sources:</span>
          {report.source_references.filter(isSafeHttpUrl).map((url) => (
            <a
              key={url}
              href={url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-accent-text hover:underline"
            >
              <span>{formatCompactUrl(url)}</span>
              <ExternalLink className="h-3 w-3" aria-hidden="true" />
            </a>
          ))}
        </div>
      ) : null}
    </article>
  );
}
