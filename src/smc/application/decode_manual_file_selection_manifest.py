"""Decode exact canonical manual-file-selection manifest JSON bytes."""

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any

from pydantic import ValidationError

from smc.domain.manual_file_selection import (
    CANONICAL_MANUAL_FILE_SELECTION_MANIFEST_DECODER_V1,
    ManualFileSelectionManifest,
    ManualFileSelectionManifestDecodingFailure,
    ManualFileSelectionManifestDecodingFailureReason,
    ManualFileSelectionManifestDecodingResult,
    ManualFileSelectionManifestDecodingSuccess,
    canonical_manual_file_selection_manifest_json_text,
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


class DeterministicManualFileSelectionManifestDecoder:
    def decode(self, document_bytes: bytes) -> ManualFileSelectionManifestDecodingResult:
        if document_bytes.startswith(b"\xef\xbb\xbf"):
            return _failure(ManualFileSelectionManifestDecodingFailureReason.UTF8_BOM_NOT_ALLOWED)
        try:
            text = document_bytes.decode("utf-8")
        except UnicodeDecodeError:
            return _failure(ManualFileSelectionManifestDecodingFailureReason.MALFORMED_UTF8)
        try:
            value = json.loads(text, object_pairs_hook=_object_without_duplicates)
        except _DuplicateKeyError:
            return _failure(
                ManualFileSelectionManifestDecodingFailureReason.DUPLICATE_JSON_OBJECT_KEY
            )
        except json.JSONDecodeError:
            return _failure(ManualFileSelectionManifestDecodingFailureReason.MALFORMED_JSON)
        try:
            manifest = ManualFileSelectionManifest.model_validate(value)
        except ValidationError:
            return _failure(
                ManualFileSelectionManifestDecodingFailureReason.SCHEMA_VALIDATION_FAILED
            )
        if canonical_manual_file_selection_manifest_json_text(manifest).encode() != document_bytes:
            return _failure(ManualFileSelectionManifestDecodingFailureReason.NONCANONICAL_DOCUMENT)
        return ManualFileSelectionManifestDecodingSuccess(
            decoder_identity=CANONICAL_MANUAL_FILE_SELECTION_MANIFEST_DECODER_V1,
            document_bytes=document_bytes,
            manifest=manifest,
        )


def _failure(
    reason: ManualFileSelectionManifestDecodingFailureReason,
) -> ManualFileSelectionManifestDecodingFailure:
    return ManualFileSelectionManifestDecodingFailure(
        decoder_identity=CANONICAL_MANUAL_FILE_SELECTION_MANIFEST_DECODER_V1,
        reason=reason,
    )
