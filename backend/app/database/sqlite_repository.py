"""Local SQLite implementation of RecordingRepository for Phase 1."""

from datetime import datetime
import json
from pathlib import Path
import sqlite3

from app.core.exceptions import AppError
from app.database.base import RecordingRepository
from app.schemas.recording import (
    BrowserEvent,
    ProcessingStats,
    RecordingSession,
    RecordingStatus,
    RecordingSummary,
)


class SQLiteRecordingRepository(RecordingRepository):
    """Stores structured recordings safely in a local SQLite database."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        return conn

    def initialize(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS recordings (
                    id TEXT PRIMARY KEY,
                    schema_version TEXT NOT NULL,
                    name TEXT NOT NULL,
                    description TEXT,
                    status TEXT NOT NULL,
                    authorized_origin TEXT NOT NULL,
                    start_url TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    completed_at TEXT,
                    created_at TEXT NOT NULL,
                    duration_ms INTEGER NOT NULL,
                    event_count INTEGER NOT NULL,
                    processing_stats_json TEXT NOT NULL,
                    events_json TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_recordings_created_at
                ON recordings (created_at DESC);
                """
            )
            conn.commit()

    def create(self, session: RecordingSession) -> RecordingSession:
        events_json = json.dumps(
            [event.model_dump(mode="json") for event in session.events]
        )
        stats_json = session.processing_stats.model_dump_json()

        with self._connect() as conn:
            try:
                conn.execute(
                    """
                    INSERT INTO recordings (
                        id, schema_version, name, description, status,
                        authorized_origin, start_url, started_at, completed_at,
                        created_at, duration_ms, event_count,
                        processing_stats_json, events_json
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        session.id,
                        session.schema_version,
                        session.name,
                        session.description,
                        session.status.value,
                        session.authorized_origin,
                        session.start_url,
                        session.started_at.isoformat(),
                        session.completed_at.isoformat()
                        if session.completed_at
                        else None,
                        session.created_at.isoformat(),
                        session.duration_ms,
                        session.event_count,
                        stats_json,
                        events_json,
                    ),
                )
                conn.commit()
            except sqlite3.IntegrityError as exc:
                raise AppError(
                    code="RECORDING_ALREADY_EXISTS",
                    message=f"Recording '{session.id}' already exists.",
                    status_code=409,
                ) from exc
        return session

    def list_summaries(self) -> list[RecordingSummary]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    id, schema_version, name, description, status,
                    authorized_origin, start_url, created_at,
                    duration_ms, event_count
                FROM recordings
                ORDER BY created_at DESC;
                """
            ).fetchall()

        return [
            RecordingSummary(
                schema_version=row["schema_version"],
                id=row["id"],
                name=row["name"],
                description=row["description"],
                status=RecordingStatus(row["status"]),
                authorized_origin=row["authorized_origin"],
                start_url=row["start_url"],
                created_at=datetime.fromisoformat(row["created_at"]),
                duration_ms=row["duration_ms"],
                event_count=row["event_count"],
            )
            for row in rows
        ]

    def get_by_id(self, recording_id: str) -> RecordingSession | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT
                    id, schema_version, name, description, status,
                    authorized_origin, start_url, started_at, completed_at,
                    created_at, duration_ms, event_count,
                    processing_stats_json, events_json
                FROM recordings
                WHERE id = ?;
                """,
                (recording_id,),
            ).fetchone()

        if row is None:
            return None

        events = [
            BrowserEvent.model_validate(item)
            for item in json.loads(row["events_json"])
        ]
        stats = ProcessingStats.model_validate_json(row["processing_stats_json"])
        return RecordingSession(
            schema_version=row["schema_version"],
            id=row["id"],
            name=row["name"],
            description=row["description"],
            status=RecordingStatus(row["status"]),
            authorized_origin=row["authorized_origin"],
            start_url=row["start_url"],
            started_at=datetime.fromisoformat(row["started_at"]),
            completed_at=datetime.fromisoformat(row["completed_at"])
            if row["completed_at"]
            else None,
            created_at=datetime.fromisoformat(row["created_at"]),
            duration_ms=row["duration_ms"],
            event_count=row["event_count"],
            events=events,
            processing_stats=stats,
        )

    def delete_by_id(self, recording_id: str) -> bool:
        with self._connect() as conn:
            cursor = conn.execute(
                "DELETE FROM recordings WHERE id = ?;",
                (recording_id,),
            )
            conn.commit()
            return cursor.rowcount > 0

    def count(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS total FROM recordings;").fetchone()
            return int(row["total"]) if row is not None else 0

    def health_check(self) -> bool:
        try:
            with self._connect() as conn:
                conn.execute("SELECT 1;").fetchone()
            return True
        except sqlite3.Error:
            return False
