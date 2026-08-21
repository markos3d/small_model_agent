"""Raw byte seam for atomic contextual human-scoring evidence."""

from typing import Protocol

from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity

type ExistingContextualHumanScoringDocuments = tuple[bytes | None, bytes | None]


class ContextualHumanScoringInvalidStoredEvidenceError(Exception):
    def __init__(self) -> None:
        super().__init__()


class ContextualHumanScoringStoragePort(Protocol):
    def create(
        self,
        baseline_identity: BenchmarkBaselineIdentity,
        run_id: str,
        completed_sheet_document_bytes: bytes,
        provenance_document_bytes: bytes,
    ) -> ExistingContextualHumanScoringDocuments | None: ...

    def get(
        self, baseline_identity: BenchmarkBaselineIdentity, run_id: str
    ) -> ExistingContextualHumanScoringDocuments: ...
