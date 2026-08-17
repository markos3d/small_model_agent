from __future__ import annotations

import json
from typing import Any

import pytest
from pydantic import ValidationError

from smc.application.decode_user_prompt_only_trace_set_json import (
    DeterministicUserPromptOnlyTraceSetJsonDecoder,
)
from smc.application.serialize_user_prompt_only_trace_set_json import (
    DeterministicUserPromptOnlyTraceSetJsonSerializer,
)
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingSuccess
from smc.domain.user_prompt_only_trace_set import (
    UserPromptOnlyTraceSet,
    validate_canonical_user_prompt_only_trace_set,
)
from smc.domain.user_prompt_only_trace_set_json import UserPromptOnlyTraceSetJsonDocument
from smc.domain.user_prompt_only_trace_set_json_decoding import (
    CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_DECODER_V1,
    UserPromptOnlyTraceSetJsonDecodingFailure,
    UserPromptOnlyTraceSetJsonDecodingFailureEvidence,
    UserPromptOnlyTraceSetJsonDecodingFailureReason,
    UserPromptOnlyTraceSetJsonDecodingOutcome,
    UserPromptOnlyTraceSetJsonDecodingSuccess,
)
from tests.unit.test_user_prompt_only_trace_set import _trace_set


def _canonical_document_bytes(trace_set: UserPromptOnlyTraceSet) -> bytes:
    document = DeterministicUserPromptOnlyTraceSetJsonSerializer().serialize(trace_set)
    assert isinstance(document, UserPromptOnlyTraceSetJsonDocument)
    return document.text.encode(document.encoding)


def _compact_bytes(value: Any) -> bytes:
    text = json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":")) + "\n"
    return text.encode("utf-8")


def _assert_failure(
    result: object,
    reason: UserPromptOnlyTraceSetJsonDecodingFailureReason,
    document_bytes: bytes,
) -> UserPromptOnlyTraceSetJsonDecodingFailure:
    assert isinstance(result, UserPromptOnlyTraceSetJsonDecodingFailure)
    assert result.decoder_identity is CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_DECODER_V1
    assert result.outcome is UserPromptOnlyTraceSetJsonDecodingOutcome.FAILED
    assert result.reason is reason
    assert result.evidence.document_bytes == document_bytes
    return result


def test_decodes_canonical_bytes_into_one_equal_connected_trace_set() -> None:
    trace_set = _trace_set()
    document_bytes = _canonical_document_bytes(trace_set)

    result = DeterministicUserPromptOnlyTraceSetJsonDecoder().decode(document_bytes)

    assert isinstance(result, UserPromptOnlyTraceSetJsonDecodingSuccess)
    assert result.decoder_identity is CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_DECODER_V1
    assert result.outcome is UserPromptOnlyTraceSetJsonDecodingOutcome.SUCCEEDED
    assert result.document_bytes is document_bytes
    assert result.trace_set == trace_set
    validate_canonical_user_prompt_only_trace_set(result.trace_set)

    second = DeterministicUserPromptOnlyTraceSetJsonDecoder().decode(document_bytes)
    assert isinstance(second, UserPromptOnlyTraceSetJsonDecodingSuccess)
    assert second.trace_set == result.trace_set


def test_decoded_trace_set_re_establishes_exact_object_identity_links() -> None:
    document_bytes = _canonical_document_bytes(_trace_set())

    result = DeterministicUserPromptOnlyTraceSetJsonDecoder().decode(document_bytes)

    assert isinstance(result, UserPromptOnlyTraceSetJsonDecodingSuccess)
    decoded = result.trace_set
    observation_set = decoded.source_observation_set
    attempt_set = observation_set.source_attempt_set
    suite = attempt_set.source_suite
    for index, (attempt, observation, trace) in enumerate(
        zip(attempt_set.task_attempts, observation_set.observations, decoded.traces, strict=True)
    ):
        assert observation.source_attempt is attempt
        assert trace.source_attempt is attempt
        assert trace.source_observation is observation
        run_specification = attempt.invocation_result.source_run_specification
        task_preparation = run_specification.source_preparation.source_preparation
        decoding_result = task_preparation.source_load_result.decoding_result
        assert isinstance(decoding_result, BenchmarkSuiteJsonDecodingSuccess)
        assert decoding_result.suite is suite
        assert task_preparation.selected_task is suite.tasks[index]


def test_malformed_byte_and_json_input_returns_closed_failures() -> None:
    decoder = DeterministicUserPromptOnlyTraceSetJsonDecoder()

    bom = b"\xef\xbb\xbf{}"
    _assert_failure(
        decoder.decode(bom),
        UserPromptOnlyTraceSetJsonDecodingFailureReason.UTF8_BOM_NOT_ALLOWED,
        bom,
    )
    malformed_utf8 = b'{"run_id":"\xff"}'
    _assert_failure(
        decoder.decode(malformed_utf8),
        UserPromptOnlyTraceSetJsonDecodingFailureReason.MALFORMED_UTF8,
        malformed_utf8,
    )
    malformed_json = b'{"run_id":'
    _assert_failure(
        decoder.decode(malformed_json),
        UserPromptOnlyTraceSetJsonDecodingFailureReason.MALFORMED_JSON,
        malformed_json,
    )
    duplicate_key = b'{"run_id":"a","run_id":"b"}'
    _assert_failure(
        decoder.decode(duplicate_key),
        UserPromptOnlyTraceSetJsonDecodingFailureReason.DUPLICATE_JSON_OBJECT_KEY,
        duplicate_key,
    )


def test_unsupported_document_identity_returns_closed_failure() -> None:
    value = json.loads(_canonical_document_bytes(_trace_set()))
    value["format_identity"]["version"] = 2
    unsupported = _compact_bytes(value)

    result = DeterministicUserPromptOnlyTraceSetJsonDecoder().decode(unsupported)

    _assert_failure(
        result,
        UserPromptOnlyTraceSetJsonDecodingFailureReason.UNSUPPORTED_DOCUMENT_IDENTITY,
        unsupported,
    )


def test_schema_and_identity_breaking_input_returns_closed_failures() -> None:
    decoder = DeterministicUserPromptOnlyTraceSetJsonDecoder()
    canonical_value = json.loads(_canonical_document_bytes(_trace_set()))

    missing_run_id = {key: value for key, value in canonical_value.items() if key != "run_id"}
    invalid_run_id = json.loads(json.dumps(canonical_value))
    invalid_run_id["run_id"] = " invalid"
    reordered_entries = json.loads(json.dumps(canonical_value))
    reordered_entries["task_traces"] = list(reversed(reordered_entries["task_traces"]))
    incomplete_entries = json.loads(json.dumps(canonical_value))
    incomplete_entries["task_traces"] = incomplete_entries["task_traces"][:1]
    inconsistent_tokens = json.loads(json.dumps(canonical_value))
    inconsistent_tokens["task_traces"][0]["runtime_observation"]["token_count_evidence"][
        "total_token_count"
    ] = 9
    open_reason = json.loads(json.dumps(canonical_value))
    open_reason["task_traces"][1]["invocation_result"]["reason"] = "unknown_reason"
    invalid_output = json.loads(json.dumps(canonical_value))
    invalid_output["task_traces"][0]["invocation_result"]["output_text"] = ""

    for value in (
        missing_run_id,
        invalid_run_id,
        reordered_entries,
        incomplete_entries,
        inconsistent_tokens,
        open_reason,
        invalid_output,
    ):
        document_bytes = _compact_bytes(value)
        _assert_failure(
            decoder.decode(document_bytes),
            UserPromptOnlyTraceSetJsonDecodingFailureReason.SCHEMA_VALIDATION_FAILED,
            document_bytes,
        )


def test_noncanonical_documents_return_the_exact_canonical_replacement() -> None:
    decoder = DeterministicUserPromptOnlyTraceSetJsonDecoder()
    canonical_bytes = _canonical_document_bytes(_trace_set())
    value = json.loads(canonical_bytes)
    extra_key = json.loads(json.dumps(value))
    extra_key["annotation"] = "extra"
    reformatted = (json.dumps(value, indent=2) + "\n").encode("utf-8")

    for document_bytes in (canonical_bytes + b"\n", _compact_bytes(extra_key), reformatted):
        result = _assert_failure(
            decoder.decode(document_bytes),
            UserPromptOnlyTraceSetJsonDecodingFailureReason.NONCANONICAL_DOCUMENT,
            document_bytes,
        )
        assert result.evidence.canonical_document_bytes == canonical_bytes


def test_failure_contract_requires_replacement_only_for_noncanonical_documents() -> None:
    canonical_bytes = _canonical_document_bytes(_trace_set())

    unexpected_replacement = UserPromptOnlyTraceSetJsonDecodingFailureEvidence(
        document_bytes=b"{}",
        canonical_document_bytes=canonical_bytes,
    )
    unchanged_replacement = UserPromptOnlyTraceSetJsonDecodingFailureEvidence(
        document_bytes=canonical_bytes,
        canonical_document_bytes=canonical_bytes,
    )

    with pytest.raises(ValidationError, match="noncanonical document"):
        UserPromptOnlyTraceSetJsonDecodingFailure(
            decoder_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_DECODER_V1,
            outcome=UserPromptOnlyTraceSetJsonDecodingOutcome.FAILED,
            reason=UserPromptOnlyTraceSetJsonDecodingFailureReason.SCHEMA_VALIDATION_FAILED,
            evidence=unexpected_replacement,
        )
    with pytest.raises(ValidationError, match="different byte values"):
        UserPromptOnlyTraceSetJsonDecodingFailure(
            decoder_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_DECODER_V1,
            outcome=UserPromptOnlyTraceSetJsonDecodingOutcome.FAILED,
            reason=UserPromptOnlyTraceSetJsonDecodingFailureReason.NONCANONICAL_DOCUMENT,
            evidence=unchanged_replacement,
        )
