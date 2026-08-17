"""Coordinate persistence-neutral writes and reads of completed trace sets."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, InstanceOf

from smc.application.ports.user_prompt_only_trace_set_storage import (
    UserPromptOnlyTraceSetInvalidStoredEvidenceError,
    UserPromptOnlyTraceSetStoragePort,
)
from smc.domain.user_prompt_only_trace_set import (
    UserPromptOnlyTraceSet,
    validate_canonical_user_prompt_only_trace_set,
)
from smc.domain.user_prompt_only_trace_storage import (
    CANONICAL_USER_PROMPT_ONLY_TRACE_STORAGE_V1,
    UserPromptOnlyTraceLookupResult,
    UserPromptOnlyTraceSetFound,
    UserPromptOnlyTraceSetNotFound,
    UserPromptOnlyTraceSetStored,
    UserPromptOnlyTraceStorageFailure,
    UserPromptOnlyTraceStorageFailureReason,
    UserPromptOnlyTraceStorageOutcome,
    UserPromptOnlyTraceStoreResult,
)


class StoreUserPromptOnlyTraceSetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    trace_set: InstanceOf[UserPromptOnlyTraceSet]


class GetUserPromptOnlyTraceSetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    run_id: str = Field(min_length=1, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", strict=True)


class UserPromptOnlyTraceSetStorageCoordinator:
    """Own validation, immutable-create semantics, lookup, and failure closure."""

    def __init__(self, storage: UserPromptOnlyTraceSetStoragePort) -> None:
        self._storage = storage

    def store(self, request: StoreUserPromptOnlyTraceSetRequest) -> UserPromptOnlyTraceStoreResult:
        trace_set = request.trace_set
        validate_canonical_user_prompt_only_trace_set(trace_set)
        try:
            existing = self._storage.create(trace_set.run_id, trace_set)
        except UserPromptOnlyTraceSetInvalidStoredEvidenceError:
            return self._failure(
                trace_set.run_id,
                UserPromptOnlyTraceStorageFailureReason.INVALID_STORED_EVIDENCE,
            )
        except Exception:
            return self._failure(
                trace_set.run_id,
                UserPromptOnlyTraceStorageFailureReason.STORAGE_UNAVAILABLE,
            )
        if existing is not None and existing is not trace_set:
            return self._failure(
                trace_set.run_id,
                UserPromptOnlyTraceStorageFailureReason.ALREADY_EXISTS,
            )
        return UserPromptOnlyTraceSetStored(
            format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_STORAGE_V1,
            outcome=UserPromptOnlyTraceStorageOutcome.STORED,
            source_trace_set=trace_set,
        )

    def get(self, request: GetUserPromptOnlyTraceSetRequest) -> UserPromptOnlyTraceLookupResult:
        try:
            trace_set = self._storage.get(request.run_id)
        except UserPromptOnlyTraceSetInvalidStoredEvidenceError:
            return self._failure(
                request.run_id,
                UserPromptOnlyTraceStorageFailureReason.INVALID_STORED_EVIDENCE,
            )
        except Exception:
            return self._failure(
                request.run_id,
                UserPromptOnlyTraceStorageFailureReason.STORAGE_UNAVAILABLE,
            )
        if trace_set is None:
            return UserPromptOnlyTraceSetNotFound(
                format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_STORAGE_V1,
                outcome=UserPromptOnlyTraceStorageOutcome.NOT_FOUND,
                run_id=request.run_id,
            )
        try:
            validate_canonical_user_prompt_only_trace_set(trace_set)
        except (TypeError, ValueError):
            return self._failure(
                request.run_id,
                UserPromptOnlyTraceStorageFailureReason.INVALID_STORED_EVIDENCE,
            )
        if trace_set.run_id != request.run_id:
            return self._failure(
                request.run_id,
                UserPromptOnlyTraceStorageFailureReason.INVALID_STORED_EVIDENCE,
            )
        return UserPromptOnlyTraceSetFound(
            format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_STORAGE_V1,
            outcome=UserPromptOnlyTraceStorageOutcome.FOUND,
            source_trace_set=trace_set,
        )

    @staticmethod
    def _failure(
        run_id: str,
        reason: UserPromptOnlyTraceStorageFailureReason,
    ) -> UserPromptOnlyTraceStorageFailure:
        return UserPromptOnlyTraceStorageFailure(
            format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_STORAGE_V1,
            outcome=UserPromptOnlyTraceStorageOutcome.FAILED,
            run_id=run_id,
            reason=reason,
        )
