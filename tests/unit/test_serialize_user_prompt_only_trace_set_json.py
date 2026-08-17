from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from smc.application.serialize_user_prompt_only_trace_set_json import (
    DeterministicUserPromptOnlyTraceSetJsonSerializer,
)
from smc.domain.benchmark_suite_json import canonical_benchmark_suite_json_text
from smc.domain.user_prompt_only_trace_set_json import (
    CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_V1,
    UserPromptOnlyTraceSetJsonDocument,
    UserPromptOnlyTraceSetJsonSerializationFailure,
    UserPromptOnlyTraceSetJsonSerializationFailureReason,
    UserPromptOnlyTraceSetJsonSerializationOutcome,
)
from tests.unit.test_user_prompt_only_trace_set import _trace_set


def test_serializes_canonical_trace_set_to_exact_deterministic_document() -> None:
    trace_set = _trace_set()
    serializer = DeterministicUserPromptOnlyTraceSetJsonSerializer()

    result = serializer.serialize(trace_set)

    assert isinstance(result, UserPromptOnlyTraceSetJsonDocument)
    assert result.source_trace_set is trace_set
    assert result.serializer_identity is CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_V1
    assert result.media_type == "application/json"
    assert result.encoding == "utf-8"
    assert result.text.endswith("\n")
    assert not result.text.endswith("\n\n")

    second = serializer.serialize(trace_set)
    assert isinstance(second, UserPromptOnlyTraceSetJsonDocument)
    assert second.text == result.text

    value = json.loads(result.text)
    suite = trace_set.source_observation_set.source_attempt_set.source_suite
    assert list(value.keys()) == ["format_identity", "run_id", "source_suite", "task_traces"]
    assert value["format_identity"] == {
        "name": "canonical_user_prompt_only_trace_set_json",
        "version": 1,
    }
    assert value["run_id"] == trace_set.run_id
    assert value["source_suite"] == json.loads(canonical_benchmark_suite_json_text(suite))
    assert [entry["task_id"] for entry in value["task_traces"]] == [
        trace.task_id for trace in trace_set.traces
    ]


def test_serializes_only_free_evidence_per_task_trace() -> None:
    trace_set = _trace_set()

    result = DeterministicUserPromptOnlyTraceSetJsonSerializer().serialize(trace_set)

    assert isinstance(result, UserPromptOnlyTraceSetJsonDocument)
    value = json.loads(result.text)
    for entry, trace in zip(value["task_traces"], trace_set.traces, strict=True):
        assert list(entry.keys()) == [
            "task_id",
            "source_path",
            "invocation_result",
            "runtime_observation",
        ]
        run_specification = trace.source_attempt.invocation_result.source_run_specification
        load_result = run_specification.source_preparation.source_preparation.source_load_result
        assert entry["source_path"] == str(load_result.source_path)
        observation = trace.source_observation
        assert entry["runtime_observation"] == {
            "runtime_evidence": observation.runtime_evidence.model_dump(mode="json"),
            "elapsed_time_evidence": observation.elapsed_time_evidence.model_dump(mode="json"),
            "token_count_evidence": observation.token_count_evidence.model_dump(mode="json"),
            "termination_evidence": observation.termination_evidence.model_dump(mode="json"),
        }

    succeeded_entry, failed_entry = value["task_traces"]
    assert succeeded_entry["invocation_result"] == {
        "outcome": "succeeded",
        "output_text": "Result for customer-filtering.",
    }
    assert failed_entry["invocation_result"] == {
        "outcome": "failed",
        "reason": "runner_exception",
    }


def test_noncanonical_trace_set_returns_closed_sanitized_failure() -> None:
    valid = _trace_set()
    serializer = DeterministicUserPromptOnlyTraceSetJsonSerializer()
    mixed_run = valid.model_copy(update={"run_id": "another-run"})
    reordered = valid.model_copy(update={"traces": tuple(reversed(valid.traces))})

    for noncanonical in (mixed_run, reordered):
        result = serializer.serialize(noncanonical)

        assert isinstance(result, UserPromptOnlyTraceSetJsonSerializationFailure)
        assert result.serializer_identity is CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_V1
        assert result.outcome is UserPromptOnlyTraceSetJsonSerializationOutcome.FAILED
        assert result.reason is (
            UserPromptOnlyTraceSetJsonSerializationFailureReason.NONCANONICAL_TRACE_SET
        )
        assert result.model_dump().keys() == {"serializer_identity", "outcome", "reason"}


def test_document_contract_rejects_tampered_evidence() -> None:
    trace_set = _trace_set()
    document = DeterministicUserPromptOnlyTraceSetJsonSerializer().serialize(trace_set)
    assert isinstance(document, UserPromptOnlyTraceSetJsonDocument)

    with pytest.raises(ValidationError, match="exact version 1 projection"):
        UserPromptOnlyTraceSetJsonDocument(
            source_trace_set=trace_set,
            serializer_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_V1,
            media_type="application/json",
            encoding="utf-8",
            text=document.text + "\n",
        )
    with pytest.raises(ValidationError, match="application/json media type"):
        UserPromptOnlyTraceSetJsonDocument(
            source_trace_set=trace_set,
            serializer_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_V1,
            media_type="text/json",
            encoding="utf-8",
            text=document.text,
        )
    with pytest.raises(ValidationError, match="UTF-8 encoding"):
        UserPromptOnlyTraceSetJsonDocument(
            source_trace_set=trace_set,
            serializer_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_V1,
            media_type="application/json",
            encoding="utf-16",
            text=document.text,
        )
    with pytest.raises(ValidationError, match="supported serializer identity"):
        UserPromptOnlyTraceSetJsonDocument(
            source_trace_set=trace_set,
            serializer_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_SET_JSON_V1.model_copy(
                update={"version": 2}
            ),
            media_type="application/json",
            encoding="utf-8",
            text=document.text,
        )
