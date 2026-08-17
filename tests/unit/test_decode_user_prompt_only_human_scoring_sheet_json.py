from __future__ import annotations

import json
from typing import Any

import pytest

from smc.application.decode_user_prompt_only_human_scoring_sheet_json import (
    DeterministicUserPromptOnlyHumanScoringSheetJsonDecoder,
)
from smc.domain.user_prompt_only_human_scoring_sheet import (
    canonical_user_prompt_only_human_scoring_sheet_json_text,
)
from smc.domain.user_prompt_only_human_scoring_sheet_ingestion import (
    UserPromptOnlyHumanScoringSheetJsonDecodingFailure,
    UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason,
    UserPromptOnlyHumanScoringSheetJsonDecodingSuccess,
)
from tests.unit.test_user_prompt_only_trace_set import _trace_set


def _canonical_bytes(*, completed: bool = False) -> bytes:
    value = json.loads(canonical_user_prompt_only_human_scoring_sheet_json_text(_trace_set()))
    if completed:
        for item_index, item in enumerate(value["task_scoring_items"]):
            for score_index, score_name in enumerate(item["scores"]):
                item["scores"][score_name] = (item_index + score_index) % 5
    return (json.dumps(value, ensure_ascii=True, indent=2) + "\n").encode("utf-8")


def _assert_failure(
    document_bytes: bytes,
    reason: UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason,
) -> UserPromptOnlyHumanScoringSheetJsonDecodingFailure:
    result = DeterministicUserPromptOnlyHumanScoringSheetJsonDecoder().decode(document_bytes)
    assert isinstance(result, UserPromptOnlyHumanScoringSheetJsonDecodingFailure)
    assert result.reason is reason
    assert set(result.model_dump()) == {"decoder_identity", "outcome", "reason"}
    return result


def test_decodes_exact_blank_and_completed_documents_without_stored_evidence() -> None:
    decoder = DeterministicUserPromptOnlyHumanScoringSheetJsonDecoder()
    blank_bytes = _canonical_bytes()
    completed_bytes = _canonical_bytes(completed=True)

    blank = decoder.decode(blank_bytes)
    completed = decoder.decode(completed_bytes)

    assert isinstance(blank, UserPromptOnlyHumanScoringSheetJsonDecodingSuccess)
    assert blank.document_bytes is blank_bytes
    assert all(
        score is None
        for item in blank.document.task_scoring_items
        for score in item.scores.model_dump().values()
    )
    assert isinstance(completed, UserPromptOnlyHumanScoringSheetJsonDecodingSuccess)
    assert all(
        type(score) is int
        for item in completed.document.task_scoring_items
        for score in item.scores.model_dump().values()
    )


@pytest.mark.parametrize(
    ("document_bytes", "reason"),
    (
        (
            b"\xef\xbb\xbf{}",
            UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason.UTF8_BOM_NOT_ALLOWED,
        ),
        (
            b'{"run_id":"\xff"}',
            UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason.MALFORMED_UTF8,
        ),
        (
            b'{"run_id":',
            UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason.MALFORMED_JSON,
        ),
        (
            b'{"run_id":"a","run_id":"b"}',
            UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason.DUPLICATE_JSON_OBJECT_KEY,
        ),
    ),
)
def test_rejects_malformed_input_with_sanitized_closed_evidence(
    document_bytes: bytes,
    reason: UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason,
) -> None:
    _assert_failure(document_bytes, reason)


def test_rejects_unsupported_identity_and_closed_schema_violations() -> None:
    unsupported = json.loads(_canonical_bytes())
    unsupported["format_identity"]["version"] = 2
    unsupported_bytes = (json.dumps(unsupported, ensure_ascii=True, indent=2) + "\n").encode()
    _assert_failure(
        unsupported_bytes,
        UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason.UNSUPPORTED_DOCUMENT_IDENTITY,
    )

    canonical = json.loads(_canonical_bytes())
    invalid_values: list[Any] = [True, 2.0, 5, "4"]
    for invalid_value in invalid_values:
        value = json.loads(json.dumps(canonical))
        value["task_scoring_items"][0]["scores"]["task_understanding"] = invalid_value
        document_bytes = (json.dumps(value, ensure_ascii=True, indent=2) + "\n").encode()
        _assert_failure(
            document_bytes,
            UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason.SCHEMA_VALIDATION_FAILED,
        )

    extra = json.loads(json.dumps(canonical))
    extra["reviewer"] = "not-authorized"
    _assert_failure(
        (json.dumps(extra, ensure_ascii=True, indent=2) + "\n").encode(),
        UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason.SCHEMA_VALIDATION_FAILED,
    )


def test_rejects_semantically_equal_noncanonical_bytes_without_replacement_evidence() -> None:
    canonical = _canonical_bytes(completed=True)
    compact = (json.dumps(json.loads(canonical), ensure_ascii=True) + "\n").encode()

    for document_bytes in (canonical + b"\n", compact, canonical.replace(b"\n", b"\r\n")):
        _assert_failure(
            document_bytes,
            UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason.NONCANONICAL_DOCUMENT,
        )
