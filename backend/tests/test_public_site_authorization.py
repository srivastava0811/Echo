from datetime import datetime, timedelta, timezone

import pytest

from app.core.config import Settings
from app.core.exceptions import AppError
from app.schemas.monitor import MonitorExecutionPolicy
from app.schemas.schedule import ScheduleConfig
from app.scheduling.schedule_validator import (
    build_apscheduler_trigger,
    compute_next_run_at,
    validate_schedule_for_origins,
)


def test_public_execution_origin_can_be_recorded_without_becoming_a_local_demo():
    settings = Settings(_env_file=None)
    assert "https://huggingface.co" in settings.authorized_recording_origins
    assert "https://news.ycombinator.com" in settings.authorized_recording_origins
    assert "https://finance.yahoo.com" in settings.authorized_recording_origins
    assert "https://huggingface.co" not in settings.allowed_demo_origins


@pytest.mark.parametrize("seconds", [15, 30, 60])
@pytest.mark.parametrize("origin", ["https://huggingface.co", "https://news.ycombinator.com", "https://finance.yahoo.com"])
def test_public_demo_supports_short_demo_intervals(seconds, origin):
    schedule = ScheduleConfig(schedule_type="interval", interval_seconds=seconds)
    assert validate_schedule_for_origins(schedule, workflow_origins=[origin],
        allowed_demo_origins=["http://localhost:8080"]) == schedule


@pytest.mark.parametrize("origins", [["https://example.com"], ["https://huggingface.co.evil.test"],
    ["https://huggingface.co", "https://example.com"], []])
@pytest.mark.parametrize("seconds", [15, 30, 60])
def test_other_external_origins_cannot_use_short_intervals(origins, seconds):
    with pytest.raises(AppError) as caught:
        validate_schedule_for_origins(ScheduleConfig(schedule_type="interval", interval_seconds=seconds),
            workflow_origins=origins, allowed_demo_origins=["http://localhost:8080"])
    assert caught.value.code == "SCHEDULE_FREQUENCY_RESTRICTED"


def test_fifteen_second_demo_trigger_and_hourly_capacity():
    now = datetime(2026, 12, 15, 22, 0, tzinfo=timezone.utc)
    schedule = ScheduleConfig(schedule_type="interval", interval_seconds=15, is_demo_interval=True)
    validate_schedule_for_origins(schedule, workflow_origins=["http://localhost:8080"],
        allowed_demo_origins=["http://localhost:8080"])
    assert build_apscheduler_trigger(schedule).interval == timedelta(seconds=15)
    assert compute_next_run_at(schedule, after_utc=now) == now + timedelta(seconds=15)
    assert MonitorExecutionPolicy(max_runs_per_hour=240).max_runs_per_hour == 3600 // 15
