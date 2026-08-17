"""Decode byte-exact canonical trace-set JSON into one connected trace set."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite import BenchmarkSuite
from smc.domain.benchmark_suite_json import canonical_benchmark_suite_json_text
from smc.domain.benchmark_suite_json_decoding import (
    CANONICAL_BENCHMARK_SUITE_JSON_DECODER_V1,
    BenchmarkSuiteJsonDecodingOutcome,
    BenchmarkSuiteJsonDecodingSuccess,
)
from smc.domain.benchmark_suite_json_loading import (
    CANONICAL_BENCHMARK_SUITE_JSON_LOADER_V1,
    CANONICAL_BENCHMARK_SUITE_JSON_MAX_SIZE_BYTES,
    BenchmarkSuiteJsonLoadOutcome,
    BenchmarkSuiteJsonLoadSuccess,
)
from smc.domain.benchmark_task import BenchmarkTask
from smc.domain.benchmark_task_preparation import (
    CANONICAL_BENCHMARK_TASK_PREPARATION_V1,
    BenchmarkTaskPreparationOutcome,
    BenchmarkTaskPreparationSuccess,
)
from smc.domain.user_prompt_only_baseline_input_preparation import (
    CANONICAL_USER_PROMPT_ONLY_BASELINE_INPUT_PREPARATION_V1,
    UserPromptOnlyBaselineInputPreparationOutcome,
    UserPromptOnlyBaselineInputPreparationSuccess,
)
from smc.domain.user_prompt_only_execution_attempt_set import (
    CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1,
    UserPromptOnlyExecutionAttempt,
    UserPromptOnlyExecutionAttemptSet,
    UserPromptOnlyTaskExecutionAttempt,
)
from smc.domain.user_prompt_only_invocation_result import (
    CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_V1,
    UserPromptOnlyInvocationFailure,
    UserPromptOnlyInvocationFailureReason,
    UserPromptOnlyInvocationOutcome,
    UserPromptOnlyInvocationSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    CANONICAL_USER_PROMPT_ONLY_RUN_SPECIFICATION_V1,
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    InvocationMessage,
    InvocationMessageRole,
    UserPromptOnlyRunSpecificationOutcome,
    UserPromptOnlyRunSpecificationSuccess,
)
from smc.domain.user_prompt_only_runtime_observation import (
    CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_V1,
    AvailableElapsedTimeEvidence,
    AvailableRuntimeVersionEvidence,
    AvailableTerminationEvidence,
    AvailableTokenCountEvidence,
    EvidenceAvailability,
    OpenAiCompatibleApiProtocol,
    OpenAiCompatibleRuntimeEvidence,
    ReportedRuntimeIdentity,
    UnavailableElapsedTimeEvidence,
    UnavailableRuntimeVersionEvidence,
    UnavailableTerminationEvidence,
    UnavailableTokenCountEvidence,
    UserPromptOnlyRuntimeObservation,
)
from smc.domain.user_prompt_only_runtime_observation_set import (
    CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_SET_V1,
    UserPromptOnlyRuntimeObservationSet,
)
from smc.domain.user_prompt_only_trace import (
    CANONICAL_USER_PROMPT_ONLY_TRACE_V1,
    UserPromptOnlyTrace,
)
from smc.domain.user_prompt_only_trace_set import (
    CANONICAL_USER_PROMPT_ONLY_TRACE_SET_V1,
    UserPromptOnlyTraceSet,
)
from smc.domain.user_prompt_only_trace_set_json import (
    CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_V1,
    canonical_user_prompt_only_trace_set_json_text,
)
from smc.domain.user_prompt_only_trace_set_json_decoding import (
    CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_DECODER_V1,
    UserPromptOnlyTraceSetJsonDecodingFailure,
    UserPromptOnlyTraceSetJsonDecodingFailureEvidence,
    UserPromptOnlyTraceSetJsonDecodingFailureReason,
    UserPromptOnlyTraceSetJsonDecodingOutcome,
    UserPromptOnlyTraceSetJsonDecodingResult,
    UserPromptOnlyTraceSetJsonDecodingSuccess,
)

_UTF8_BOM = b"\xef\xbb\xbf"


class _DuplicateJsonObjectKeyError(ValueError):
    pass


class DeterministicUserPromptOnlyTraceSetJsonDecoder:
    """Accept only the exact canonical UTF-8 bytes for one connected trace set."""

    def decode(self, document_bytes: bytes) -> UserPromptOnlyTraceSetJsonDecodingResult:
        if document_bytes.startswith(_UTF8_BOM):
            return _failure(
                document_bytes,
                UserPromptOnlyTraceSetJsonDecodingFailureReason.UTF8_BOM_NOT_ALLOWED,
            )

        try:
            text = document_bytes.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            return _failure(
                document_bytes,
                UserPromptOnlyTraceSetJsonDecodingFailureReason.MALFORMED_UTF8,
            )

        try:
            value = json.loads(text, object_pairs_hook=_reject_duplicate_keys)
        except _DuplicateJsonObjectKeyError:
            return _failure(
                document_bytes,
                UserPromptOnlyTraceSetJsonDecodingFailureReason.DUPLICATE_JSON_OBJECT_KEY,
            )
        except (json.JSONDecodeError, RecursionError):
            return _failure(
                document_bytes,
                UserPromptOnlyTraceSetJsonDecodingFailureReason.MALFORMED_JSON,
            )

        if _is_unsupported_document_identity(value):
            return _failure(
                document_bytes,
                UserPromptOnlyTraceSetJsonDecodingFailureReason.UNSUPPORTED_DOCUMENT_IDENTITY,
            )

        try:
            trace_set = _reconstruct_trace_set(value)
        except (ValidationError, TypeError, ValueError, KeyError):
            return _failure(
                document_bytes,
                UserPromptOnlyTraceSetJsonDecodingFailureReason.SCHEMA_VALIDATION_FAILED,
            )

        canonical_text = canonical_user_prompt_only_trace_set_json_text(trace_set)
        canonical_document_bytes = canonical_text.encode("utf-8")
        if document_bytes != canonical_document_bytes:
            return _failure(
                document_bytes,
                UserPromptOnlyTraceSetJsonDecodingFailureReason.NONCANONICAL_DOCUMENT,
                canonical_document_bytes=canonical_document_bytes,
            )

        return UserPromptOnlyTraceSetJsonDecodingSuccess(
            decoder_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_DECODER_V1,
            outcome=UserPromptOnlyTraceSetJsonDecodingOutcome.SUCCEEDED,
            document_bytes=document_bytes,
            trace_set=trace_set,
        )


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise _DuplicateJsonObjectKeyError
        result[key] = value
    return result


def _is_unsupported_document_identity(value: Any) -> bool:
    if not isinstance(value, dict):
        return False
    identity = value.get("format_identity")
    if not isinstance(identity, dict):
        return False
    name = identity.get("name")
    version = identity.get("version")
    is_well_formed = isinstance(name, str) and type(version) is int
    return is_well_formed and (
        name != CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_V1.name
        or version != CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_V1.version
    )


def _reconstruct_trace_set(value: Any) -> UserPromptOnlyTraceSet:
    if not isinstance(value, dict):
        raise ValueError("trace-set document must be one JSON object")
    expected_identity = {
        "name": CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_V1.name,
        "version": CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_V1.version,
    }
    if value["format_identity"] != expected_identity:
        raise ValueError("trace-set document requires the supported format identity")

    run_id = value["run_id"]
    suite = BenchmarkSuite.model_validate(value["source_suite"])
    decoding_result = BenchmarkSuiteJsonDecodingSuccess(
        decoder_identity=CANONICAL_BENCHMARK_SUITE_JSON_DECODER_V1,
        outcome=BenchmarkSuiteJsonDecodingOutcome.SUCCEEDED,
        document_bytes=canonical_benchmark_suite_json_text(suite).encode("utf-8"),
        suite=suite,
    )
    entries = value["task_traces"]
    if not isinstance(entries, list):
        raise ValueError("trace-set document requires one task-trace list")

    observations = tuple(
        _reconstruct_observation(task, entry, decoding_result)
        for task, entry in zip(suite.tasks, entries, strict=True)
    )
    attempt_set = UserPromptOnlyExecutionAttemptSet(
        format_identity=CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1,
        source_suite=suite,
        task_attempts=tuple(observation.source_attempt for observation in observations),
    )
    observation_set = UserPromptOnlyRuntimeObservationSet(
        format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_SET_V1,
        source_attempt_set=attempt_set,
        observations=observations,
    )
    traces = tuple(
        UserPromptOnlyTrace(
            format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_V1,
            run_id=run_id,
            source_attempt=observation.source_attempt,
            source_observation=observation,
        )
        for observation in observation_set.observations
    )
    return UserPromptOnlyTraceSet(
        format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_SET_V1,
        run_id=run_id,
        source_observation_set=observation_set,
        traces=traces,
    )


def _reconstruct_observation(
    task: BenchmarkTask,
    entry: Any,
    decoding_result: BenchmarkSuiteJsonDecodingSuccess,
) -> UserPromptOnlyRuntimeObservation:
    if not isinstance(entry, dict):
        raise ValueError("task-trace entries must be JSON objects")
    if entry["task_id"] != task.task_id:
        raise ValueError("task-trace entries must follow canonical suite task order")
    source_path = entry["source_path"]
    if not isinstance(source_path, str):
        raise ValueError("task-trace entries require one source-path string")

    load_result = BenchmarkSuiteJsonLoadSuccess(
        loader_identity=CANONICAL_BENCHMARK_SUITE_JSON_LOADER_V1,
        outcome=BenchmarkSuiteJsonLoadOutcome.SUCCEEDED,
        source_path=Path(source_path),
        maximum_size_bytes=CANONICAL_BENCHMARK_SUITE_JSON_MAX_SIZE_BYTES,
        document_bytes=decoding_result.document_bytes,
        decoding_result=decoding_result,
    )
    task_preparation = BenchmarkTaskPreparationSuccess(
        format_identity=CANONICAL_BENCHMARK_TASK_PREPARATION_V1,
        outcome=BenchmarkTaskPreparationOutcome.SUCCEEDED,
        source_load_result=load_result,
        baseline_identity=BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
        selected_task=task,
    )
    baseline_preparation = UserPromptOnlyBaselineInputPreparationSuccess(
        format_identity=CANONICAL_USER_PROMPT_ONLY_BASELINE_INPUT_PREPARATION_V1,
        outcome=UserPromptOnlyBaselineInputPreparationOutcome.SUCCEEDED,
        source_preparation=task_preparation,
        baseline_input=task.prompt,
    )
    run_specification = UserPromptOnlyRunSpecificationSuccess(
        format_identity=CANONICAL_USER_PROMPT_ONLY_RUN_SPECIFICATION_V1,
        outcome=UserPromptOnlyRunSpecificationOutcome.SUCCEEDED,
        source_preparation=baseline_preparation,
        runner_configuration=QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
        system_prompt=None,
        messages=(InvocationMessage(role=InvocationMessageRole.USER, content=task.prompt),),
    )
    attempt = UserPromptOnlyTaskExecutionAttempt(
        task_id=task.task_id,
        invocation_result=_reconstruct_invocation_result(
            entry["invocation_result"], run_specification
        ),
    )

    observation_value = entry["runtime_observation"]
    if not isinstance(observation_value, dict):
        raise ValueError("task-trace entries require one runtime-observation object")
    return UserPromptOnlyRuntimeObservation(
        format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_V1,
        source_attempt=attempt,
        runtime_evidence=_reconstruct_runtime_evidence(observation_value["runtime_evidence"]),
        elapsed_time_evidence=_reconstruct_availability_union(
            observation_value["elapsed_time_evidence"],
            AvailableElapsedTimeEvidence,
            UnavailableElapsedTimeEvidence,
        ),
        token_count_evidence=_reconstruct_availability_union(
            observation_value["token_count_evidence"],
            AvailableTokenCountEvidence,
            UnavailableTokenCountEvidence,
        ),
        termination_evidence=_reconstruct_availability_union(
            observation_value["termination_evidence"],
            AvailableTerminationEvidence,
            UnavailableTerminationEvidence,
        ),
    )


def _reconstruct_invocation_result(
    value: Any,
    run_specification: UserPromptOnlyRunSpecificationSuccess,
) -> UserPromptOnlyExecutionAttempt:
    if not isinstance(value, dict):
        raise ValueError("invocation results must be JSON objects")
    outcome = value.get("outcome")
    if outcome == UserPromptOnlyInvocationOutcome.SUCCEEDED.value:
        return UserPromptOnlyInvocationSuccess(
            format_identity=CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_V1,
            outcome=UserPromptOnlyInvocationOutcome.SUCCEEDED,
            source_run_specification=run_specification,
            output_text=value["output_text"],
        )
    if outcome == UserPromptOnlyInvocationOutcome.FAILED.value:
        return UserPromptOnlyInvocationFailure(
            format_identity=CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_V1,
            outcome=UserPromptOnlyInvocationOutcome.FAILED,
            reason=UserPromptOnlyInvocationFailureReason(value["reason"]),
            source_run_specification=run_specification,
        )
    raise ValueError("invocation results require a closed boundary-crossing outcome")


def _reconstruct_runtime_evidence(value: Any) -> OpenAiCompatibleRuntimeEvidence:
    if not isinstance(value, dict):
        raise ValueError("runtime evidence must be one JSON object")
    return OpenAiCompatibleRuntimeEvidence(
        api_protocol=OpenAiCompatibleApiProtocol(value["api_protocol"]),
        reported_runtime_identity=ReportedRuntimeIdentity(value["reported_runtime_identity"]),
        version_evidence=_reconstruct_availability_union(
            value["version_evidence"],
            AvailableRuntimeVersionEvidence,
            UnavailableRuntimeVersionEvidence,
        ),
    )


def _reconstruct_availability_union[AvailableT: BaseModel, UnavailableT: BaseModel](
    value: Any,
    available_type: type[AvailableT],
    unavailable_type: type[UnavailableT],
) -> AvailableT | UnavailableT:
    if not isinstance(value, dict):
        raise ValueError("observation evidence must be JSON objects")
    availability = value.get("availability")
    if availability == EvidenceAvailability.AVAILABLE.value:
        return available_type.model_validate(value)
    if availability == EvidenceAvailability.UNAVAILABLE.value:
        return unavailable_type.model_validate(value)
    raise ValueError("observation evidence requires a closed availability")


def _failure(
    document_bytes: bytes,
    reason: UserPromptOnlyTraceSetJsonDecodingFailureReason,
    *,
    canonical_document_bytes: bytes | None = None,
) -> UserPromptOnlyTraceSetJsonDecodingFailure:
    return UserPromptOnlyTraceSetJsonDecodingFailure(
        decoder_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_DECODER_V1,
        outcome=UserPromptOnlyTraceSetJsonDecodingOutcome.FAILED,
        reason=reason,
        evidence=UserPromptOnlyTraceSetJsonDecodingFailureEvidence(
            document_bytes=document_bytes,
            canonical_document_bytes=canonical_document_bytes,
        ),
    )
