"""Decode byte-exact canonical benchmark-suite JSON entirely in memory."""

from __future__ import annotations

import json
from typing import Any

from pydantic import ValidationError

from smc.domain.benchmark_suite import CANONICAL_BENCHMARK_SUITE_V1, BenchmarkSuite
from smc.domain.benchmark_suite_json import canonical_benchmark_suite_json_text
from smc.domain.benchmark_suite_json_decoding import (
    CANONICAL_BENCHMARK_SUITE_JSON_DECODER_V1,
    BenchmarkSuiteJsonDecodingFailure,
    BenchmarkSuiteJsonDecodingFailureEvidence,
    BenchmarkSuiteJsonDecodingFailureReason,
    BenchmarkSuiteJsonDecodingOutcome,
    BenchmarkSuiteJsonDecodingResult,
    BenchmarkSuiteJsonDecodingSuccess,
)
from smc.domain.benchmark_task import CANONICAL_BENCHMARK_TASK_V1

_UTF8_BOM = b"\xef\xbb\xbf"


class _DuplicateJsonObjectKeyError(ValueError):
    pass


class DeterministicBenchmarkSuiteJsonDecoder:
    """Accept only the exact canonical UTF-8 bytes for one validated suite."""

    def decode(self, document_bytes: bytes) -> BenchmarkSuiteJsonDecodingResult:
        if document_bytes.startswith(_UTF8_BOM):
            return _failure(
                document_bytes,
                BenchmarkSuiteJsonDecodingFailureReason.UTF8_BOM_NOT_ALLOWED,
            )

        try:
            text = document_bytes.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            return _failure(
                document_bytes,
                BenchmarkSuiteJsonDecodingFailureReason.MALFORMED_UTF8,
            )

        try:
            value = json.loads(text, object_pairs_hook=_reject_duplicate_keys)
        except _DuplicateJsonObjectKeyError:
            return _failure(
                document_bytes,
                BenchmarkSuiteJsonDecodingFailureReason.DUPLICATE_JSON_OBJECT_KEY,
            )
        except (json.JSONDecodeError, RecursionError):
            return _failure(
                document_bytes,
                BenchmarkSuiteJsonDecodingFailureReason.MALFORMED_JSON,
            )

        unsupported_identity = _unsupported_identity_reason(value)
        if unsupported_identity is not None:
            return _failure(document_bytes, unsupported_identity)

        try:
            suite = BenchmarkSuite.model_validate(value)
        except (ValidationError, TypeError, ValueError):
            return _failure(
                document_bytes,
                BenchmarkSuiteJsonDecodingFailureReason.SCHEMA_VALIDATION_FAILED,
            )

        canonical_document_bytes = canonical_benchmark_suite_json_text(suite).encode("utf-8")
        if document_bytes != canonical_document_bytes:
            return _failure(
                document_bytes,
                BenchmarkSuiteJsonDecodingFailureReason.NONCANONICAL_DOCUMENT,
                canonical_document_bytes=canonical_document_bytes,
            )

        return BenchmarkSuiteJsonDecodingSuccess(
            decoder_identity=CANONICAL_BENCHMARK_SUITE_JSON_DECODER_V1,
            outcome=BenchmarkSuiteJsonDecodingOutcome.SUCCEEDED,
            document_bytes=document_bytes,
            suite=suite,
        )


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise _DuplicateJsonObjectKeyError
        result[key] = value
    return result


def _unsupported_identity_reason(
    value: Any,
) -> BenchmarkSuiteJsonDecodingFailureReason | None:
    if not isinstance(value, dict):
        return None
    suite_identity = value.get("format_identity")
    if _is_unsupported_identity(
        suite_identity,
        name=CANONICAL_BENCHMARK_SUITE_V1.name,
        version=CANONICAL_BENCHMARK_SUITE_V1.version,
    ):
        return BenchmarkSuiteJsonDecodingFailureReason.UNSUPPORTED_SUITE_IDENTITY

    tasks = value.get("tasks")
    if not isinstance(tasks, list):
        return None
    for task in tasks:
        if not isinstance(task, dict):
            continue
        task_identity = task.get("format_identity")
        if _is_unsupported_identity(
            task_identity,
            name=CANONICAL_BENCHMARK_TASK_V1.name,
            version=CANONICAL_BENCHMARK_TASK_V1.version,
        ):
            return BenchmarkSuiteJsonDecodingFailureReason.UNSUPPORTED_TASK_IDENTITY
    return None


def _is_unsupported_identity(value: Any, *, name: str, version: int) -> bool:
    if not isinstance(value, dict):
        return False
    candidate_name = value.get("name")
    candidate_version = value.get("version")
    is_well_formed = isinstance(candidate_name, str) and type(candidate_version) is int
    return is_well_formed and (candidate_name != name or candidate_version != version)


def _failure(
    document_bytes: bytes,
    reason: BenchmarkSuiteJsonDecodingFailureReason,
    *,
    canonical_document_bytes: bytes | None = None,
) -> BenchmarkSuiteJsonDecodingFailure:
    return BenchmarkSuiteJsonDecodingFailure(
        decoder_identity=CANONICAL_BENCHMARK_SUITE_JSON_DECODER_V1,
        outcome=BenchmarkSuiteJsonDecodingOutcome.FAILED,
        reason=reason,
        evidence=BenchmarkSuiteJsonDecodingFailureEvidence(
            document_bytes=document_bytes,
            canonical_document_bytes=canonical_document_bytes,
        ),
    )
