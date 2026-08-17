"""Verify one completed human scoring sheet against immutable stored traces."""

from __future__ import annotations

from smc.application.decode_user_prompt_only_human_scoring_sheet_json import (
    DeterministicUserPromptOnlyHumanScoringSheetJsonDecoder,
)
from smc.application.store_user_prompt_only_trace_set import (
    GetUserPromptOnlyTraceSetRequest,
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.domain.user_prompt_only_human_scoring_sheet import (
    canonical_user_prompt_only_human_scoring_sheet_json_text,
)
from smc.domain.user_prompt_only_human_scoring_sheet_ingestion import (
    CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_V1,
    CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_INGESTION_V1,
    UserPromptOnlyCompletedHumanRubricScores,
    UserPromptOnlyCompletedHumanScoringSheet,
    UserPromptOnlyHumanScoringSheetDecodedDocument,
    UserPromptOnlyHumanScoringSheetIngestionFailure,
    UserPromptOnlyHumanScoringSheetIngestionFailureReason,
    UserPromptOnlyHumanScoringSheetIngestionOutcome,
    UserPromptOnlyHumanScoringSheetJsonDecodingFailure,
    UserPromptOnlyHumanScoringSheetJsonDecodingSuccess,
    UserPromptOnlyTaskHumanScores,
)
from smc.domain.user_prompt_only_trace_set import UserPromptOnlyTraceSet
from smc.domain.user_prompt_only_trace_storage import (
    UserPromptOnlyTraceSetFound,
    UserPromptOnlyTraceSetNotFound,
    UserPromptOnlyTraceStorageFailure,
)

type UserPromptOnlyHumanScoringSheetIngestionResult = (
    UserPromptOnlyCompletedHumanScoringSheet
    | UserPromptOnlyHumanScoringSheetJsonDecodingFailure
    | UserPromptOnlyHumanScoringSheetIngestionFailure
    | UserPromptOnlyTraceSetNotFound
    | UserPromptOnlyTraceStorageFailure
)


class UserPromptOnlyHumanScoringSheetIngestor:
    """Decode, bind, verify, and complete one submitted in-memory sheet."""

    def __init__(self, storage: UserPromptOnlyTraceSetStorageCoordinator) -> None:
        self._storage = storage
        self._decoder = DeterministicUserPromptOnlyHumanScoringSheetJsonDecoder()

    def ingest(self, document_bytes: bytes) -> UserPromptOnlyHumanScoringSheetIngestionResult:
        decoded = self._decoder.decode(document_bytes)
        if not isinstance(decoded, UserPromptOnlyHumanScoringSheetJsonDecodingSuccess):
            return decoded

        document = decoded.document
        lookup = self._storage.get(GetUserPromptOnlyTraceSetRequest(run_id=document.run_id))
        if not isinstance(lookup, UserPromptOnlyTraceSetFound):
            return lookup

        source_trace_set = lookup.source_trace_set
        binding_failure = self._binding_failure(document, source_trace_set)
        if binding_failure is not None:
            return self._failure(document.run_id, binding_failure)

        editable_scores = {
            item.trace_identity.task_id: item.scores for item in document.task_scoring_items
        }
        expected_bytes = canonical_user_prompt_only_human_scoring_sheet_json_text(
            source_trace_set,
            task_scores=editable_scores,
        ).encode("utf-8")
        if document_bytes != expected_bytes:
            return self._failure(
                document.run_id,
                UserPromptOnlyHumanScoringSheetIngestionFailureReason.SOURCE_EVIDENCE_MISMATCH,
            )

        if any(
            score is None
            for item in document.task_scoring_items
            for score in item.scores.model_dump().values()
        ):
            return self._failure(
                document.run_id,
                UserPromptOnlyHumanScoringSheetIngestionFailureReason.INCOMPLETE_SCORES,
            )

        return UserPromptOnlyCompletedHumanScoringSheet(
            format_identity=CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_V1,
            document_bytes=document_bytes,
            source_trace_set=source_trace_set,
            task_scores=tuple(
                UserPromptOnlyTaskHumanScores(
                    task_id=item.trace_identity.task_id,
                    scores=UserPromptOnlyCompletedHumanRubricScores.model_validate(
                        item.scores.model_dump()
                    ),
                )
                for item in document.task_scoring_items
            ),
        )

    @staticmethod
    def _binding_failure(
        document: UserPromptOnlyHumanScoringSheetDecodedDocument,
        source_trace_set: UserPromptOnlyTraceSet,
    ) -> UserPromptOnlyHumanScoringSheetIngestionFailureReason | None:
        expected_task_ids = tuple(trace.task_id for trace in source_trace_set.traces)
        expected_task_id_set = set(expected_task_ids)
        identities = tuple(item.trace_identity for item in document.task_scoring_items)
        submitted_task_ids = tuple(identity.task_id for identity in identities)

        if any(
            identity.run_id != document.run_id or identity.task_id not in expected_task_id_set
            for identity in identities
        ):
            return UserPromptOnlyHumanScoringSheetIngestionFailureReason.FOREIGN_TASK_BINDING
        if len(set(submitted_task_ids)) != len(submitted_task_ids):
            return UserPromptOnlyHumanScoringSheetIngestionFailureReason.DUPLICATE_TASK_BINDING
        if any(task_id not in submitted_task_ids for task_id in expected_task_ids):
            return UserPromptOnlyHumanScoringSheetIngestionFailureReason.MISSING_TASK_BINDING
        if submitted_task_ids != expected_task_ids:
            return UserPromptOnlyHumanScoringSheetIngestionFailureReason.REORDERED_TASK_BINDING
        return None

    @staticmethod
    def _failure(
        run_id: str,
        reason: UserPromptOnlyHumanScoringSheetIngestionFailureReason,
    ) -> UserPromptOnlyHumanScoringSheetIngestionFailure:
        return UserPromptOnlyHumanScoringSheetIngestionFailure(
            format_identity=CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_INGESTION_V1,
            outcome=UserPromptOnlyHumanScoringSheetIngestionOutcome.FAILED,
            reason=reason,
            run_id=run_id,
        )
