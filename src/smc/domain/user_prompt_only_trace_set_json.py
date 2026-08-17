"""Exact Phase 5 JSON document contract for one canonical user-prompt-only trace set."""

from __future__ import annotations

import json
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.benchmark_suite_json import canonical_benchmark_suite_json_text
from smc.domain.user_prompt_only_execution_attempt_set import UserPromptOnlyExecutionAttempt
from smc.domain.user_prompt_only_invocation_result import UserPromptOnlyInvocationSuccess
from smc.domain.user_prompt_only_trace import UserPromptOnlyTrace
from smc.domain.user_prompt_only_trace_set import (
    UserPromptOnlyTraceSet,
    validate_canonical_user_prompt_only_trace_set,
)


class UserPromptOnlyTraceSetJsonSerializerIdentity(BaseModel):
    """Stable name and version of one trace-set JSON contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_V1 = UserPromptOnlyTraceSetJsonSerializerIdentity(
    name="canonical_user_prompt_only_trace_set_json",
    version=1,
)


class UserPromptOnlyTraceSetJsonDocument(BaseModel):
    """Immutable exact UTF-8/LF JSON text retaining its complete source trace set."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_trace_set: InstanceOf[UserPromptOnlyTraceSet]
    serializer_identity: UserPromptOnlyTraceSetJsonSerializerIdentity
    media_type: str = Field(strict=True)
    encoding: str = Field(strict=True)
    text: str = Field(strict=True)

    @model_validator(mode="after")
    def validate_document(self) -> UserPromptOnlyTraceSetJsonDocument:
        if self.serializer_identity != CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_V1:
            raise ValueError("trace-set JSON requires the supported serializer identity")
        if self.media_type != "application/json":
            raise ValueError("trace-set JSON requires the application/json media type")
        if self.encoding != "utf-8":
            raise ValueError("trace-set JSON requires UTF-8 encoding")
        if self.text != canonical_user_prompt_only_trace_set_json_text(self.source_trace_set):
            raise ValueError("trace-set JSON text must be the exact version 1 projection")
        return self


class UserPromptOnlyTraceSetJsonSerializationOutcome(StrEnum):
    FAILED = "failed"


class UserPromptOnlyTraceSetJsonSerializationFailureReason(StrEnum):
    NONCANONICAL_TRACE_SET = "noncanonical_trace_set"


class UserPromptOnlyTraceSetJsonSerializationFailure(BaseModel):
    """Closed sanitized evidence that one trace-set serialization was refused."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    serializer_identity: UserPromptOnlyTraceSetJsonSerializerIdentity
    outcome: UserPromptOnlyTraceSetJsonSerializationOutcome
    reason: UserPromptOnlyTraceSetJsonSerializationFailureReason

    @model_validator(mode="after")
    def validate_failure(self) -> UserPromptOnlyTraceSetJsonSerializationFailure:
        if self.serializer_identity != CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_V1:
            raise ValueError("trace-set JSON failure requires the supported serializer identity")
        if self.outcome is not UserPromptOnlyTraceSetJsonSerializationOutcome.FAILED:
            raise ValueError("trace-set JSON serialization failure requires the failed outcome")
        if not isinstance(self.reason, UserPromptOnlyTraceSetJsonSerializationFailureReason):
            raise ValueError("trace-set JSON serialization failure requires a closed reason")
        return self


def canonical_user_prompt_only_trace_set_json_text(source: UserPromptOnlyTraceSet) -> str:
    """Render the exact canonical version 1 UTF-8/LF JSON text projection."""

    validate_canonical_user_prompt_only_trace_set(source)
    return (
        json.dumps(
            _canonical_trace_set_json_projection(source),
            ensure_ascii=True,
            allow_nan=False,
            sort_keys=False,
            separators=(",", ":"),
        )
        + "\n"
    )


def _canonical_trace_set_json_projection(source: UserPromptOnlyTraceSet) -> dict[str, object]:
    """Build the exact ordered version 1 trace-set JSON value of the free evidence."""

    suite = source.source_observation_set.source_attempt_set.source_suite
    return {
        "format_identity": {
            "name": CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_V1.name,
            "version": CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_V1.version,
        },
        "run_id": source.run_id,
        "source_suite": json.loads(canonical_benchmark_suite_json_text(suite)),
        "task_traces": [_canonical_task_trace_projection(trace) for trace in source.traces],
    }


def _canonical_task_trace_projection(trace: UserPromptOnlyTrace) -> dict[str, object]:
    observation = trace.source_observation
    run_specification = trace.source_attempt.invocation_result.source_run_specification
    load_result = run_specification.source_preparation.source_preparation.source_load_result
    return {
        "task_id": trace.task_id,
        "source_path": str(load_result.source_path),
        "invocation_result": _canonical_invocation_projection(
            trace.source_attempt.invocation_result
        ),
        "runtime_observation": {
            "runtime_evidence": observation.runtime_evidence.model_dump(mode="json"),
            "elapsed_time_evidence": observation.elapsed_time_evidence.model_dump(mode="json"),
            "token_count_evidence": observation.token_count_evidence.model_dump(mode="json"),
            "termination_evidence": observation.termination_evidence.model_dump(mode="json"),
        },
    }


def _canonical_invocation_projection(result: UserPromptOnlyExecutionAttempt) -> dict[str, object]:
    if isinstance(result, UserPromptOnlyInvocationSuccess):
        return {"outcome": result.outcome.value, "output_text": result.output_text}
    return {"outcome": result.outcome.value, "reason": result.reason.value}
