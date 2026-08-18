"""Authentication seam for one explicitly supplied local scorer proof."""

from pathlib import Path
from typing import Protocol

from smc.domain.human_scorer_authentication import AuthenticatedHumanScorerPrincipal


class HumanScorerAuthenticationRejectedError(Exception):
    def __init__(self) -> None:
        super().__init__()


class HumanScorerAuthenticationUnavailableError(Exception):
    def __init__(self) -> None:
        super().__init__()


class HumanScorerAuthenticatorPort(Protocol):
    def authenticate(self, proof_path: Path) -> AuthenticatedHumanScorerPrincipal: ...
