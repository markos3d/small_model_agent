from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from smc.domain.artifact import RepositoryArtifact
from smc.domain.fingerprint import SourceFingerprint
from smc.domain.relationship import ArtifactRelationship


class ScanStatus(StrEnum):
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class ScanRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str = Field(min_length=1)
    repository_id: str = Field(min_length=1)
    started_at: datetime
    completed_at: datetime | None = None
    status: ScanStatus
    schema_version: int = Field(ge=1)

    @model_validator(mode="after")
    def validate_timestamps(self) -> "ScanRecord":
        if self.status is ScanStatus.COMPLETED:
            if self.completed_at is None:
                raise ValueError("completed scans require a completion timestamp")
            if self.completed_at < self.started_at:
                raise ValueError("scan completion timestamp cannot precede its start")
        elif self.completed_at is not None:
            raise ValueError("only completed scans may have a completion timestamp")
        return self


class RepositoryScanSnapshot(BaseModel):
    """Complete reproducible repository state committed by one successful scan."""

    model_config = ConfigDict(frozen=True)

    scan: ScanRecord
    artifacts: tuple[RepositoryArtifact, ...] = ()
    relationships: tuple[ArtifactRelationship, ...] = ()
    fingerprints: tuple[SourceFingerprint, ...] = ()

    @model_validator(mode="after")
    def validate_snapshot(self) -> "RepositoryScanSnapshot":
        if self.scan.status is not ScanStatus.COMPLETED:
            raise ValueError("repository snapshots require a completed scan")

        artifact_ids: set[str] = set()
        logical_identities: set[tuple[str, str, tuple[str, ...]]] = set()
        for artifact in self.artifacts:
            if artifact.id in artifact_ids:
                raise ValueError(f"duplicate artifact id in scan: {artifact.id}")
            logical_identity = (artifact.path, artifact.artifact_type, artifact.symbols)
            if logical_identity in logical_identities:
                raise ValueError(
                    "conflicting artifact identity in scan: "
                    f"{artifact.path} ({artifact.artifact_type})"
                )
            artifact_ids.add(artifact.id)
            logical_identities.add(logical_identity)

        relationship_identities: set[tuple[str, str, str]] = set()
        for relationship in self.relationships:
            if (
                relationship.source_id not in artifact_ids
                or relationship.target_id not in artifact_ids
            ):
                raise ValueError(
                    "relationship endpoints must belong to artifacts in the same scan: "
                    f"{relationship.source_id} -> {relationship.target_id}"
                )
            identity = (
                relationship.source_id,
                relationship.kind.value,
                relationship.target_id,
            )
            if identity in relationship_identities:
                raise ValueError(
                    "duplicate or conflicting relationship in scan: "
                    f"{relationship.source_id} {relationship.kind.value} "
                    f"{relationship.target_id}"
                )
            relationship_identities.add(identity)

        fingerprint_paths = [fingerprint.path for fingerprint in self.fingerprints]
        if len(set(fingerprint_paths)) != len(fingerprint_paths):
            raise ValueError("fingerprint paths must be unique within a scan")
        return self
