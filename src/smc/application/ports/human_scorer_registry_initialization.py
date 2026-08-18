"""Narrow seam for initializing one new local authentication registry."""

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from smc.application.initialize_human_scorer_registry import (
        InitializeLocalHumanScorerAuthenticationRegistryRequest,
    )


class UnsafeAuthenticationProofError(Exception):
    def __init__(self) -> None:
        super().__init__()


class AuthenticationProofUnavailableError(Exception):
    def __init__(self) -> None:
        super().__init__()


class RegistryAlreadyExistsError(Exception):
    def __init__(self) -> None:
        super().__init__()


class RegistryDestinationUnavailableError(Exception):
    def __init__(self) -> None:
        super().__init__()


# Descriptive aliases retain exactly four marker types while making their boundary explicit.
UnsafeLocalHumanScorerAuthenticationProofError = UnsafeAuthenticationProofError
LocalHumanScorerAuthenticationProofUnavailableError = AuthenticationProofUnavailableError
LocalHumanScorerAuthenticationRegistryAlreadyExistsError = RegistryAlreadyExistsError
LocalHumanScorerAuthenticationRegistryDestinationUnavailableError = (
    RegistryDestinationUnavailableError
)


class LocalHumanScorerAuthenticationRegistryInitializerPort(Protocol):
    def initialize(
        self,
        request: "InitializeLocalHumanScorerAuthenticationRegistryRequest",
    ) -> None: ...
