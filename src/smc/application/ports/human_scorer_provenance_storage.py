"""Raw SQLite-independent seams for atomic scorer provenance persistence."""

from typing import Protocol


class HumanScorerProvenanceInvalidStoredEvidenceError(Exception):
    """Argument-free marker for invalid stored provenance evidence."""

    def __init__(self) -> None:
        super().__init__()


type ExistingHumanScorerProvenanceDocuments = tuple[bytes | None, bytes | None]


class HumanScorerProvenanceJointStoragePort(Protocol):
    def create(
        self,
        run_id: str,
        completed_sheet_document_bytes: bytes,
        provenance_document_bytes: bytes,
    ) -> ExistingHumanScorerProvenanceDocuments | None: ...


class HumanScorerProvenanceStoragePort(Protocol):
    def get(self, run_id: str) -> bytes | None: ...
