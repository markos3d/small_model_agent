"""Produce one editable human scoring sheet from immutable stored evidence."""

from __future__ import annotations

import re

from smc.application.store_user_prompt_only_trace_set import (
    GetUserPromptOnlyTraceSetRequest,
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.domain.user_prompt_only_human_scoring_sheet import (
    CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_JSON_V1,
    CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_PRODUCTION_V1,
    UserPromptOnlyHumanScoringSheetJsonDocument,
    UserPromptOnlyHumanScoringSheetProductionFailure,
    UserPromptOnlyHumanScoringSheetProductionFailureReason,
    UserPromptOnlyHumanScoringSheetProductionOutcome,
    canonical_user_prompt_only_human_scoring_sheet_json_text,
)
from smc.domain.user_prompt_only_trace import USER_PROMPT_ONLY_RUN_ID_PATTERN
from smc.domain.user_prompt_only_trace_storage import (
    UserPromptOnlyTraceSetFound,
    UserPromptOnlyTraceSetNotFound,
    UserPromptOnlyTraceStorageFailure,
)

type UserPromptOnlyHumanScoringSheetProductionResult = (
    UserPromptOnlyHumanScoringSheetJsonDocument
    | UserPromptOnlyHumanScoringSheetProductionFailure
    | UserPromptOnlyTraceSetNotFound
    | UserPromptOnlyTraceStorageFailure
)


class UserPromptOnlyHumanScoringSheetProducer:
    """Validate one run ID, look it up once, and project its found trace set."""

    def __init__(self, storage: UserPromptOnlyTraceSetStorageCoordinator) -> None:
        self._storage = storage

    def produce(self, run_id: str) -> UserPromptOnlyHumanScoringSheetProductionResult:
        if re.fullmatch(USER_PROMPT_ONLY_RUN_ID_PATTERN, run_id) is None:
            return UserPromptOnlyHumanScoringSheetProductionFailure(
                format_identity=CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_PRODUCTION_V1,
                outcome=UserPromptOnlyHumanScoringSheetProductionOutcome.FAILED,
                reason=UserPromptOnlyHumanScoringSheetProductionFailureReason.INVALID_RUN_ID,
                run_id=run_id,
            )

        lookup = self._storage.get(GetUserPromptOnlyTraceSetRequest(run_id=run_id))
        if not isinstance(lookup, UserPromptOnlyTraceSetFound):
            return lookup

        trace_set = lookup.source_trace_set
        return UserPromptOnlyHumanScoringSheetJsonDocument(
            source_trace_set=trace_set,
            serializer_identity=CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_JSON_V1,
            media_type="application/json",
            encoding="utf-8",
            text=canonical_user_prompt_only_human_scoring_sheet_json_text(trace_set),
        )
