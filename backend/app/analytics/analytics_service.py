"""Deterministic SQLite aggregations for Echo operational analytics."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

from app.database.execution_repository import _SQLiteMixin
from app.schemas.analytics import (
    AnalyticsDashboardResponse,
    AnalyticsSummaryMetrics,
    AnalyticsTimeRange,
    DiscoveryTrendBucket,
    ExecutionActivityBucket,
    OutcomeDistributionItem,
    RecoveryPerformanceBucket,
    WorkflowPerformanceRow,
)
from app.schemas.monitor import MonitorLifecycleStatus


def _cutoff_for_range(time_range: AnalyticsTimeRange, now: datetime) -> datetime | None:
    if time_range == "24h":
        return now - timedelta(hours=24)
    if time_range == "7d":
        return now - timedelta(days=7)
    if time_range == "30d":
        return now - timedelta(days=30)
    return None


class AnalyticsService(_SQLiteMixin):
    """Computes truthful analytics strictly from persisted SQLite records."""

    def __init__(self, db_path: Path) -> None:
        super().__init__(db_path)

    def get_dashboard(
        self,
        *,
        time_range: AnalyticsTimeRange = "30d",
        workflow_id: str | None = None,
        monitor_id: str | None = None,
        trigger_type: str | None = None,
    ) -> AnalyticsDashboardResponse:
        now = datetime.now(timezone.utc)
        cutoff = _cutoff_for_range(time_range, now)

        exec_clauses: list[str] = []
        exec_params: list[object] = []
        if cutoff is not None:
            exec_clauses.append("started_at >= ?")
            exec_params.append(cutoff.isoformat())
        if workflow_id:
            exec_clauses.append("workflow_id = ?")
            exec_params.append(workflow_id)
        if monitor_id:
            exec_clauses.append("trigger_id = ?")
            exec_params.append(monitor_id)
        if trigger_type:
            if trigger_type == "scheduled":
                exec_clauses.append("trigger_type != 'manual'")
            else:
                exec_clauses.append("trigger_type = ?")
                exec_params.append(trigger_type)

        exec_where = f"WHERE {' AND '.join(exec_clauses)}" if exec_clauses else ""

        with self._connect() as conn:
            exec_rows = conn.execute(
                f"SELECT * FROM executions {exec_where} ORDER BY started_at ASC;",
                tuple(exec_params),
            ).fetchall()

            exec_ids = [r["execution_id"] for r in exec_rows]

            # Monitors summary (always reflects live monitor registry)
            monitor_rows = conn.execute("SELECT * FROM monitors;").fetchall()
            active_monitors = sum(
                1
                for m in monitor_rows
                if bool(m["enabled"]) and m["lifecycle_status"] == MonitorLifecycleStatus.ACTIVE.value
            )

            # Notifications & discoveries scoped to filters when possible
            notif_clauses: list[str] = []
            notif_params: list[object] = []
            if cutoff is not None:
                notif_clauses.append("created_at >= ?")
                notif_params.append(cutoff.isoformat())
            if monitor_id:
                notif_clauses.append("monitor_id = ?")
                notif_params.append(monitor_id)
            notif_where = f"WHERE {' AND '.join(notif_clauses)}" if notif_clauses else ""
            notif_rows = conn.execute(
                f"SELECT * FROM notifications {notif_where} ORDER BY created_at ASC;",
                tuple(notif_params),
            ).fetchall()

            # Recovery attempts scoped to matched execution_ids (prevents misleading cross-totals)
            recovery_rows = []
            report_rows = []
            if exec_ids:
                placeholders = ",".join("?" for _ in exec_ids)
                recovery_rows = conn.execute(
                    f"SELECT * FROM recovery_attempts WHERE execution_id IN ({placeholders});",
                    tuple(exec_ids),
                ).fetchall()
                report_rows = conn.execute(
                    f"SELECT * FROM execution_reports WHERE execution_id IN ({placeholders});",
                    tuple(exec_ids),
                ).fetchall()

            # AI generation calls if unfiltered by monitor/execution
            gen_ai_calls = 0
            gen_in_tok = 0
            gen_out_tok = 0
            gen_cost = 0.0
            if not monitor_id and trigger_type in (None, "manual"):
                gen_clauses: list[str] = []
                gen_params: list[object] = []
                if cutoff is not None:
                    gen_clauses.append("started_at >= ?")
                    gen_params.append(cutoff.isoformat())
                gen_where = f"WHERE {' AND '.join(gen_clauses)}" if gen_clauses else ""
                for gr in conn.execute(
                    f"SELECT * FROM generation_runs {gen_where};", tuple(gen_params)
                ).fetchall():
                    if workflow_id and gr["workflow_id"] != workflow_id:
                        continue
                    gen_ai_calls += int(gr["model_calls"] or 0)
                    gen_in_tok += int(gr["total_input_tokens"] or 0)
                    gen_out_tok += int(gr["total_output_tokens"] or 0)
                    gen_cost += float(gr["estimated_cost_usd"] or 0.0)

        total_executions = len(exec_rows)
        manual_executions = sum(1 for r in exec_rows if r["trigger_type"] == "manual")
        scheduled_executions = total_executions - manual_executions
        successful_executions = sum(
            1 for r in exec_rows if r["status"] in ("completed", "succeeded")
        )
        failed_executions = sum(1 for r in exec_rows if r["status"] == "failed")
        cancelled_executions = sum(1 for r in exec_rows if r["status"] == "cancelled")
        partial_executions = total_executions - (
            successful_executions + failed_executions + cancelled_executions
        )

        # Success rate uses terminal completed/failed denominator (or None when 0 runs)
        terminal_runs = successful_executions + failed_executions + partial_executions
        exec_success_rate = (
            round((successful_executions / terminal_runs) * 100.0, 1)
            if terminal_runs > 0
            else None
        )
        durations = [int(r["duration_ms"] or 0) for r in exec_rows if int(r["duration_ms"] or 0) > 0]
        avg_duration_ms = int(sum(durations) / len(durations)) if durations else None

        # Recovery metrics use ONLY recovery_attempts as denominator
        recovery_attempts_cnt = len(recovery_rows)
        successful_recoveries = sum(1 for a in recovery_rows if a["status"] == "succeeded")
        recovery_success_rate = (
            round((successful_recoveries / recovery_attempts_cnt) * 100.0, 1)
            if recovery_attempts_cnt > 0
            else None
        )

        # AI invocations & tokens from reports + recovery_agent + generation_runs
        report_ai_calls = sum(1 for r in report_rows if r["generation_mode"] == "ai")
        report_in_tok = sum(int(r["input_tokens"] or 0) for r in report_rows)
        report_out_tok = sum(int(r["output_tokens"] or 0) for r in report_rows)
        report_cost = sum(float(r["estimated_cost_usd"] or 0.0) for r in report_rows)
        recovery_ai_calls = sum(
            1 for a in recovery_rows if a["tier"] == "tier3_ai_agent"
        )

        # Discoveries from notifications + report comparisons
        discovery_types = {"new_information_discovered", "tracked_value_changed", "threshold_condition_satisfied"}
        discoveries_count = sum(
            1 for n in notif_rows if n["notification_type"] in discovery_types
        )

        # Execution Activity buckets
        activity_map: dict[str, dict[str, int]] = defaultdict(
            lambda: {"succeeded": 0, "failed": 0, "other": 0}
        )
        outcome_counts: dict[str, int] = defaultdict(int)
        wf_stats: dict[str, dict[str, object]] = {}

        for r in exec_rows:
            dt = datetime.fromisoformat(r["started_at"])
            bucket = (
                dt.strftime("%m-%d %H:00")
                if time_range == "24h"
                else dt.strftime("%Y-%m-%d")
            )
            st = str(r["status"])
            outcome_counts[st] += 1
            if st in ("completed", "succeeded"):
                activity_map[bucket]["succeeded"] += 1
            elif st == "failed":
                activity_map[bucket]["failed"] += 1
            else:
                activity_map[bucket]["other"] += 1

            wid = str(r["workflow_id"])
            entry = wf_stats.setdefault(
                wid,
                {
                    "workflow_name": str(r["workflow_name"]),
                    "total": 0,
                    "succeeded": 0,
                    "durations": [],
                },
            )
            entry["total"] = int(entry["total"]) + 1
            if st in ("completed", "succeeded"):
                entry["succeeded"] = int(entry["succeeded"]) + 1
            dur_val = int(r["duration_ms"] or 0)
            if dur_val > 0:
                entry["durations"].append(dur_val)  # type: ignore[union-attr]

        execution_activity = [
            ExecutionActivityBucket(
                bucket=b,
                succeeded=vals["succeeded"],
                failed=vals["failed"],
                other=vals["other"],
            )
            for b, vals in sorted(activity_map.items())
        ]

        outcome_distribution = [
            OutcomeDistributionItem(status=st, count=cnt)
            for st, cnt in sorted(outcome_counts.items())
        ]

        # Recovery performance by tier
        tier_map: dict[str, dict[str, int]] = defaultdict(
            lambda: {"succeeded": 0, "failed": 0, "stopped": 0}
        )
        for a in recovery_rows:
            tier_label = {
                "tier1_deterministic": "Tier 1 Deterministic",
                "tier2_semantic": "Tier 2 Semantic",
                "tier3_ai_agent": "Tier 3 Recovery Agent",
                "human_review": "Human Review",
            }.get(str(a["tier"]), str(a["tier"]))
            st = str(a["status"])
            if st == "succeeded":
                tier_map[tier_label]["succeeded"] += 1
            elif st in ("stopped_safely", "cancelled", "rejected"):
                tier_map[tier_label]["stopped"] += 1
            else:
                tier_map[tier_label]["failed"] += 1

        recovery_performance = [
            RecoveryPerformanceBucket(
                tier=t,
                succeeded=vals["succeeded"],
                failed=vals["failed"],
                stopped=vals["stopped"],
            )
            for t, vals in tier_map.items()
        ]

        # Discovery trends
        disc_map: dict[str, int] = defaultdict(int)
        for n in notif_rows:
            if n["notification_type"] not in discovery_types:
                continue
            dt = datetime.fromisoformat(n["created_at"])
            bucket = (
                dt.strftime("%m-%d %H:00")
                if time_range == "24h"
                else dt.strftime("%Y-%m-%d")
            )
            disc_map[bucket] += 1

        discovery_trends = [
            DiscoveryTrendBucket(bucket=b, discoveries=cnt)
            for b, cnt in sorted(disc_map.items())
        ]

        workflow_performance = [
            WorkflowPerformanceRow(
                workflow_id=wid,
                workflow_name=str(vals["workflow_name"]),
                total_executions=int(vals["total"]),
                successful_executions=int(vals["succeeded"]),
                success_rate=round((int(vals["succeeded"]) / int(vals["total"])) * 100.0, 1)
                if int(vals["total"]) > 0
                else None,
                average_duration_ms=int(
                    sum(vals["durations"]) / len(vals["durations"])  # type: ignore[arg-type]
                )
                if vals["durations"]
                else None,
            )
            for wid, vals in wf_stats.items()
        ]
        workflow_performance.sort(key=lambda row: row.total_executions, reverse=True)

        summary = AnalyticsSummaryMetrics(
            total_executions=total_executions,
            manual_executions=manual_executions,
            scheduled_executions=scheduled_executions,
            successful_executions=successful_executions,
            failed_executions=failed_executions,
            partial_executions=partial_executions,
            cancelled_executions=cancelled_executions,
            execution_success_rate=exec_success_rate,
            average_duration_ms=avg_duration_ms,
            recovery_attempts=recovery_attempts_cnt,
            successful_recoveries=successful_recoveries,
            recovery_success_rate=recovery_success_rate,
            active_monitors=active_monitors,
            total_monitors=len(monitor_rows),
            discoveries_count=discoveries_count,
            notifications_count=len(notif_rows),
            ai_invocations=report_ai_calls + recovery_ai_calls + gen_ai_calls,
            total_input_tokens=report_in_tok + gen_in_tok,
            total_output_tokens=report_out_tok + gen_out_tok,
            estimated_cost_usd=round(report_cost + gen_cost, 6),
        )

        return AnalyticsDashboardResponse(
            time_range=time_range,
            summary=summary,
            execution_activity=execution_activity,
            outcome_distribution=outcome_distribution,
            recovery_performance=recovery_performance,
            discovery_trends=discovery_trends,
            workflow_performance=workflow_performance,
        )
