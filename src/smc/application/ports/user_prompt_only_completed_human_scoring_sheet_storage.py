"""Raw-document seam for immutable completed human scoring sheets."""

from typing import Protocol


class UserPromptOnlyCompletedHumanScoringSheetInvalidStoredEvidenceError(Exception):
    """Argument-free marker for a stored document that cannot cross the seam."""

    def __init__(self) -> None:
        super().__init__()


class UserPromptOnlyCompletedHumanScoringSheetStoragePort(Protocol):
    """Create and read one exact completed-sheet document per suite run ID."""

    def create(self, run_id: str, document_bytes: bytes) -> bytes | None: ...

    def get(self, run_id: str) -> bytes | None: ...
