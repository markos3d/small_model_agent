"""Authenticate before loading and atomically storing one contextual sheet."""

from collections.abc import Callable
from pathlib import Path

from smc.application.contextual_human_scoring import ContextualHumanScoringSheetIngestor
from smc.application.ports.human_scorer_authentication import (
    HumanScorerAuthenticationRejectedError,
    HumanScorerAuthenticatorPort,
)
from smc.application.store_contextual_human_scoring import (
    ContextualHumanScoringStorageCoordinator,
    StoreAuthenticatedContextualHumanScoringSheetRequest,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_human_scoring_loading import (
    ContextualHumanScoringSheetLoadFailure,
    ContextualHumanScoringSheetLoadResult,
    ContextualHumanScoringSheetLoadSuccess,
)
from smc.domain.contextual_human_scoring_sheet import (
    ContextualCompletedHumanScoringSheet,
    ContextualHumanScoringSheetDecodingFailure,
    ContextualHumanScoringSheetDecodingSuccess,
    ContextualHumanScoringSheetIngestionFailure,
)
from smc.domain.contextual_human_scoring_storage import (
    CANONICAL_CONTEXTUAL_AUTHENTICATED_SUBMISSION_V1,
    ContextualAuthenticatedSubmissionOutcome,
    ContextualAuthenticatedSubmissionSuccess,
    ContextualCompletedHumanScoringSheetStored,
    ContextualHumanScoringStorageFailure,
)
from smc.domain.contextual_trace_storage import (
    ContextualTraceSetNotFound,
    ContextualTraceStorageFailure,
)
from smc.domain.human_scorer_authentication import (
    CANONICAL_AUTHENTICATED_HUMAN_SCORING_SHEET_SUBMISSION_V1,
    AuthenticatedHumanScoringSheetSubmissionFailure,
    AuthenticatedHumanScoringSheetSubmissionFailureReason,
    AuthenticatedHumanScoringSheetSubmissionOutcome,
)

type ContextualAuthenticatedSubmissionResult = (
    ContextualAuthenticatedSubmissionSuccess
    | AuthenticatedHumanScoringSheetSubmissionFailure
    | ContextualHumanScoringSheetLoadFailure
    | ContextualHumanScoringSheetDecodingFailure
    | ContextualHumanScoringSheetIngestionFailure
    | ContextualTraceSetNotFound
    | ContextualTraceStorageFailure
    | ContextualHumanScoringStorageFailure
)


class ContextualAuthenticatedHumanScoringSheetSubmissionCoordinator:
    def __init__(
        self,
        authenticator: HumanScorerAuthenticatorPort,
        ingestor: ContextualHumanScoringSheetIngestor,
        storage: ContextualHumanScoringStorageCoordinator,
    ) -> None:
        self._authenticator = authenticator
        self._ingestor = ingestor
        self._storage = storage

    def submit(
        self,
        baseline: BenchmarkBaselineIdentity,
        proof_path: Path,
        load: Callable[[], ContextualHumanScoringSheetLoadResult],
    ) -> ContextualAuthenticatedSubmissionResult:
        try:
            principal = self._authenticator.authenticate(proof_path)
        except HumanScorerAuthenticationRejectedError:
            return _authentication_failure(
                AuthenticatedHumanScoringSheetSubmissionFailureReason.AUTHENTICATION_FAILED
            )
        except Exception:
            return _authentication_failure(
                AuthenticatedHumanScoringSheetSubmissionFailureReason.AUTHENTICATION_UNAVAILABLE
            )
        loaded = load()
        if not isinstance(loaded, ContextualHumanScoringSheetLoadSuccess):
            return loaded
        if not isinstance(loaded.decoding_result, ContextualHumanScoringSheetDecodingSuccess):
            return loaded.decoding_result
        completed = self._ingestor.ingest(baseline, loaded.decoding_result.document_bytes)
        if not isinstance(completed, ContextualCompletedHumanScoringSheet):
            return completed
        stored = self._storage.store_authenticated(
            StoreAuthenticatedContextualHumanScoringSheetRequest(
                completed_sheet=completed, authenticated_principal=principal
            )
        )
        if not isinstance(stored, ContextualCompletedHumanScoringSheetStored):
            return stored
        return ContextualAuthenticatedSubmissionSuccess(
            format_identity=CANONICAL_CONTEXTUAL_AUTHENTICATED_SUBMISSION_V1,
            outcome=ContextualAuthenticatedSubmissionOutcome.AUTHENTICATED_AND_STORED,
            authenticated_principal=principal,
            stored_result=stored,
        )


def _authentication_failure(
    reason: AuthenticatedHumanScoringSheetSubmissionFailureReason,
) -> AuthenticatedHumanScoringSheetSubmissionFailure:
    return AuthenticatedHumanScoringSheetSubmissionFailure(
        format_identity=CANONICAL_AUTHENTICATED_HUMAN_SCORING_SHEET_SUBMISSION_V1,
        outcome=AuthenticatedHumanScoringSheetSubmissionOutcome.FAILED,
        reason=reason,
    )
