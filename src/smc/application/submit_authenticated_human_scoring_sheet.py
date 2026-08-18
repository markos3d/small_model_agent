"""Authenticate first, then delegate to the unchanged completed-sheet submission."""

from collections.abc import Callable
from pathlib import Path

from smc.application.ports.human_scorer_authentication import (
    HumanScorerAuthenticationRejectedError,
    HumanScorerAuthenticationUnavailableError,
    HumanScorerAuthenticatorPort,
)
from smc.application.submit_user_prompt_only_completed_human_scoring_sheet import (
    UserPromptOnlyCompletedHumanScoringSheetSubmissionCoordinator,
    UserPromptOnlyCompletedHumanScoringSheetSubmissionResult,
)
from smc.domain.human_scorer_authentication import (
    CANONICAL_AUTHENTICATED_HUMAN_SCORING_SHEET_SUBMISSION_V1,
    AuthenticatedHumanScoringSheetSubmissionFailure,
    AuthenticatedHumanScoringSheetSubmissionFailureReason,
    AuthenticatedHumanScoringSheetSubmissionOutcome,
    AuthenticatedHumanScoringSheetSubmissionSuccess,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_loading import (
    UserPromptOnlyCompletedHumanScoringSheetJsonLoadResult,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_storage import (
    UserPromptOnlyCompletedHumanScoringSheetStored,
)

type AuthenticatedHumanScoringSheetSubmissionResult = (
    AuthenticatedHumanScoringSheetSubmissionSuccess
    | AuthenticatedHumanScoringSheetSubmissionFailure
    | UserPromptOnlyCompletedHumanScoringSheetSubmissionResult
)


class AuthenticatedHumanScoringSheetSubmissionCoordinator:
    def __init__(
        self,
        authenticator: HumanScorerAuthenticatorPort,
        submission_factory: Callable[
            [], UserPromptOnlyCompletedHumanScoringSheetSubmissionCoordinator
        ],
    ) -> None:
        self._authenticator = authenticator
        self._submission_factory = submission_factory

    def submit(
        self,
        proof_path: Path,
        load: Callable[[], UserPromptOnlyCompletedHumanScoringSheetJsonLoadResult],
    ) -> AuthenticatedHumanScoringSheetSubmissionResult:
        try:
            principal = self._authenticator.authenticate(proof_path)
        except HumanScorerAuthenticationRejectedError:
            return self._failure(
                AuthenticatedHumanScoringSheetSubmissionFailureReason.AUTHENTICATION_FAILED
            )
        except HumanScorerAuthenticationUnavailableError:
            return self._failure(
                AuthenticatedHumanScoringSheetSubmissionFailureReason.AUTHENTICATION_UNAVAILABLE
            )
        except Exception:
            return self._failure(
                AuthenticatedHumanScoringSheetSubmissionFailureReason.AUTHENTICATION_UNAVAILABLE
            )
        result = self._submission_factory().submit(load())
        if not isinstance(result, UserPromptOnlyCompletedHumanScoringSheetStored):
            return result
        return AuthenticatedHumanScoringSheetSubmissionSuccess(
            format_identity=CANONICAL_AUTHENTICATED_HUMAN_SCORING_SHEET_SUBMISSION_V1,
            outcome=(AuthenticatedHumanScoringSheetSubmissionOutcome.AUTHENTICATED_AND_STORED),
            authenticated_principal=principal,
            stored_result=result,
        )

    @staticmethod
    def _failure(
        reason: AuthenticatedHumanScoringSheetSubmissionFailureReason,
    ) -> AuthenticatedHumanScoringSheetSubmissionFailure:
        return AuthenticatedHumanScoringSheetSubmissionFailure(
            format_identity=CANONICAL_AUTHENTICATED_HUMAN_SCORING_SHEET_SUBMISSION_V1,
            outcome=AuthenticatedHumanScoringSheetSubmissionOutcome.FAILED,
            reason=reason,
        )
