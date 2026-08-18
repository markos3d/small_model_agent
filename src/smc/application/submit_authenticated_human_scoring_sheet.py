"""Authenticate first, then atomically persist completed sheet and provenance."""

from collections.abc import Callable
from pathlib import Path

from smc.application.ingest_user_prompt_only_human_scoring_sheet import (
    UserPromptOnlyHumanScoringSheetIngestor,
)
from smc.application.ports.human_scorer_authentication import (
    HumanScorerAuthenticationRejectedError,
    HumanScorerAuthenticationUnavailableError,
    HumanScorerAuthenticatorPort,
)
from smc.application.store_human_scorer_provenance import (
    AtomicHumanScorerProvenanceStorageCoordinator,
    StoreAuthenticatedHumanScoringSheetRequest,
)
from smc.application.submit_user_prompt_only_completed_human_scoring_sheet import (
    UserPromptOnlyCompletedHumanScoringSheetSubmissionResult,
)
from smc.domain.human_scorer_authentication import (
    CANONICAL_AUTHENTICATED_HUMAN_SCORING_SHEET_SUBMISSION_V1,
    AuthenticatedHumanScorerPrincipal,
    AuthenticatedHumanScoringSheetSubmissionFailure,
    AuthenticatedHumanScoringSheetSubmissionFailureReason,
    AuthenticatedHumanScoringSheetSubmissionOutcome,
    AuthenticatedHumanScoringSheetSubmissionSuccess,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_loading import (
    UserPromptOnlyCompletedHumanScoringSheetJsonLoadResult,
    UserPromptOnlyCompletedHumanScoringSheetJsonLoadSuccess,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_storage import (
    UserPromptOnlyCompletedHumanScoringSheetStored,
)
from smc.domain.user_prompt_only_human_scoring_sheet_ingestion import (
    UserPromptOnlyCompletedHumanScoringSheet,
    UserPromptOnlyHumanScoringSheetJsonDecodingFailure,
    UserPromptOnlyHumanScoringSheetJsonDecodingSuccess,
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
            [], "AtomicAuthenticatedHumanScoringSheetSubmissionCoordinator"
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
        result = self._submission_factory().submit(principal, load())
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


class AtomicAuthenticatedHumanScoringSheetSubmissionCoordinator:
    """Apply the existing load/ingestion sequence before one joint atomic write."""

    def __init__(
        self,
        ingestor: UserPromptOnlyHumanScoringSheetIngestor,
        storage: AtomicHumanScorerProvenanceStorageCoordinator,
    ) -> None:
        self._ingestor = ingestor
        self._storage = storage

    def submit(
        self,
        principal: AuthenticatedHumanScorerPrincipal,
        load_result: UserPromptOnlyCompletedHumanScoringSheetJsonLoadResult,
    ) -> UserPromptOnlyCompletedHumanScoringSheetSubmissionResult:
        if not isinstance(load_result, UserPromptOnlyCompletedHumanScoringSheetJsonLoadSuccess):
            return load_result
        decoded = load_result.decoding_result
        if isinstance(decoded, UserPromptOnlyHumanScoringSheetJsonDecodingFailure):
            return decoded
        if not isinstance(decoded, UserPromptOnlyHumanScoringSheetJsonDecodingSuccess):
            raise TypeError("completed human scoring sheet loader returned an unsupported result")
        ingested = self._ingestor.ingest(decoded.document_bytes)
        if not isinstance(ingested, UserPromptOnlyCompletedHumanScoringSheet):
            return ingested
        return self._storage.store(
            StoreAuthenticatedHumanScoringSheetRequest(
                completed_sheet=ingested,
                authenticated_principal=principal,
            )
        )
