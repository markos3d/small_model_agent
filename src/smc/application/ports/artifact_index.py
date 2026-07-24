from collections.abc import Sequence
from typing import Protocol

from smc.domain.artifact import RepositoryArtifact
from smc.domain.fingerprint import SourceFingerprint
from smc.domain.relationship import ArtifactRelationship
from smc.domain.scan import RepositoryScanSnapshot, ScanRecord


class ArtifactIndexPort(Protocol):
    def initialize(self) -> None: ...

    def load_active_fingerprints(self, repository_id: str) -> tuple[SourceFingerprint, ...]: ...

    def load_latest_completed_scan(self, repository_id: str) -> RepositoryScanSnapshot | None: ...

    def load_completed_scan(
        self, repository_id: str, scan_id: str
    ) -> RepositoryScanSnapshot | None: ...

    def load_completed_scan_history(self, repository_id: str) -> tuple[ScanRecord, ...]: ...

    def store_completed_scan(
        self,
        scan: ScanRecord,
        artifacts: Sequence[RepositoryArtifact],
        relationships: Sequence[ArtifactRelationship],
        fingerprints: Sequence[SourceFingerprint] = (),
    ) -> None: ...
