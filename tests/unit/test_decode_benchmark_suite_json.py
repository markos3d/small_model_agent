from __future__ import annotations

import json
from typing import Any

import pytest
from pydantic import ValidationError

from smc.application.decode_benchmark_suite_json import (
    DeterministicBenchmarkSuiteJsonDecoder,
)
from smc.application.serialize_benchmark_suite_json import (
    DeterministicBenchmarkSuiteJsonSerializer,
)
from smc.domain.benchmark_suite import CANONICAL_BENCHMARK_SUITE_V1, BenchmarkSuite
from smc.domain.benchmark_suite_json_decoding import (
    CANONICAL_BENCHMARK_SUITE_JSON_DECODER_V1,
    BenchmarkSuiteJsonDecoderIdentity,
    BenchmarkSuiteJsonDecodingFailure,
    BenchmarkSuiteJsonDecodingFailureEvidence,
    BenchmarkSuiteJsonDecodingFailureReason,
    BenchmarkSuiteJsonDecodingOutcome,
    BenchmarkSuiteJsonDecodingSuccess,
)
from smc.domain.benchmark_task import (
    CANONICAL_BENCHMARK_TASK_V1,
    BenchmarkExpectedEvidence,
    BenchmarkTask,
    BenchmarkTaskCategory,
)


def _suite() -> BenchmarkSuite:
    return BenchmarkSuite(
        format_identity=CANONICAL_BENCHMARK_SUITE_V1,
        suite_id="phase5-core",
        tasks=(
            BenchmarkTask(
                format_identity=CANONICAL_BENCHMARK_TASK_V1,
                task_id="task-a",
                category=BenchmarkTaskCategory.CROSS_STACK_FEATURE,
                prompt='Implement "café".',
                repository_version="abc123",
                expected_evidence=BenchmarkExpectedEvidence(
                    required_artifact_paths=("src/task-a.ts",),
                ),
            ),
        ),
    )


def _canonical_bytes() -> bytes:
    document = DeterministicBenchmarkSuiteJsonSerializer().serialize(_suite())
    return document.text.encode(document.encoding)


def _failure(document_bytes: bytes) -> BenchmarkSuiteJsonDecodingFailure:
    result = DeterministicBenchmarkSuiteJsonDecoder().decode(document_bytes)
    assert isinstance(result, BenchmarkSuiteJsonDecodingFailure)
    assert result.decoder_identity is CANONICAL_BENCHMARK_SUITE_JSON_DECODER_V1
    assert result.outcome is BenchmarkSuiteJsonDecodingOutcome.FAILED
    assert result.evidence.document_bytes is document_bytes
    return result


def test_decoder_returns_validated_suite_and_preserves_exact_canonical_bytes() -> None:
    document_bytes = _canonical_bytes()

    result = DeterministicBenchmarkSuiteJsonDecoder().decode(document_bytes)

    assert isinstance(result, BenchmarkSuiteJsonDecodingSuccess)
    assert result.decoder_identity is CANONICAL_BENCHMARK_SUITE_JSON_DECODER_V1
    assert result.outcome is BenchmarkSuiteJsonDecodingOutcome.SUCCEEDED
    assert result.document_bytes is document_bytes
    assert result.suite == _suite()
    assert isinstance(result.suite, BenchmarkSuite)


@pytest.mark.parametrize(
    ("document_bytes", "reason"),
    [
        (
            b"\xef\xbb\xbf" + _canonical_bytes(),
            BenchmarkSuiteJsonDecodingFailureReason.UTF8_BOM_NOT_ALLOWED,
        ),
        (b'"\xff"\n', BenchmarkSuiteJsonDecodingFailureReason.MALFORMED_UTF8),
        (b'{"format_identity":\n', BenchmarkSuiteJsonDecodingFailureReason.MALFORMED_JSON),
        (
            b'{"format_identity":{},"format_identity":{}}\n',
            BenchmarkSuiteJsonDecodingFailureReason.DUPLICATE_JSON_OBJECT_KEY,
        ),
    ],
)
def test_decoder_returns_closed_lexical_failures(
    document_bytes: bytes,
    reason: BenchmarkSuiteJsonDecodingFailureReason,
) -> None:
    result = _failure(document_bytes)

    assert result.reason is reason
    assert result.evidence.canonical_document_bytes is None


def test_decoder_rejects_duplicate_keys_at_any_object_depth() -> None:
    document_bytes = _canonical_bytes().replace(
        b'"suite_id":"phase5-core"',
        b'"suite_id":"phase5-core","suite_id":"phase5-core"',
    )

    result = _failure(document_bytes)

    assert result.reason is BenchmarkSuiteJsonDecodingFailureReason.DUPLICATE_JSON_OBJECT_KEY


@pytest.mark.parametrize(
    ("mutation", "reason"),
    [
        (
            lambda value: value["format_identity"].update(version=2),
            BenchmarkSuiteJsonDecodingFailureReason.UNSUPPORTED_SUITE_IDENTITY,
        ),
        (
            lambda value: value["tasks"][0]["format_identity"].update(version=2),
            BenchmarkSuiteJsonDecodingFailureReason.UNSUPPORTED_TASK_IDENTITY,
        ),
        (
            lambda value: value.update(suite_id="invalid suite id"),
            BenchmarkSuiteJsonDecodingFailureReason.SCHEMA_VALIDATION_FAILED,
        ),
        (
            lambda value: value.update(format_identity={"name": "canonical_benchmark_suite"}),
            BenchmarkSuiteJsonDecodingFailureReason.SCHEMA_VALIDATION_FAILED,
        ),
    ],
)
def test_decoder_distinguishes_identity_and_schema_failures(
    mutation: Any,
    reason: BenchmarkSuiteJsonDecodingFailureReason,
) -> None:
    value = json.loads(_canonical_bytes())
    mutation(value)
    document_bytes = (json.dumps(value, separators=(",", ":")) + "\n").encode("utf-8")

    result = _failure(document_bytes)

    assert result.reason is reason
    assert result.evidence.canonical_document_bytes is None


@pytest.mark.parametrize(
    "document_bytes",
    [
        _canonical_bytes().replace(b',"suite_id"', b', "suite_id"'),
        _canonical_bytes().removesuffix(b"\n"),
        _canonical_bytes().replace(b"caf\\u00e9", "café".encode()),
    ],
)
def test_semantically_equivalent_noncanonical_json_is_rejected_with_exact_evidence(
    document_bytes: bytes,
) -> None:
    result = _failure(document_bytes)

    assert result.reason is BenchmarkSuiteJsonDecodingFailureReason.NONCANONICAL_DOCUMENT
    assert result.evidence.canonical_document_bytes == _canonical_bytes()
    assert result.evidence.canonical_document_bytes != document_bytes


def test_decoder_is_deterministic_for_success_and_every_failure() -> None:
    decoder = DeterministicBenchmarkSuiteJsonDecoder()
    inputs = (
        _canonical_bytes(),
        b"\xef\xbb\xbf" + _canonical_bytes(),
        b"\xff",
        b"{",
        b'{"duplicate":1,"duplicate":2}\n',
        _canonical_bytes().replace(b'"version":1', b'"version":2', 1),
        _canonical_bytes().replace(b'"task_id":"task-a"', b'"task_id":"bad id"'),
        _canonical_bytes().removesuffix(b"\n"),
    )

    for document_bytes in inputs:
        assert decoder.decode(document_bytes) == decoder.decode(document_bytes)


def test_decoding_result_contract_is_closed_and_immutable() -> None:
    document_bytes = _canonical_bytes()
    success = DeterministicBenchmarkSuiteJsonDecoder().decode(document_bytes)
    assert isinstance(success, BenchmarkSuiteJsonDecodingSuccess)
    failure = _failure(document_bytes.removesuffix(b"\n"))

    with pytest.raises(ValidationError, match="supported decoder identity"):
        BenchmarkSuiteJsonDecodingSuccess(
            decoder_identity={"name": "canonical_benchmark_suite_json_decoder", "version": 2},
            outcome=BenchmarkSuiteJsonDecodingOutcome.SUCCEEDED,
            document_bytes=document_bytes,
            suite=success.suite,
        )
    with pytest.raises(ValidationError, match="exact canonical document bytes"):
        BenchmarkSuiteJsonDecodingSuccess(
            decoder_identity=CANONICAL_BENCHMARK_SUITE_JSON_DECODER_V1,
            outcome=BenchmarkSuiteJsonDecodingOutcome.SUCCEEDED,
            document_bytes=document_bytes.removesuffix(b"\n"),
            suite=success.suite,
        )
    with pytest.raises(ValidationError, match="canonical replacement evidence"):
        BenchmarkSuiteJsonDecodingFailure(
            decoder_identity=CANONICAL_BENCHMARK_SUITE_JSON_DECODER_V1,
            outcome=BenchmarkSuiteJsonDecodingOutcome.FAILED,
            reason=BenchmarkSuiteJsonDecodingFailureReason.MALFORMED_JSON,
            evidence=BenchmarkSuiteJsonDecodingFailureEvidence(
                document_bytes=b"{",
                canonical_document_bytes=document_bytes,
            ),
        )
    with pytest.raises(ValidationError):
        BenchmarkSuiteJsonDecoderIdentity(name="Canonical decoder", version=1)
    with pytest.raises(ValidationError):
        success.document_bytes = b"changed"
    with pytest.raises(ValidationError):
        failure.evidence.document_bytes = b"changed"
    with pytest.raises(ValidationError):
        BenchmarkSuiteJsonDecodingFailure.model_validate(
            {**failure.model_dump(), "unknown": "rejected"}
        )
