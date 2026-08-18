"""Coordinate canonical initialization of one local human-scorer registry."""

import re
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, field_validator

from smc.application.ports.human_scorer_registry_initialization import (
    AuthenticationProofUnavailableError,
    LocalHumanScorerAuthenticationRegistryInitializerPort,
    RegistryAlreadyExistsError,
    RegistryDestinationUnavailableError,
    UnsafeAuthenticationProofError,
)
from smc.domain.human_scorer_registry_initialization import (
    CANONICAL_LOCAL_HUMAN_SCORER_AUTHENTICATION_REGISTRY_INITIALIZATION_V1,
    LocalHumanScorerAuthenticationRegistryInitializationFailure,
    LocalHumanScorerAuthenticationRegistryInitializationFailureReason,
    LocalHumanScorerAuthenticationRegistryInitializationOutcome,
    LocalHumanScorerAuthenticationRegistryInitialized,
)

_IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_Outcome = LocalHumanScorerAuthenticationRegistryInitializationOutcome
_Reason = LocalHumanScorerAuthenticationRegistryInitializationFailureReason


class InitializeLocalHumanScorerAuthenticationRegistryRequest(BaseModel):
    """Identifiers plus operational absolute paths; identifiers remain unvalidated here."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    issuer_id: str = Field(strict=True)
    principal_id: str = Field(strict=True)
    authentication_proof_path: Path
    registry_destination_path: Path

    @field_validator("authentication_proof_path", "registry_destination_path")
    @classmethod
    def require_absolute_path(cls, value: Path) -> Path:
        if not value.is_absolute():
            raise ValueError("registry initialization paths must be absolute")
        return value


type LocalHumanScorerAuthenticationRegistryInitializationResult = (
    LocalHumanScorerAuthenticationRegistryInitialized
    | LocalHumanScorerAuthenticationRegistryInitializationFailure
)


class InitializeLocalHumanScorerAuthenticationRegistry:
    def __init__(
        self,
        initializer: "LocalHumanScorerAuthenticationRegistryInitializerPort",
        registry_destination_path: Path | None = None,
    ) -> None:
        self._initializer = initializer
        self._registry_destination_path = registry_destination_path

    def initialize_configured(
        self,
        issuer_id: str,
        principal_id: str,
        authentication_proof_path: Path,
    ) -> LocalHumanScorerAuthenticationRegistryInitializationResult:
        if self._registry_destination_path is None:
            raise RuntimeError("registry destination was not composed")
        return self.initialize(
            InitializeLocalHumanScorerAuthenticationRegistryRequest(
                issuer_id=issuer_id,
                principal_id=principal_id,
                authentication_proof_path=authentication_proof_path,
                registry_destination_path=self._registry_destination_path,
            )
        )

    def initialize(
        self,
        request: InitializeLocalHumanScorerAuthenticationRegistryRequest,
    ) -> LocalHumanScorerAuthenticationRegistryInitializationResult:
        if _IDENTIFIER.fullmatch(request.issuer_id) is None:
            return self._failure(
                LocalHumanScorerAuthenticationRegistryInitializationFailureReason.INVALID_ISSUER_ID
            )
        if _IDENTIFIER.fullmatch(request.principal_id) is None:
            return self._failure(
                LocalHumanScorerAuthenticationRegistryInitializationFailureReason.INVALID_PRINCIPAL_ID
            )
        try:
            self._initializer.initialize(request)
        except UnsafeAuthenticationProofError:
            return self._failure(
                LocalHumanScorerAuthenticationRegistryInitializationFailureReason.UNSAFE_AUTHENTICATION_PROOF
            )
        except AuthenticationProofUnavailableError:
            return self._failure(
                LocalHumanScorerAuthenticationRegistryInitializationFailureReason.AUTHENTICATION_PROOF_UNAVAILABLE
            )
        except RegistryAlreadyExistsError:
            return self._failure(
                LocalHumanScorerAuthenticationRegistryInitializationFailureReason.REGISTRY_ALREADY_EXISTS
            )
        except RegistryDestinationUnavailableError:
            return self._failure(
                LocalHumanScorerAuthenticationRegistryInitializationFailureReason.REGISTRY_DESTINATION_UNAVAILABLE
            )
        except Exception:
            return self._failure(
                LocalHumanScorerAuthenticationRegistryInitializationFailureReason.REGISTRY_STORAGE_FAILURE
            )
        return LocalHumanScorerAuthenticationRegistryInitialized(
            format_identity=(
                CANONICAL_LOCAL_HUMAN_SCORER_AUTHENTICATION_REGISTRY_INITIALIZATION_V1
            ),
            outcome=LocalHumanScorerAuthenticationRegistryInitializationOutcome.INITIALIZED,
        )

    @staticmethod
    def _failure(
        reason: LocalHumanScorerAuthenticationRegistryInitializationFailureReason,
    ) -> LocalHumanScorerAuthenticationRegistryInitializationFailure:
        outcomes = {
            _Reason.INVALID_ISSUER_ID: _Outcome.INVALID_INPUT,
            _Reason.INVALID_PRINCIPAL_ID: _Outcome.INVALID_INPUT,
            _Reason.UNSAFE_AUTHENTICATION_PROOF: _Outcome.INVALID_INPUT,
            _Reason.AUTHENTICATION_PROOF_UNAVAILABLE: _Outcome.UNAVAILABLE,
            _Reason.REGISTRY_DESTINATION_UNAVAILABLE: _Outcome.UNAVAILABLE,
            _Reason.REGISTRY_ALREADY_EXISTS: _Outcome.REFUSED,
            _Reason.REGISTRY_STORAGE_FAILURE: _Outcome.FAILED,
        }
        return LocalHumanScorerAuthenticationRegistryInitializationFailure(
            format_identity=(
                CANONICAL_LOCAL_HUMAN_SCORER_AUTHENTICATION_REGISTRY_INITIALIZATION_V1
            ),
            outcome=outcomes[reason],
            reason=reason,
        )


class DeterministicLocalHumanScorerAuthenticationRegistryInitializer:
    """Application double recording only request data, never credential bytes."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.requests: list[InitializeLocalHumanScorerAuthenticationRegistryRequest] = []

    def initialize(
        self,
        request: InitializeLocalHumanScorerAuthenticationRegistryRequest,
    ) -> None:
        self.requests.append(request)
        if self.error is not None:
            raise self.error


LocalHumanScorerAuthenticationRegistryInitializationCoordinator = (
    InitializeLocalHumanScorerAuthenticationRegistry
)
