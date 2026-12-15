"use client";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { apiRequest } from "@/services/api-client";

export function ReadinessCheck() {
  const [components, setComponents] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function check() {
    setBusy(true); setError("");
    try { setComponents((await apiRequest<{ components: Record<string, string> }>("/readiness", { timeoutMs: 20000 })).components); }
    catch (err) { setError(err instanceof Error ? err.message : "Readiness check failed"); }
    finally { setBusy(false); }
  }
  return <section aria-label="System readiness" className="rounded-panel border border-border bg-surface p-5">
    <div className="flex flex-wrap items-center justify-between gap-3"><h2 className="font-semibold text-ink-primary">System readiness</h2><Button variant="outline" disabled={busy} onClick={() => void check()}>{busy ? "Checking…" : "Check components"}</Button></div>
    <p className="mt-2 text-[13px] text-ink-secondary">Checks local services and launches Chromium briefly. AI configuration is shown without making a paid request. Monitoring requires this backend and host to remain running.</p>
    {error && <p role="alert" className="mt-2 text-status-error">{error}</p>}
    <dl className="mt-3 grid gap-2 sm:grid-cols-2">{Object.entries(components).map(([name, status]) => <div key={name} className="flex flex-wrap justify-between gap-2 border-b border-border py-2 text-[13px]"><dt className="capitalize text-ink-secondary">{name.replaceAll("_", " ")}</dt><dd className={status === "available" ? "text-status-success" : "text-ink-secondary"}>{status.replaceAll("_", " ")}</dd></div>)}</dl>
  </section>;
}
