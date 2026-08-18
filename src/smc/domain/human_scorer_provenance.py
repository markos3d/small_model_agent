"""Canonical durable human-scorer identity and immutable run provenance."""

from __future__ import annotations

import json
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, PrivateAttr, model_validator

from smc.domain.human_scorer_authentication import AuthenticatedHumanScorerPrincipal
from smc.domain.user_prompt_only_human_scoring_sheet_ingestion import (
    UserPromptOnlyCompletedHumanScoringSheet,
)

_IDENTIFIER_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"


class HumanScorerIdentityFormatIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_HUMAN_SCORER_IDENTITY_V1 = HumanScorerIdentityFormatIdentity(
    name="canonical_human_scorer_identity",
    version=1,
)


class HumanScorerIdentity(BaseModel):
    """Durable issuer-scoped identity derived from authenticated evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: HumanScorerIdentityFormatIdentity
    issuer_id: str = Field(min_length=1, pattern=_IDENTIFIER_PATTERN, strict=True)
    principal_id: str = Field(min_length=1, pattern=_IDENTIFIER_PATTERN, strict=True)
    _authenticated_principal: AuthenticatedHumanScorerPrincipal | None = PrivateAttr(default=None)

    @model_validator(mode="after")
    def validate_identity(self) -> HumanScorerIdentity:
        if self.format_identity != CANONICAL_HUMAN_SCORER_IDENTITY_V1:
            raise ValueError("human scorer identity requires the supported identity")
        return self

    @property
    def authenticated_principal(self) -> AuthenticatedHumanScorerPrincipal | None:
        """Return derivation evidence when this value was created from authentication."""

        return self._authenticated_principal


def derive_human_scorer_identity(
    principal: AuthenticatedHumanScorerPrincipal,
) -> HumanScorerIdentity:
    """Derive the only durable scorer identity from authenticated-principal evidence."""

    identity = HumanScorerIdentity(
        format_identity=CANONICAL_HUMAN_SCORER_IDENTITY_V1,
        issuer_id=principal.issuer_id,
        principal_id=principal.principal_id,
    )
    identity._authenticated_principal = principal
    return identity


class HumanScorerProvenanceFormatIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORER_PROVENANCE_V1 = HumanScorerProvenanceFormatIdentity(
    name="canonical_user_prompt_only_human_scorer_provenance",
    version=1,
)


class UserPromptOnlyHumanScorerProvenance(BaseModel):
    """One immutable scorer binding owned by a completed-sheet run ID."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: HumanScorerProvenanceFormatIdentity
    run_id: str = Field(min_length=1, pattern=_IDENTIFIER_PATTERN, strict=True)
    scorer_identity: InstanceOf[HumanScorerIdentity]
    document_bytes: bytes

    @model_validator(mode="after")
    def validate_provenance(self) -> UserPromptOnlyHumanScorerProvenance:
        if self.format_identity != CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORER_PROVENANCE_V1:
            raise ValueError("human scorer provenance requires the supported identity")
        if self.document_bytes != canonical_human_scorer_provenance_json_bytes(
            self.run_id, self.scorer_identity
        ):
            raise ValueError("human scorer provenance requires its exact canonical document")
        return self


def create_human_scorer_provenance(
    run_id: str,
    principal: AuthenticatedHumanScorerPrincipal,
) -> UserPromptOnlyHumanScorerProvenance:
    scorer_identity = derive_human_scorer_identity(principal)
    return UserPromptOnlyHumanScorerProvenance(
        format_identity=CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORER_PROVENANCE_V1,
        run_id=run_id,
        scorer_identity=scorer_identity,
        document_bytes=canonical_human_scorer_provenance_json_bytes(run_id, scorer_identity),
    )


def canonical_human_scorer_provenance_json_bytes(
    run_id: str,
    scorer_identity: HumanScorerIdentity,
) -> bytes:
    value = {
        "format_identity": (
            CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORER_PROVENANCE_V1.model_dump(mode="json")
        ),
        "run_id": run_id,
        "scorer_identity": scorer_identity.model_dump(mode="json"),
    }
    return (
        json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":")) + "\n"
    ).encode("utf-8")


def decode_canonical_human_scorer_provenance(
    document_bytes: bytes,
) -> UserPromptOnlyHumanScorerProvenance:
    """Decode only the exact compact version 1 provenance representation."""

    if document_bytes.startswith(b"\xef\xbb\xbf"):
        raise ValueError("provenance must not contain a UTF-8 BOM")
    text = document_bytes.decode("utf-8", errors="strict")
    value = json.loads(text, object_pairs_hook=_reject_duplicate_keys)
    if not isinstance(value, dict) or tuple(value) != (
        "format_identity",
        "run_id",
        "scorer_identity",
    ):
        raise ValueError("provenance requires its exact fields in canonical order")
    scorer_value = value["scorer_identity"]
    if not isinstance(scorer_value, dict) or tuple(scorer_value) != (
        "format_identity",
        "issuer_id",
        "principal_id",
    ):
        raise ValueError("provenance requires one canonical scorer identity")
    scorer_identity = HumanScorerIdentity.model_validate(scorer_value)
    provenance = UserPromptOnlyHumanScorerProvenance(
        format_identity=HumanScorerProvenanceFormatIdentity.model_validate(
            value["format_identity"]
        ),
        run_id=value["run_id"],
        scorer_identity=scorer_identity,
        document_bytes=document_bytes,
    )
    return provenance


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate provenance JSON key")
        value[key] = item
    return value


class HumanScorerProvenanceStorageIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_HUMAN_SCORER_PROVENANCE_STORAGE_V1 = HumanScorerProvenanceStorageIdentity(
    name="canonical_human_scorer_provenance_storage",
    version=1,
)


class HumanScorerProvenanceStorageOutcome(StrEnum):
    FOUND = "found"
    NOT_FOUND = "not_found"
    FAILED = "failed"


class HumanScorerProvenanceStorageFailureReason(StrEnum):
    INVALID_RUN_ID = "invalid_run_id"
    INVALID_STORED_EVIDENCE = "invalid_stored_evidence"
    STORAGE_UNAVAILABLE = "storage_unavailable"


class HumanScorerProvenanceFound(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: HumanScorerProvenanceStorageIdentity
    outcome: HumanScorerProvenanceStorageOutcome
    provenance: InstanceOf[UserPromptOnlyHumanScorerProvenance]
    completed_sheet: InstanceOf[UserPromptOnlyCompletedHumanScoringSheet]

    @model_validator(mode="after")
    def validate_found(self) -> HumanScorerProvenanceFound:
        _validate_storage_identity(self.format_identity)
        if self.outcome is not HumanScorerProvenanceStorageOutcome.FOUND:
            raise ValueError("found scorer provenance requires the found outcome")
        if self.provenance.run_id != self.completed_sheet.source_trace_set.run_id:
            raise ValueError("provenance and completed sheet must share one run ID")
        return self


class HumanScorerProvenanceNotFound(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: HumanScorerProvenanceStorageIdentity
    outcome: HumanScorerProvenanceStorageOutcome
    run_id: str = Field(min_length=1, pattern=_IDENTIFIER_PATTERN, strict=True)

    @model_validator(mode="after")
    def validate_not_found(self) -> HumanScorerProvenanceNotFound:
        _validate_storage_identity(self.format_identity)
        if self.outcome is not HumanScorerProvenanceStorageOutcome.NOT_FOUND:
            raise ValueError("absent scorer provenance requires the not_found outcome")
        return self


class HumanScorerProvenanceStorageFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: HumanScorerProvenanceStorageIdentity
    outcome: HumanScorerProvenanceStorageOutcome
    run_id: str = Field(strict=True)
    reason: HumanScorerProvenanceStorageFailureReason

    @model_validator(mode="after")
    def validate_failure(self) -> HumanScorerProvenanceStorageFailure:
        _validate_storage_identity(self.format_identity)
        if self.outcome is not HumanScorerProvenanceStorageOutcome.FAILED:
            raise ValueError("scorer provenance failure requires the failed outcome")
        return self


type HumanScorerProvenanceLookupResult = (
    HumanScorerProvenanceFound | HumanScorerProvenanceNotFound | HumanScorerProvenanceStorageFailure
)


def _validate_storage_identity(identity: HumanScorerProvenanceStorageIdentity) -> None:
    if identity != CANONICAL_HUMAN_SCORER_PROVENANCE_STORAGE_V1:
        raise ValueError("scorer provenance storage requires the supported identity")
