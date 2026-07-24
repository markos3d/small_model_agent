from __future__ import annotations

import hashlib
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator

FINGERPRINT_SCHEMA_VERSION = 1
FINGERPRINT_ALGORITHM_VERSION = 1


class FingerprintAlgorithm(StrEnum):
    SHA256 = "sha256"


class SourceFingerprint(BaseModel):
    """Versioned identity of the exact text supplied to source parsers."""

    model_config = ConfigDict(frozen=True)

    schema_version: int = Field(ge=1)
    path: str = Field(min_length=1)
    algorithm: FingerprintAlgorithm
    algorithm_version: int = Field(ge=1)
    digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    size_bytes: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_repository_relative_path(self) -> SourceFingerprint:
        parts = self.path.split("/")
        if (
            "\\" in self.path
            or self.path.startswith("/")
            or any(part in {"", ".", ".."} for part in parts)
        ):
            raise ValueError("fingerprint path must be a normalized repository-relative path")
        return self


class IncrementalDecisionKind(StrEnum):
    NEW = "new"
    CHANGED = "changed"
    UNCHANGED = "unchanged"
    DELETED = "deleted"


class IncrementalReason(StrEnum):
    NO_PREVIOUS_FINGERPRINT = "no_previous_fingerprint"
    CONTENT_FINGERPRINT_CHANGED = "content_fingerprint_changed"
    FINGERPRINT_VERSION_CHANGED = "fingerprint_version_changed"
    FINGERPRINT_MATCHES = "fingerprint_matches"
    SOURCE_MISSING_FROM_SCAN = "source_missing_from_scan"


class IncrementalScanDecision(BaseModel):
    model_config = ConfigDict(frozen=True)

    path: str = Field(min_length=1)
    decision: IncrementalDecisionKind
    reason: IncrementalReason
    requires_parsing: bool
    current: SourceFingerprint | None = None
    previous: SourceFingerprint | None = None

    @model_validator(mode="after")
    def validate_decision_shape(self) -> IncrementalScanDecision:
        expected_parse = self.decision in {
            IncrementalDecisionKind.NEW,
            IncrementalDecisionKind.CHANGED,
        }
        if self.requires_parsing is not expected_parse:
            raise ValueError("requires_parsing is inconsistent with the incremental decision")
        if self.decision is IncrementalDecisionKind.NEW:
            valid_records = self.current is not None and self.previous is None
        elif self.decision is IncrementalDecisionKind.DELETED:
            valid_records = self.current is None and self.previous is not None
        else:
            valid_records = self.current is not None and self.previous is not None
        if not valid_records:
            raise ValueError("fingerprint records are inconsistent with the incremental decision")
        if self.current is not None and self.current.path != self.path:
            raise ValueError("current fingerprint path does not match decision path")
        if self.previous is not None and self.previous.path != self.path:
            raise ValueError("previous fingerprint path does not match decision path")
        return self


def fingerprint_source_text(
    path: str,
    text: str,
    *,
    size_bytes: int,
) -> SourceFingerprint:
    """Hash parser-visible UTF-8 text with the current fingerprint contract."""

    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return SourceFingerprint(
        schema_version=FINGERPRINT_SCHEMA_VERSION,
        path=path,
        algorithm=FingerprintAlgorithm.SHA256,
        algorithm_version=FINGERPRINT_ALGORITHM_VERSION,
        digest=digest,
        size_bytes=size_bytes,
    )
