"use client";

import { useState } from "react";
import { Check, ChevronDown, ChevronRight, Copy, Download, WrapText } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useToast } from "@/components/ui/toast";
import { cn } from "@/lib/utils";

function JsonNode({
  name,
  value,
  depth,
  defaultExpandedDepth,
}: {
  name?: string;
  value: unknown;
  depth: number;
  defaultExpandedDepth: number;
}) {
  const isArray = Array.isArray(value);
  const isObject = value !== null && typeof value === "object" && !isArray;
  const isExpandable = isArray || isObject;

  const [expanded, setExpanded] = useState(depth < defaultExpandedDepth);

  const keyPrefix = name !== undefined ? (
    <>
      <span className="text-[var(--json-key)]">&quot;{name}&quot;</span>
      <span className="text-[var(--json-punctuation)]">: </span>
    </>
  ) : null;

  if (!isExpandable) {
    let rendered: React.ReactNode;
    if (value === null) {
      rendered = <span className="text-[var(--json-null)]">null</span>;
    } else if (typeof value === "string") {
      rendered = <span className="text-[var(--json-string)]">&quot;{value}&quot;</span>;
    } else if (typeof value === "number") {
      rendered = <span className="text-[var(--json-number)]">{value}</span>;
    } else if (typeof value === "boolean") {
      rendered = <span className="text-[var(--json-boolean)]">{String(value)}</span>;
    } else {
      rendered = <span className="text-ink-secondary">{String(value)}</span>;
    }

    return (
      <div className="leading-5">
        {keyPrefix}
        {rendered}
      </div>
    );
  }

  const entries = isArray
    ? value.map((item, idx) => [String(idx), item] as const)
    : Object.entries(value as Record<string, unknown>);
  const openBracket = isArray ? "[" : "{";
  const closeBracket = isArray ? "]" : "}";

  if (entries.length === 0) {
    return (
      <div className="leading-5">
        {keyPrefix}
        <span className="text-[var(--json-punctuation)]">
          {openBracket}
          {closeBracket}
        </span>
      </div>
    );
  }

  return (
    <div>
      <button
        type="button"
        onClick={() => setExpanded((prev) => !prev)}
        className="inline-flex items-center gap-1 rounded px-0.5 text-left leading-5 transition-surface hover:bg-hover"
        aria-expanded={expanded}
      >
        {expanded ? (
          <ChevronDown className="h-3 w-3 shrink-0 text-ink-muted" aria-hidden="true" />
        ) : (
          <ChevronRight className="h-3 w-3 shrink-0 text-ink-muted" aria-hidden="true" />
        )}
        {keyPrefix}
        <span className="text-[var(--json-punctuation)]">{openBracket}</span>
        {!expanded ? (
          <span className="text-ink-muted">
            {" "}
            {entries.length} {isArray ? (entries.length === 1 ? "item" : "items") : "keys"}{" "}
            {closeBracket}
          </span>
        ) : null}
      </button>

      {expanded ? (
        <div className="ml-4 border-l border-border pl-3">
          {entries.map(([entryKey, entryVal]) => (
            <JsonNode
              key={entryKey}
              name={isArray ? undefined : entryKey}
              value={entryVal}
              depth={depth + 1}
              defaultExpandedDepth={defaultExpandedDepth}
            />
          ))}
          <div className="leading-5 text-[var(--json-punctuation)]">{closeBracket}</div>
        </div>
      ) : null}
    </div>
  );
}

export function JsonViewer({
  data,
  filename = "recording.json",
  title = "Structured RecordingSession JSON",
}: {
  data: unknown;
  filename?: string;
  title?: string;
}) {
  const { notify } = useToast();
  const [copied, setCopied] = useState(false);
  const [wrapLines, setWrapLines] = useState(true);
  const [expandDepth, setExpandDepth] = useState(2);
  const [treeKey, setTreeKey] = useState(0);

  const formatted = JSON.stringify(data, null, 2);

  async function handleCopy() {
    if (typeof navigator !== "undefined" && navigator.clipboard) {
      await navigator.clipboard.writeText(formatted);
      setCopied(true);
      notify({ title: "Copied JSON to clipboard", tone: "success" });
      window.setTimeout(() => setCopied(false), 1800);
    }
  }

  function handleDownload() {
    const blob = new Blob([formatted], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    link.click();
    URL.revokeObjectURL(url);
    notify({ title: `Exported ${filename}`, tone: "success" });
  }

  function toggleAll() {
    const nextDepth = expandDepth > 2 ? 1 : 6;
    setExpandDepth(nextDepth);
    setTreeKey((k) => k + 1);
  }

  return (
    <div className="overflow-hidden rounded-panel border border-border bg-surface">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border bg-elevated/60 px-4 py-2.5">
        <span className="font-mono text-[12px] font-medium text-ink-secondary">
          {title}
        </span>
        <div className="flex flex-wrap items-center gap-1.5">
          <Button variant="ghost" size="sm" onClick={toggleAll}>
            {expandDepth > 2 ? "Collapse" : "Expand All"}
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setWrapLines((prev) => !prev)}
            aria-pressed={wrapLines}
          >
            <WrapText className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{wrapLines ? "Wrap On" : "Wrap Off"}</span>
          </Button>
          <Button variant="outline" size="sm" onClick={handleDownload}>
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Download</span>
          </Button>
          <Button variant="outline" size="sm" onClick={() => void handleCopy()}>
            {copied ? (
              <>
                <Check className="h-3.5 w-3.5 text-status-success" aria-hidden="true" />
                <span>Copied</span>
              </>
            ) : (
              <>
                <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Copy JSON</span>
              </>
            )}
          </Button>
        </div>
      </div>

      <div
        className={cn(
          "max-h-[560px] overflow-auto bg-app p-4 font-mono text-[12px] text-ink-primary",
          wrapLines ? "whitespace-pre-wrap break-words" : "whitespace-pre"
        )}
      >
        <JsonNode
          key={treeKey}
          value={data}
          depth={0}
          defaultExpandedDepth={expandDepth}
        />
      </div>
    </div>
  );
}
