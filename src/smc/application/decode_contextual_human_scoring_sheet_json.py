"""Strict canonical decoder for contextual human scoring sheets."""

import json
from typing import Any

from pydantic import ValidationError

from smc.domain.contextual_human_scoring_sheet import (
    CANONICAL_CONTEXTUAL_HUMAN_SCORING_SHEET_JSON_DECODER_V1,
    CANONICAL_CONTEXTUAL_HUMAN_SCORING_SHEET_JSON_V1,
    ContextualHumanScoringSheetDecodedDocument,
    ContextualHumanScoringSheetDecodingFailure,
    ContextualHumanScoringSheetDecodingFailureReason,
    ContextualHumanScoringSheetDecodingOutcome,
    ContextualHumanScoringSheetDecodingResult,
    ContextualHumanScoringSheetDecodingSuccess,
    canonical_decoded_contextual_human_scoring_sheet_bytes,
)


class _DuplicateKey(ValueError):
    pass


class DeterministicContextualHumanScoringSheetJsonDecoder:
    def decode(self, document_bytes: bytes) -> ContextualHumanScoringSheetDecodingResult:
        if document_bytes.startswith(b"\xef\xbb\xbf"):
            return _failure(ContextualHumanScoringSheetDecodingFailureReason.UTF8_BOM_NOT_ALLOWED)
        try:
            text = document_bytes.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            return _failure(ContextualHumanScoringSheetDecodingFailureReason.MALFORMED_UTF8)
        try:
            value = json.loads(text, object_pairs_hook=_reject_duplicate_keys)
        except _DuplicateKey:
            return _failure(
                ContextualHumanScoringSheetDecodingFailureReason.DUPLICATE_JSON_OBJECT_KEY
            )
        except (json.JSONDecodeError, RecursionError):
            return _failure(ContextualHumanScoringSheetDecodingFailureReason.MALFORMED_JSON)
        if _unsupported_identity(value):
            return _failure(
                ContextualHumanScoringSheetDecodingFailureReason.UNSUPPORTED_DOCUMENT_IDENTITY
            )
        try:
            document = ContextualHumanScoringSheetDecodedDocument.model_validate(value)
        except (ValidationError, TypeError, ValueError):
            return _failure(
                ContextualHumanScoringSheetDecodingFailureReason.SCHEMA_VALIDATION_FAILED
            )
        if document_bytes != canonical_decoded_contextual_human_scoring_sheet_bytes(document):
            return _failure(ContextualHumanScoringSheetDecodingFailureReason.NONCANONICAL_DOCUMENT)
        return ContextualHumanScoringSheetDecodingSuccess(
            decoder_identity=CANONICAL_CONTEXTUAL_HUMAN_SCORING_SHEET_JSON_DECODER_V1,
            outcome=ContextualHumanScoringSheetDecodingOutcome.SUCCEEDED,
            document_bytes=document_bytes,
            document=document,
        )


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise _DuplicateKey
        result[key] = value
    return result


def _unsupported_identity(value: Any) -> bool:
    if not isinstance(value, dict) or not isinstance(value.get("format_identity"), dict):
        return False
    identity = value["format_identity"]
    return (
        isinstance(identity.get("name"), str)
        and type(identity.get("version")) is int
        and (
            identity.get("name") != CANONICAL_CONTEXTUAL_HUMAN_SCORING_SHEET_JSON_V1.name
            or identity.get("version") != CANONICAL_CONTEXTUAL_HUMAN_SCORING_SHEET_JSON_V1.version
        )
    )


def _failure(
    reason: ContextualHumanScoringSheetDecodingFailureReason,
) -> ContextualHumanScoringSheetDecodingFailure:
    return ContextualHumanScoringSheetDecodingFailure(
        decoder_identity=CANONICAL_CONTEXTUAL_HUMAN_SCORING_SHEET_JSON_DECODER_V1,
        outcome=ContextualHumanScoringSheetDecodingOutcome.FAILED,
        reason=reason,
    )
