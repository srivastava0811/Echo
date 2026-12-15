"use client";

import Link from "next/link";
import { CheckCircle2, Monitor, Moon, RefreshCw, Shield, Sun } from "lucide-react";
import { PageHeader } from "@/components/shared/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { useHealth } from "@/hooks/use-health";
import { FRONTEND_CONFIG } from "@/lib/config";
import { cn } from "@/lib/utils";
import { type ThemePreference, useTheme } from "@/providers/theme-provider";
import { formatBytes } from "@/utils/format";
import { ReadinessCheck } from "@/components/shared/readiness-check";

const THEME_CARDS: Array<{
  value: ThemePreference;
  label: string;
  description: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  {
    value: "light",
    label: "Light",
    description: "Crisp neutral daylight surfaces (#F8F8FA)",
    icon: Sun,
  },
  {
    value: "dark",
    label: "Dark",
    description: "Obsidian low-glare workspace (#0C0C0F)",
    icon: Moon,
  },
  {
    value: "system",
    label: "System",
    description: "Follows your OS color scheme automatically",
    icon: Monitor,
  },
];

export default function SettingsPage() {
  const { health, loading, error, refresh } = useHealth(0);
  const { theme, resolvedTheme, setTheme } = useTheme();

  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings"
        description="Configure appearance, verify backend connectivity, and review extension & privacy boundaries."
      />

      <ReadinessCheck />
      <Card>
        <CardHeader>
          <CardTitle>Appearance</CardTitle>
          <CardDescription>
            Choose how Echo renders across the dashboard, dialogs, and technical JSON viewers.
            Active theme: <span className="font-mono text-ink-primary">{resolvedTheme}</span>.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div
            role="radiogroup"
            aria-label="Theme preference"
            className="grid gap-3 sm:grid-cols-3"
          >
            {THEME_CARDS.map((option) => {
              const Icon = option.icon;
              const selected = theme === option.value;
              return (
                <button
                  key={option.value}
                  type="button"
                  role="radio"
                  aria-checked={selected}
                  onClick={() => setTheme(option.value)}
                  className={cn(
                    "flex flex-col items-start rounded-panel border p-3.5 text-left transition-surface",
                    selected
                      ? "border-accent bg-[var(--accent-subtle-bg)]"
                      : "border-border bg-app hover:bg-hover"
                  )}
                >
                  <div className="flex w-full items-center justify-between">
                    <span className="inline-flex items-center gap-2 text-[13px] font-semibold text-ink-primary">
                      <Icon className="h-4 w-4 text-accent-text" aria-hidden="true" />
                      <span>{option.label}</span>
                    </span>
                    {selected ? (
                      <CheckCircle2 className="h-4 w-4 text-accent-text" aria-hidden="true" />
                    ) : null}
                  </div>
                  <p className="mt-1.5 text-[12px] text-ink-secondary">
                    {option.description}
                  </p>
                </button>
              );
            })}
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <div className="flex items-start justify-between gap-3">
              <div>
                <CardTitle>Connection</CardTitle>
                <CardDescription>
                  Non-secret frontend and backend runtime diagnostics.
                </CardDescription>
              </div>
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
                <span>Test</span>
              </Button>
            </div>
          </CardHeader>
          <CardContent className="space-y-3 text-[13px]">
            <div className="flex items-center justify-between gap-4 border-b border-border pb-2.5">
              <span className="text-ink-secondary">API Base URL</span>
              <span className="font-mono text-[12px] text-ink-primary">
                {FRONTEND_CONFIG.apiBaseUrl}
              </span>
            </div>
            <div className="flex items-center justify-between gap-4 border-b border-border pb-2.5">
              <span className="text-ink-secondary">Backend Status</span>
              <Badge
                variant={
                  loading ? "secondary" : health?.status === "ok" ? "success" : "destructive"
                }
              >
                {loading ? "Checking" : health?.status === "ok" ? "Connected" : "Offline"}
              </Badge>
            </div>

            {error ? (
              <div className="rounded-button border border-[var(--status-error-border)] bg-[var(--status-error-bg)] p-3 text-[12px] text-ink-secondary">
                <p className="font-medium text-status-error">{error}</p>
                <p className="mt-1">
                  Start the backend from <code className="font-mono">backend/</code> with{" "}
                  <code className="font-mono">
                    uvicorn app.main:app --host 127.0.0.1 --port 8000
                  </code>
                  .
                </p>
              </div>
            ) : health ? (
              <>
                <div className="flex items-center justify-between gap-4 border-b border-border pb-2.5">
                  <span className="text-ink-secondary">Environment</span>
                  <span className="font-mono text-[12px] text-ink-primary">
                    {health.environment} (v{health.version})
                  </span>
                </div>
                <div className="flex items-center justify-between gap-4 border-b border-border pb-2.5">
                  <span className="text-ink-secondary">Database</span>
                  <span className="font-mono text-[12px] text-status-success">
                    {health.database_status} (SQLite)
                  </span>
                </div>
                <div className="flex items-center justify-between gap-4 border-b border-border pb-2.5">
                  <span className="text-ink-secondary">Limits</span>
                  <span className="font-mono text-[12px] tabular-nums text-ink-primary">
                    {formatBytes(health.max_recording_payload_bytes)} ·{" "}
                    {health.max_recording_events} events max
                  </span>
                </div>
                <div>
                  <span className="block text-[12px] text-ink-secondary">
                    Allowed Demonstration Origins
                  </span>
                  <div className="mt-1.5 flex flex-wrap gap-1.5">
                    {health.allowed_demo_origins.map((origin) => (
                      <span
                        key={origin}
                        className="rounded-button border border-border bg-app px-2 py-0.5 font-mono text-[11px] text-ink-primary"
                      >
                        {origin}
                      </span>
                    ))}
                  </div>
                </div>
              </>
            ) : null}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Browser Extension</CardTitle>
            <CardDescription>
              Manifest V3 unpacked installation and demonstration setup.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-[13px]">
            <div className="flex items-center justify-between gap-4 border-b border-border pb-2.5">
              <span className="text-ink-secondary">Extension Build Path</span>
              <code className="rounded bg-elevated px-2 py-0.5 font-mono text-[12px] text-ink-primary">
                extension/dist
              </code>
            </div>
            <div className="flex items-center justify-between gap-4 border-b border-border pb-2.5">
              <span className="text-ink-secondary">Demo Catalog URL</span>
              <a
                href={FRONTEND_CONFIG.demoCatalogUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="font-mono text-[12px] text-accent-text hover:underline"
              >
                {FRONTEND_CONFIG.demoCatalogUrl}
              </a>
            </div>
            <ol className="space-y-2 pt-1 text-[12px] leading-5 text-ink-secondary">
              <li>
                1. Build the extension via{" "}
                <code className="font-mono text-ink-primary">npm run build</code> inside{" "}
                <code className="font-mono text-ink-primary">extension/</code>.
              </li>
              <li>
                2. Open <code className="font-mono text-ink-primary">chrome://extensions</code>,
                enable Developer mode, and load <code className="font-mono text-ink-primary">extension/dist</code>.
              </li>
              <li>
                3. Open the demo catalog and click <strong>Start Recording</strong> from the Echo
                Recorder popup.
              </li>
            </ol>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <div className="flex items-center justify-between gap-3">
            <div>
              <CardTitle className="flex items-center gap-2">
                <Shield className="h-4 w-4 text-status-success" aria-hidden="true" />
                <span>Privacy &amp; Data Controls</span>
              </CardTitle>
              <CardDescription>
                Active safeguards enforced across the Chrome extension and backend ingestion
                pipeline.
              </CardDescription>
            </div>
            <Button variant="outline" size="sm" asChild>
              <Link href="/recordings">Manage Recordings</Link>
            </Button>
          </div>
        </CardHeader>
        <CardContent className="grid gap-3 text-[13px] text-ink-secondary sm:grid-cols-2">
          <div className="rounded-button border border-border bg-app p-3.5">
            <p className="font-medium text-ink-primary">Explicit Activation &amp; Scope</p>
            <p className="mt-1 text-[12px]">
              Recording never starts automatically. Incognito tabs and origins outside the
              authorized demonstration allowlist are blocked.
            </p>
          </div>
          <div className="rounded-button border border-border bg-app p-3.5">
            <p className="font-medium text-ink-primary">Sensitive Field Exclusion</p>
            <p className="mt-1 text-[12px]">
              Password, hidden, payment, token, OTP, and unrecognized inputs are excluded
              client-side and re-sanitized server-side.
            </p>
          </div>
          <div className="rounded-button border border-border bg-app p-3.5">
            <p className="font-medium text-ink-primary">No Raw Keystroke Logging</p>
            <p className="mt-1 text-[12px]">
              Only finalized permitted input values are captured upon completion, alongside
              sanitized URLs and query parameters.
            </p>
          </div>
          <div className="rounded-button border border-border bg-app p-3.5">
            <p className="font-medium text-ink-primary">User Review &amp; Deletion</p>
            <p className="mt-1 text-[12px]">
              Captured events must be reviewed and confirmed before submission, and stored
              sessions can be inspected or permanently deleted at any time.
            </p>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
