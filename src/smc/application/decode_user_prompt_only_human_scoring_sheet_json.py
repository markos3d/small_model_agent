"""Decode only exact canonical editable human-scoring-sheet JSON bytes."""

from __future__ import annotations

import json
from typing import Any

from pydantic import ValidationError

from smc.domain.user_prompt_only_human_scoring_sheet import (
    CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_JSON_V1,
)
from smc.domain.user_prompt_only_human_scoring_sheet_ingestion import (
    CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_JSON_DECODER_V1,
    UserPromptOnlyHumanScoringSheetDecodedDocument,
    UserPromptOnlyHumanScoringSheetJsonDecodingFailure,
    UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason,
    UserPromptOnlyHumanScoringSheetJsonDecodingOutcome,
    UserPromptOnlyHumanScoringSheetJsonDecodingResult,
    UserPromptOnlyHumanScoringSheetJsonDecodingSuccess,
    canonical_decoded_human_scoring_sheet_json_bytes,
)

_UTF8_BOM = b"\xef\xbb\xbf"


class _DuplicateJsonObjectKeyError(ValueError):
    pass


class DeterministicUserPromptOnlyHumanScoringSheetJsonDecoder:
    """Accept only the exact canonical bytes of one ADR-0029 editable sheet."""

    def decode(
        self,
        document_bytes: bytes,
    ) -> UserPromptOnlyHumanScoringSheetJsonDecodingResult:
        if document_bytes.startswith(_UTF8_BOM):
            return _failure(
                UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason.UTF8_BOM_NOT_ALLOWED
            )

        try:
            text = document_bytes.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            return _failure(UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason.MALFORMED_UTF8)

        try:
            value = json.loads(text, object_pairs_hook=_reject_duplicate_keys)
        except _DuplicateJsonObjectKeyError:
            return _failure(
                UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason.DUPLICATE_JSON_OBJECT_KEY
            )
        except (json.JSONDecodeError, RecursionError):
            return _failure(UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason.MALFORMED_JSON)

        if _is_unsupported_document_identity(value):
            return _failure(
                UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason.UNSUPPORTED_DOCUMENT_IDENTITY
            )

        try:
            document = UserPromptOnlyHumanScoringSheetDecodedDocument.model_validate(value)
        except (ValidationError, TypeError, ValueError):
            return _failure(
                UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason.SCHEMA_VALIDATION_FAILED
            )

        if document_bytes != canonical_decoded_human_scoring_sheet_json_bytes(document):
            return _failure(
                UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason.NONCANONICAL_DOCUMENT
            )

        return UserPromptOnlyHumanScoringSheetJsonDecodingSuccess(
            decoder_identity=CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_JSON_DECODER_V1,
            outcome=UserPromptOnlyHumanScoringSheetJsonDecodingOutcome.SUCCEEDED,
            document_bytes=document_bytes,
            document=document,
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
        name != CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_JSON_V1.name
        or version != CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_JSON_V1.version
    )


def _failure(
    reason: UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason,
) -> UserPromptOnlyHumanScoringSheetJsonDecodingFailure:
    return UserPromptOnlyHumanScoringSheetJsonDecodingFailure(
        decoder_identity=CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORING_SHEET_JSON_DECODER_V1,
        outcome=UserPromptOnlyHumanScoringSheetJsonDecodingOutcome.FAILED,
        reason=reason,
    )
