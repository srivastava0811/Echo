"""Abstract repository interface so SQLite can later be swapped for Supabase."""

from abc import ABC, abstractmethod

from app.schemas.recording import RecordingSession, RecordingSummary


class RecordingRepository(ABC):
    """Persistence contract for Echo recording sessions."""

    @abstractmethod
    def initialize(self) -> None:
        """Initialize storage schema or connections."""

    @abstractmethod
    def create(self, session: RecordingSession) -> RecordingSession:
        """Persist a new recording session."""

    @abstractmethod
    def list_summaries(self) -> list[RecordingSummary]:
        """Return all recordings ordered newest-first."""

    @abstractmethod
    def get_by_id(self, recording_id: str) -> RecordingSession | None:
        """Retrieve a full recording session by ID, or None if not found."""

    @abstractmethod
    def delete_by_id(self, recording_id: str) -> bool:
        """Delete a recording by ID. Returns True if a row was removed."""

    @abstractmethod
    def count(self) -> int:
        """Return total number of stored recordings."""

    @abstractmethod
    def health_check(self) -> bool:
        """Verify storage connectivity."""
