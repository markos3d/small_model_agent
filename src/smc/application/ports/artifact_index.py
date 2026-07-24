from collections.abc import Sequence
from typing import Protocol

from smc.domain.artifact import RepositoryArtifact
from smc.domain.relationship import ArtifactRelationship
from smc.domain.scan import ScanRecord


class ArtifactIndexPort(Protocol):
    def initialize(self) -> None: ...

    def store_completed_scan(
        self,
        scan: ScanRecord,
        artifacts: Sequence[RepositoryArtifact],
        relationships: Sequence[ArtifactRelationship],
    ) -> None: ...
