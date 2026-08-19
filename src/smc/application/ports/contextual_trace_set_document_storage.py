"""Persistence-neutral byte-document seam for contextual trace sets."""

from typing import Protocol

from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity


class ContextualTraceSetInvalidStoredEvidenceError(Exception):
    """Bare marker for a present value that cannot cross the byte seam."""

    def __init__(self) -> None:
        super().__init__()


class ContextualTraceSetDocumentStoragePort(Protocol):
    def create(
        self,
        baseline_identity: BenchmarkBaselineIdentity,
        run_id: str,
        document_bytes: bytes,
    ) -> bytes | None: ...

    def get(
        self,
        baseline_identity: BenchmarkBaselineIdentity,
        run_id: str,
    ) -> bytes | None: ...
