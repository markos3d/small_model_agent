"""Decode exact canonical SMC context baseline plan JSON bytes."""

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any

from pydantic import ValidationError

from smc.domain.smc_context_baseline_plan import (
    CANONICAL_SMC_CONTEXT_BASELINE_PLAN_DECODER_V1,
    SmcContextBaselinePlan,
    SmcContextBaselinePlanDecodingFailure,
    SmcContextBaselinePlanDecodingFailureReason,
    SmcContextBaselinePlanDecodingResult,
    SmcContextBaselinePlanDecodingSuccess,
    canonical_smc_context_baseline_plan_json_text,
)


class _DuplicateKeyError(ValueError):
    pass


def _object_without_duplicates(pairs: Iterable[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise _DuplicateKeyError
        result[key] = value
    return result


class DeterministicSmcContextBaselinePlanDecoder:
    def decode(self, document_bytes: bytes) -> SmcContextBaselinePlanDecodingResult:
        if document_bytes.startswith(b"\xef\xbb\xbf"):
            return _failure(SmcContextBaselinePlanDecodingFailureReason.UTF8_BOM_NOT_ALLOWED)
        try:
            text = document_bytes.decode("utf-8")
        except UnicodeDecodeError:
            return _failure(SmcContextBaselinePlanDecodingFailureReason.MALFORMED_UTF8)
        try:
            value = json.loads(text, object_pairs_hook=_object_without_duplicates)
        except _DuplicateKeyError:
            return _failure(SmcContextBaselinePlanDecodingFailureReason.DUPLICATE_JSON_OBJECT_KEY)
        except json.JSONDecodeError:
            return _failure(SmcContextBaselinePlanDecodingFailureReason.MALFORMED_JSON)
        try:
            plan = SmcContextBaselinePlan.model_validate(value)
        except ValidationError:
            return _failure(SmcContextBaselinePlanDecodingFailureReason.SCHEMA_VALIDATION_FAILED)
        if canonical_smc_context_baseline_plan_json_text(plan).encode() != document_bytes:
            return _failure(SmcContextBaselinePlanDecodingFailureReason.NONCANONICAL_DOCUMENT)
        return SmcContextBaselinePlanDecodingSuccess(
            decoder_identity=CANONICAL_SMC_CONTEXT_BASELINE_PLAN_DECODER_V1,
            document_bytes=document_bytes,
            plan=plan,
        )


def _failure(
    reason: SmcContextBaselinePlanDecodingFailureReason,
) -> SmcContextBaselinePlanDecodingFailure:
    return SmcContextBaselinePlanDecodingFailure(
        decoder_identity=CANONICAL_SMC_CONTEXT_BASELINE_PLAN_DECODER_V1,
        reason=reason,
    )
