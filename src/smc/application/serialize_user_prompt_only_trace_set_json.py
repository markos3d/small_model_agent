"""Serialize one canonical user-prompt-only trace set as exact canonical JSON."""

from __future__ import annotations

from smc.domain.user_prompt_only_trace_set import UserPromptOnlyTraceSet
from smc.domain.user_prompt_only_trace_set_json import (
    CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_V1,
    UserPromptOnlyTraceSetJsonDocument,
    UserPromptOnlyTraceSetJsonSerializationFailure,
    UserPromptOnlyTraceSetJsonSerializationFailureReason,
    UserPromptOnlyTraceSetJsonSerializationOutcome,
    canonical_user_prompt_only_trace_set_json_text,
)

type UserPromptOnlyTraceSetJsonSerializationResult = (
    UserPromptOnlyTraceSetJsonDocument | UserPromptOnlyTraceSetJsonSerializationFailure
)


class DeterministicUserPromptOnlyTraceSetJsonSerializer:
    """Produce one immutable in-memory JSON document or fail closed."""

    def serialize(
        self,
        trace_set: UserPromptOnlyTraceSet,
    ) -> UserPromptOnlyTraceSetJsonSerializationResult:
        try:
            text = canonical_user_prompt_only_trace_set_json_text(trace_set)
        except (TypeError, ValueError):
            return UserPromptOnlyTraceSetJsonSerializationFailure(
                serializer_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_V1,
                outcome=UserPromptOnlyTraceSetJsonSerializationOutcome.FAILED,
                reason=(
                    UserPromptOnlyTraceSetJsonSerializationFailureReason.NONCANONICAL_TRACE_SET
                ),
            )
        return UserPromptOnlyTraceSetJsonDocument(
            source_trace_set=trace_set,
            serializer_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_V1,
            media_type="application/json",
            encoding="utf-8",
            text=text,
        )
