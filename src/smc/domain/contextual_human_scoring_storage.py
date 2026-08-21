"""Immutable storage, provenance, and authenticated-submission evidence for B-D."""

from __future__ import annotations

import json
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_human_scoring_sheet import (
    ContextualCompletedHumanScoringSheet,
    validate_contextual_human_scoring_baseline,
)
from smc.domain.human_scorer_authentication import AuthenticatedHumanScorerPrincipal
from smc.domain.human_scorer_provenance import (
    CANONICAL_HUMAN_SCORER_IDENTITY_V1,
    HumanScorerIdentity,
    derive_human_scorer_identity,
)

_ID = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"


class ContextualCompletedHumanScoringStorageIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXTUAL_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1 = (
    ContextualCompletedHumanScoringStorageIdentity(
        name="canonical_contextual_completed_human_scoring_sheet_storage", version=1
    )
)


class ContextualHumanScoringStorageOutcome(StrEnum):
    STORED = "stored"
    FOUND = "found"
    NOT_FOUND = "not_found"
    FAILED = "failed"


class ContextualHumanScoringStorageFailureReason(StrEnum):
    ALREADY_EXISTS = "already_exists"
    STORAGE_UNAVAILABLE = "storage_unavailable"
    INVALID_STORED_EVIDENCE = "invalid_stored_evidence"
    INVALID_SOURCE_EVIDENCE = "invalid_source_evidence"


class ContextualCompletedHumanScoringSheetStored(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualCompletedHumanScoringStorageIdentity
    outcome: ContextualHumanScoringStorageOutcome
    completed_sheet: InstanceOf[ContextualCompletedHumanScoringSheet]

    @model_validator(mode="after")
    def validate_result(self) -> ContextualCompletedHumanScoringSheetStored:
        _validate_storage_identity(self.format_identity)
        if self.outcome is not ContextualHumanScoringStorageOutcome.STORED:
            raise ValueError("contextual completed sheet storage requires stored")
        return self


class ContextualCompletedHumanScoringSheetFound(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualCompletedHumanScoringStorageIdentity
    outcome: ContextualHumanScoringStorageOutcome
    completed_sheet: InstanceOf[ContextualCompletedHumanScoringSheet]

    @model_validator(mode="after")
    def validate_result(self) -> ContextualCompletedHumanScoringSheetFound:
        _validate_storage_identity(self.format_identity)
        if self.outcome is not ContextualHumanScoringStorageOutcome.FOUND:
            raise ValueError("contextual completed sheet lookup requires found")
        return self


class ContextualCompletedHumanScoringSheetNotFound(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualCompletedHumanScoringStorageIdentity
    outcome: ContextualHumanScoringStorageOutcome
    baseline_identity: BenchmarkBaselineIdentity
    run_id: str = Field(pattern=_ID, strict=True)

    @model_validator(mode="after")
    def validate_result(self) -> ContextualCompletedHumanScoringSheetNotFound:
        _validate_storage_identity(self.format_identity)
        validate_contextual_human_scoring_baseline(self.baseline_identity)
        if self.outcome is not ContextualHumanScoringStorageOutcome.NOT_FOUND:
            raise ValueError("contextual completed sheet absence requires not_found")
        return self


class ContextualHumanScoringStorageFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualCompletedHumanScoringStorageIdentity
    outcome: ContextualHumanScoringStorageOutcome
    baseline_identity: BenchmarkBaselineIdentity
    run_id: str = Field(pattern=_ID, strict=True)
    reason: ContextualHumanScoringStorageFailureReason

    @model_validator(mode="after")
    def validate_result(self) -> ContextualHumanScoringStorageFailure:
        _validate_storage_identity(self.format_identity)
        validate_contextual_human_scoring_baseline(self.baseline_identity)
        if self.outcome is not ContextualHumanScoringStorageOutcome.FAILED:
            raise ValueError("contextual completed sheet failure requires failed")
        return self


type ContextualCompletedHumanScoringStoreResult = (
    ContextualCompletedHumanScoringSheetStored | ContextualHumanScoringStorageFailure
)
type ContextualCompletedHumanScoringLookupResult = (
    ContextualCompletedHumanScoringSheetFound
    | ContextualCompletedHumanScoringSheetNotFound
    | ContextualHumanScoringStorageFailure
)


class ContextualHumanScorerProvenanceIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXTUAL_HUMAN_SCORER_PROVENANCE_V1 = ContextualHumanScorerProvenanceIdentity(
    name="canonical_contextual_human_scorer_provenance", version=1
)


class ContextualHumanScorerProvenance(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualHumanScorerProvenanceIdentity
    baseline_identity: BenchmarkBaselineIdentity
    run_id: str = Field(pattern=_ID, strict=True)
    scorer_identity: InstanceOf[HumanScorerIdentity]
    document_bytes: bytes = Field(strict=True)

    @model_validator(mode="after")
    def validate_provenance(self) -> ContextualHumanScorerProvenance:
        if self.format_identity != CANONICAL_CONTEXTUAL_HUMAN_SCORER_PROVENANCE_V1:
            raise ValueError("contextual provenance requires its supported identity")
        validate_contextual_human_scoring_baseline(self.baseline_identity)
        if self.scorer_identity.format_identity != CANONICAL_HUMAN_SCORER_IDENTITY_V1:
            raise ValueError("contextual provenance requires canonical scorer identity")
        expected = canonical_contextual_human_scorer_provenance_bytes(
            self.baseline_identity, self.run_id, self.scorer_identity
        )
        if self.document_bytes != expected:
            raise ValueError("contextual provenance requires exact canonical bytes")
        return self


def create_contextual_human_scorer_provenance(
    baseline: BenchmarkBaselineIdentity,
    run_id: str,
    principal: AuthenticatedHumanScorerPrincipal,
) -> ContextualHumanScorerProvenance:
    scorer = derive_human_scorer_identity(principal)
    return ContextualHumanScorerProvenance(
        format_identity=CANONICAL_CONTEXTUAL_HUMAN_SCORER_PROVENANCE_V1,
        baseline_identity=baseline,
        run_id=run_id,
        scorer_identity=scorer,
        document_bytes=canonical_contextual_human_scorer_provenance_bytes(baseline, run_id, scorer),
    )


def canonical_contextual_human_scorer_provenance_bytes(
    baseline: BenchmarkBaselineIdentity,
    run_id: str,
    scorer: HumanScorerIdentity,
) -> bytes:
    value = {
        "format_identity": CANONICAL_CONTEXTUAL_HUMAN_SCORER_PROVENANCE_V1.model_dump(mode="json"),
        "baseline_identity": baseline.value,
        "run_id": run_id,
        "scorer_identity": scorer.model_dump(mode="json"),
    }
    return (
        json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":")) + "\n"
    ).encode()


def decode_contextual_human_scorer_provenance(
    document_bytes: bytes,
) -> ContextualHumanScorerProvenance:
    if document_bytes.startswith(b"\xef\xbb\xbf"):
        raise ValueError("contextual provenance cannot contain a UTF-8 BOM")
    value = json.loads(
        document_bytes.decode("utf-8", errors="strict"), object_pairs_hook=_reject_duplicates
    )
    if not isinstance(value, dict) or tuple(value) != (
        "format_identity",
        "baseline_identity",
        "run_id",
        "scorer_identity",
    ):
        raise ValueError("contextual provenance requires exact fields")
    return ContextualHumanScorerProvenance(
        format_identity=ContextualHumanScorerProvenanceIdentity.model_validate(
            value["format_identity"]
        ),
        baseline_identity=BenchmarkBaselineIdentity(value["baseline_identity"]),
        run_id=value["run_id"],
        scorer_identity=HumanScorerIdentity.model_validate(value["scorer_identity"]),
        document_bytes=document_bytes,
    )


class ContextualAuthenticatedSubmissionIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXTUAL_AUTHENTICATED_SUBMISSION_V1 = ContextualAuthenticatedSubmissionIdentity(
    name="canonical_contextual_authenticated_human_scoring_sheet_submission", version=1
)


class ContextualAuthenticatedSubmissionOutcome(StrEnum):
    AUTHENTICATED_AND_STORED = "authenticated_and_stored"


class ContextualAuthenticatedSubmissionSuccess(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualAuthenticatedSubmissionIdentity
    outcome: ContextualAuthenticatedSubmissionOutcome
    authenticated_principal: InstanceOf[AuthenticatedHumanScorerPrincipal]
    stored_result: InstanceOf[ContextualCompletedHumanScoringSheetStored]

    @model_validator(mode="after")
    def validate_result(self) -> ContextualAuthenticatedSubmissionSuccess:
        if self.format_identity != CANONICAL_CONTEXTUAL_AUTHENTICATED_SUBMISSION_V1:
            raise ValueError("contextual authenticated submission requires its identity")
        return self


def _validate_storage_identity(identity: ContextualCompletedHumanScoringStorageIdentity) -> None:
    if identity != CANONICAL_CONTEXTUAL_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1:
        raise ValueError("contextual completed sheet storage requires its identity")


def _reject_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate contextual provenance key")
        value[key] = item
    return value
