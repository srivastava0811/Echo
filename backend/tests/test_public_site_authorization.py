import pytest

from app.core.config import Settings
from app.core.exceptions import AppError
from app.schemas.schedule import ScheduleConfig
from app.scheduling.schedule_validator import validate_schedule_for_origins


def test_public_execution_origin_can_be_recorded_without_becoming_a_local_demo():
    settings = Settings(_env_file=None)
    assert "https://huggingface.co" in settings.authorized_recording_origins
    assert "https://huggingface.co" not in settings.allowed_demo_origins


@pytest.mark.parametrize("seconds", [30, 60])
def test_huggingface_supports_short_demo_intervals(seconds):
    schedule = ScheduleConfig(schedule_type="interval", interval_seconds=seconds)
    assert validate_schedule_for_origins(schedule, workflow_origins=["https://huggingface.co"],
        allowed_demo_origins=["http://localhost:8080"]) == schedule


@pytest.mark.parametrize("origins", [["https://example.com"], ["https://huggingface.co.evil.test"],
    ["https://huggingface.co", "https://example.com"], []])
def test_other_external_origins_cannot_use_short_intervals(origins):
    with pytest.raises(AppError) as caught:
        validate_schedule_for_origins(ScheduleConfig(schedule_type="interval", interval_seconds=30),
            workflow_origins=origins, allowed_demo_origins=["http://localhost:8080"])
    assert caught.value.code == "SCHEDULE_FREQUENCY_RESTRICTED"
