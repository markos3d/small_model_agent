"""Closed authenticated human-scorer principal and submission evidence."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.user_prompt_only_completed_human_scoring_sheet_storage import (
    UserPromptOnlyCompletedHumanScoringSheetStored,
)

_IDENTIFIER_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"


class AuthenticatedHumanScorerPrincipalIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_AUTHENTICATED_HUMAN_SCORER_PRINCIPAL_V1 = AuthenticatedHumanScorerPrincipalIdentity(
    name="canonical_authenticated_human_scorer_principal",
    version=1,
)


class AuthenticatedHumanScorerPrincipal(BaseModel):
    """Minimal issuer-scoped evidence returned by successful authentication."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: AuthenticatedHumanScorerPrincipalIdentity
    issuer_id: str = Field(min_length=1, pattern=_IDENTIFIER_PATTERN, strict=True)
    principal_id: str = Field(min_length=1, pattern=_IDENTIFIER_PATTERN, strict=True)

    @model_validator(mode="after")
    def validate_identity(self) -> "AuthenticatedHumanScorerPrincipal":
        if self.format_identity != CANONICAL_AUTHENTICATED_HUMAN_SCORER_PRINCIPAL_V1:
            raise ValueError("authenticated principal requires the supported identity")
        return self


class AuthenticatedHumanScoringSheetSubmissionIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_AUTHENTICATED_HUMAN_SCORING_SHEET_SUBMISSION_V1 = (
    AuthenticatedHumanScoringSheetSubmissionIdentity(
        name="canonical_authenticated_human_scoring_sheet_submission",
        version=1,
    )
)


class AuthenticatedHumanScoringSheetSubmissionOutcome(StrEnum):
    AUTHENTICATED_AND_STORED = "authenticated_and_stored"
    FAILED = "failed"


class AuthenticatedHumanScoringSheetSubmissionFailureReason(StrEnum):
    AUTHENTICATION_FAILED = "authentication_failed"
    AUTHENTICATION_UNAVAILABLE = "authentication_unavailable"


class AuthenticatedHumanScoringSheetSubmissionSuccess(BaseModel):
    """In-memory binding of one principal to one complete stored sheet."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: AuthenticatedHumanScoringSheetSubmissionIdentity
    outcome: AuthenticatedHumanScoringSheetSubmissionOutcome
    authenticated_principal: InstanceOf[AuthenticatedHumanScorerPrincipal]
    stored_result: InstanceOf[UserPromptOnlyCompletedHumanScoringSheetStored]

    @model_validator(mode="after")
    def validate_success(self) -> "AuthenticatedHumanScoringSheetSubmissionSuccess":
        if self.format_identity != CANONICAL_AUTHENTICATED_HUMAN_SCORING_SHEET_SUBMISSION_V1:
            raise ValueError("authenticated submission requires the supported identity")
        if self.outcome is not (
            AuthenticatedHumanScoringSheetSubmissionOutcome.AUTHENTICATED_AND_STORED
        ):
            raise ValueError("authenticated submission success requires its success outcome")
        return self


class AuthenticatedHumanScoringSheetSubmissionFailure(BaseModel):
    """Sanitized authentication failure with no principal or credential evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: AuthenticatedHumanScoringSheetSubmissionIdentity
    outcome: AuthenticatedHumanScoringSheetSubmissionOutcome
    reason: AuthenticatedHumanScoringSheetSubmissionFailureReason

    @model_validator(mode="after")
    def validate_failure(self) -> "AuthenticatedHumanScoringSheetSubmissionFailure":
        if self.format_identity != CANONICAL_AUTHENTICATED_HUMAN_SCORING_SHEET_SUBMISSION_V1:
            raise ValueError("authenticated submission requires the supported identity")
        if self.outcome is not AuthenticatedHumanScoringSheetSubmissionOutcome.FAILED:
            raise ValueError("authenticated submission failure requires the failed outcome")
        return self
