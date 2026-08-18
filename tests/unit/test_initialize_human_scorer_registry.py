from pathlib import Path

import pytest
from pydantic import ValidationError

from smc.application.initialize_human_scorer_registry import (
    DeterministicLocalHumanScorerAuthenticationRegistryInitializer,
    InitializeLocalHumanScorerAuthenticationRegistry,
    InitializeLocalHumanScorerAuthenticationRegistryRequest,
)
from smc.application.ports.human_scorer_registry_initialization import (
    AuthenticationProofUnavailableError,
    RegistryAlreadyExistsError,
    RegistryDestinationUnavailableError,
    UnsafeAuthenticationProofError,
)
from smc.domain.human_scorer_registry_initialization import (
    CANONICAL_LOCAL_HUMAN_SCORER_AUTHENTICATION_REGISTRY_INITIALIZATION_V1,
    LocalHumanScorerAuthenticationRegistryInitializationFailure,
)


def _request(
    tmp_path: Path, *, issuer: str = "issuer-1", principal: str = "scorer_1"
) -> InitializeLocalHumanScorerAuthenticationRegistryRequest:
    return InitializeLocalHumanScorerAuthenticationRegistryRequest(
        issuer_id=issuer,
        principal_id=principal,
        authentication_proof_path=tmp_path / "proof",
        registry_destination_path=tmp_path / "registry.json",
    )


def test_request_requires_absolute_operational_paths(tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        InitializeLocalHumanScorerAuthenticationRegistryRequest(
            issuer_id="issuer",
            principal_id="principal",
            authentication_proof_path=Path("proof"),
            registry_destination_path=tmp_path / "registry",
        )


def test_success_contains_only_canonical_identity_and_initialized_outcome(tmp_path: Path) -> None:
    initializer = DeterministicLocalHumanScorerAuthenticationRegistryInitializer()

    result = InitializeLocalHumanScorerAuthenticationRegistry(initializer).initialize(
        _request(tmp_path)
    )

    assert result.model_dump() == {
        "format_identity": {
            "name": "canonical_local_human_scorer_authentication_registry_initialization",
            "version": 1,
        },
        "outcome": "initialized",
    }
    assert result.format_identity == (
        CANONICAL_LOCAL_HUMAN_SCORER_AUTHENTICATION_REGISTRY_INITIALIZATION_V1
    )
    assert initializer.requests == [_request(tmp_path)]


@pytest.mark.parametrize(
    ("error", "outcome", "reason"),
    [
        (UnsafeAuthenticationProofError(), "invalid_input", "unsafe_authentication_proof"),
        (
            AuthenticationProofUnavailableError(),
            "unavailable",
            "authentication_proof_unavailable",
        ),
        (RegistryAlreadyExistsError(), "refused", "registry_already_exists"),
        (
            RegistryDestinationUnavailableError(),
            "unavailable",
            "registry_destination_unavailable",
        ),
        (RuntimeError("sensitive"), "failed", "registry_storage_failure"),
    ],
)
def test_port_failures_close_without_detail(
    tmp_path: Path,
    error: Exception,
    outcome: str,
    reason: str,
) -> None:
    result = InitializeLocalHumanScorerAuthenticationRegistry(
        DeterministicLocalHumanScorerAuthenticationRegistryInitializer(error)
    ).initialize(_request(tmp_path))

    assert isinstance(result, LocalHumanScorerAuthenticationRegistryInitializationFailure)
    assert result.model_dump() == {
        "format_identity": {
            "name": "canonical_local_human_scorer_authentication_registry_initialization",
            "version": 1,
        },
        "outcome": outcome,
        "reason": reason,
    }


@pytest.mark.parametrize("identifier", ["a", "A0._-", "9-principal"])
def test_exact_identifier_grammar_accepts_canonical_values(tmp_path: Path, identifier: str) -> None:
    result = InitializeLocalHumanScorerAuthenticationRegistry(
        DeterministicLocalHumanScorerAuthenticationRegistryInitializer()
    ).initialize(_request(tmp_path, issuer=identifier, principal=identifier))

    assert result.outcome.value == "initialized"


@pytest.mark.parametrize("identifier", ["", "-a", "_a", ".a", " a", "a ", "a/b", "é"])
def test_exact_identifier_grammar_rejects_without_normalizing(
    tmp_path: Path, identifier: str
) -> None:
    initializer = DeterministicLocalHumanScorerAuthenticationRegistryInitializer()

    result = InitializeLocalHumanScorerAuthenticationRegistry(initializer).initialize(
        _request(tmp_path, issuer=identifier, principal="also invalid!")
    )

    assert result.outcome.value == "invalid_input"
    assert result.reason.value == "invalid_issuer_id"
    assert initializer.requests == []


def test_invalid_principal_precedes_every_port_failure(tmp_path: Path) -> None:
    initializer = DeterministicLocalHumanScorerAuthenticationRegistryInitializer(
        RegistryAlreadyExistsError()
    )

    result = InitializeLocalHumanScorerAuthenticationRegistry(initializer).initialize(
        _request(tmp_path, principal=" invalid")
    )

    assert result.reason.value == "invalid_principal_id"
    assert initializer.requests == []
