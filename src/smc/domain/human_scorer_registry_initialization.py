"""Closed evidence for local human-scorer registry initialization."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class LocalHumanScorerAuthenticationRegistryInitializationIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_LOCAL_HUMAN_SCORER_AUTHENTICATION_REGISTRY_INITIALIZATION_V1 = (
    LocalHumanScorerAuthenticationRegistryInitializationIdentity(
        name="canonical_local_human_scorer_authentication_registry_initialization",
        version=1,
    )
)


class LocalHumanScorerAuthenticationRegistryInitializationOutcome(StrEnum):
    INITIALIZED = "initialized"
    INVALID_INPUT = "invalid_input"
    UNAVAILABLE = "unavailable"
    REFUSED = "refused"
    FAILED = "failed"


class LocalHumanScorerAuthenticationRegistryInitializationFailureReason(StrEnum):
    INVALID_ISSUER_ID = "invalid_issuer_id"
    INVALID_PRINCIPAL_ID = "invalid_principal_id"
    UNSAFE_AUTHENTICATION_PROOF = "unsafe_authentication_proof"
    AUTHENTICATION_PROOF_UNAVAILABLE = "authentication_proof_unavailable"
    REGISTRY_DESTINATION_UNAVAILABLE = "registry_destination_unavailable"
    REGISTRY_ALREADY_EXISTS = "registry_already_exists"
    REGISTRY_STORAGE_FAILURE = "registry_storage_failure"


_Outcome = LocalHumanScorerAuthenticationRegistryInitializationOutcome
_Reason = LocalHumanScorerAuthenticationRegistryInitializationFailureReason


class LocalHumanScorerAuthenticationRegistryInitialized(BaseModel):
    """Sanitized success evidence with no identifier or credential material."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: LocalHumanScorerAuthenticationRegistryInitializationIdentity
    outcome: LocalHumanScorerAuthenticationRegistryInitializationOutcome

    @model_validator(mode="after")
    def validate_success(self) -> "LocalHumanScorerAuthenticationRegistryInitialized":
        if (
            self.format_identity
            != CANONICAL_LOCAL_HUMAN_SCORER_AUTHENTICATION_REGISTRY_INITIALIZATION_V1
        ):
            raise ValueError("registry initialization requires the supported identity")
        if (
            self.outcome
            is not LocalHumanScorerAuthenticationRegistryInitializationOutcome.INITIALIZED
        ):
            raise ValueError("registry initialization success requires initialized outcome")
        return self


class LocalHumanScorerAuthenticationRegistryInitializationFailure(BaseModel):
    """Sanitized closed failure with one outcome-matching reason."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: LocalHumanScorerAuthenticationRegistryInitializationIdentity
    outcome: LocalHumanScorerAuthenticationRegistryInitializationOutcome
    reason: LocalHumanScorerAuthenticationRegistryInitializationFailureReason

    @model_validator(mode="after")
    def validate_failure(
        self,
    ) -> "LocalHumanScorerAuthenticationRegistryInitializationFailure":
        if (
            self.format_identity
            != CANONICAL_LOCAL_HUMAN_SCORER_AUTHENTICATION_REGISTRY_INITIALIZATION_V1
        ):
            raise ValueError("registry initialization requires the supported identity")
        expected = {
            _Reason.INVALID_ISSUER_ID: _Outcome.INVALID_INPUT,
            _Reason.INVALID_PRINCIPAL_ID: _Outcome.INVALID_INPUT,
            _Reason.UNSAFE_AUTHENTICATION_PROOF: _Outcome.INVALID_INPUT,
            _Reason.AUTHENTICATION_PROOF_UNAVAILABLE: _Outcome.UNAVAILABLE,
            _Reason.REGISTRY_DESTINATION_UNAVAILABLE: _Outcome.UNAVAILABLE,
            _Reason.REGISTRY_ALREADY_EXISTS: _Outcome.REFUSED,
            _Reason.REGISTRY_STORAGE_FAILURE: _Outcome.FAILED,
        }[self.reason]
        if self.outcome is not expected:
            raise ValueError("registry initialization failure outcome and reason must match")
        return self
