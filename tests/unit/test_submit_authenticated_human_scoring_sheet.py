from pathlib import Path

from smc.application.ports.human_scorer_authentication import (
    HumanScorerAuthenticationRejectedError,
)
from smc.application.submit_authenticated_human_scoring_sheet import (
    AuthenticatedHumanScoringSheetSubmissionCoordinator,
)
from smc.domain.human_scorer_authentication import (
    AuthenticatedHumanScoringSheetSubmissionFailure,
)


class _RejectedAuthenticator:
    def authenticate(self, proof_path: Path) -> object:
        del proof_path
        raise HumanScorerAuthenticationRejectedError()


def test_authentication_failure_precedes_submission_factory_and_sheet_load(tmp_path: Path) -> None:
    calls: list[str] = []
    coordinator = AuthenticatedHumanScoringSheetSubmissionCoordinator(
        _RejectedAuthenticator(),  # type: ignore[arg-type]
        lambda: calls.append("factory"),  # type: ignore[arg-type,func-returns-value]
    )

    result = coordinator.submit(
        tmp_path / "proof",
        lambda: calls.append("load"),  # type: ignore[arg-type,func-returns-value]
    )

    assert isinstance(result, AuthenticatedHumanScoringSheetSubmissionFailure)
    assert result.reason.value == "authentication_failed"
    assert calls == []
    assert "principal" not in result.model_dump()
