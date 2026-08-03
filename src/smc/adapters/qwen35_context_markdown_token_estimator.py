"""Offline Qwen3.5-27B estimator for one exact rendered Markdown context."""

from __future__ import annotations

import hashlib
import stat
from enum import StrEnum
from pathlib import Path

from tokenizers import Tokenizer

from smc.application.ports.context_markdown_token_estimator import (
    ContextMarkdownTokenEstimate,
    ContextMarkdownTokenEstimateRequest,
    ContextMarkdownTokenEstimatorPort,
)
from smc.domain.context_markdown_accounting import ContextMarkdownTokenEstimatorIdentity

QWEN35_27B_CONTEXT_MARKDOWN_TOKEN_ESTIMATOR_V1 = ContextMarkdownTokenEstimatorIdentity(
    name="qwen35_27b_context_markdown_tokenizer",
    version=1,
)

_QWEN35_27B_TOKENIZER_SHA256 = "5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42"


class Qwen35ContextMarkdownTokenEstimatorInitializationReason(StrEnum):
    """Closed reasons why the configured tokenizer cannot initialize."""

    INVALID_ARTIFACT_PATH = "invalid_artifact_path"
    ARTIFACT_UNAVAILABLE = "artifact_unavailable"
    ARTIFACT_DIGEST_MISMATCH = "artifact_digest_mismatch"
    ARTIFACT_INVALID = "artifact_invalid"


class Qwen35ContextMarkdownTokenEstimatorInitializationError(Exception):
    """Fail-fast initialization error for the local tokenizer artifact."""

    def __init__(
        self,
        reason: Qwen35ContextMarkdownTokenEstimatorInitializationReason,
    ) -> None:
        self.reason = reason
        super().__init__(reason.value)


class Qwen35ContextMarkdownTokenEstimationReason(StrEnum):
    """Closed reasons why exact Markdown estimation cannot complete."""

    UNSUPPORTED_UNICODE_SCALAR = "unsupported_unicode_scalar"
    TOKENIZER_EXECUTION_FAILED = "tokenizer_execution_failed"


class Qwen35ContextMarkdownTokenEstimationError(Exception):
    """Tokenizer execution error outside the accounting-result union."""

    def __init__(self, reason: Qwen35ContextMarkdownTokenEstimationReason) -> None:
        self.reason = reason
        super().__init__(reason.value)


class Qwen35ContextMarkdownTokenEstimator(ContextMarkdownTokenEstimatorPort):
    """Count exact Markdown tokens with one verified, retained Qwen tokenizer."""

    def __init__(self, tokenizer_json_path: Path) -> None:
        if not isinstance(tokenizer_json_path, Path) or not tokenizer_json_path.is_absolute():
            raise Qwen35ContextMarkdownTokenEstimatorInitializationError(
                Qwen35ContextMarkdownTokenEstimatorInitializationReason.INVALID_ARTIFACT_PATH
            )

        try:
            artifact_stat = tokenizer_json_path.stat()
            if not stat.S_ISREG(artifact_stat.st_mode):
                raise Qwen35ContextMarkdownTokenEstimatorInitializationError(
                    Qwen35ContextMarkdownTokenEstimatorInitializationReason.ARTIFACT_UNAVAILABLE
                )
            artifact_bytes = tokenizer_json_path.read_bytes()
        except Qwen35ContextMarkdownTokenEstimatorInitializationError:
            raise
        except OSError as exc:
            raise Qwen35ContextMarkdownTokenEstimatorInitializationError(
                Qwen35ContextMarkdownTokenEstimatorInitializationReason.ARTIFACT_UNAVAILABLE
            ) from exc

        if hashlib.sha256(artifact_bytes).hexdigest() != _QWEN35_27B_TOKENIZER_SHA256:
            raise Qwen35ContextMarkdownTokenEstimatorInitializationError(
                Qwen35ContextMarkdownTokenEstimatorInitializationReason.ARTIFACT_DIGEST_MISMATCH
            )

        try:
            tokenizer = Tokenizer.from_buffer(artifact_bytes)
            tokenizer.no_truncation()
            tokenizer.no_padding()
        except Exception as exc:
            raise Qwen35ContextMarkdownTokenEstimatorInitializationError(
                Qwen35ContextMarkdownTokenEstimatorInitializationReason.ARTIFACT_INVALID
            ) from exc

        self._tokenizer = tokenizer

    @property
    def identity(self) -> ContextMarkdownTokenEstimatorIdentity:
        return QWEN35_27B_CONTEXT_MARKDOWN_TOKEN_ESTIMATOR_V1

    def estimate(
        self,
        request: ContextMarkdownTokenEstimateRequest,
    ) -> ContextMarkdownTokenEstimate:
        source = request.source_rendered_context
        if _contains_surrogate(source.text):
            raise Qwen35ContextMarkdownTokenEstimationError(
                Qwen35ContextMarkdownTokenEstimationReason.UNSUPPORTED_UNICODE_SCALAR
            )

        try:
            encoding = self._tokenizer.encode(source.text, add_special_tokens=False)
        except Exception as exc:
            raise Qwen35ContextMarkdownTokenEstimationError(
                Qwen35ContextMarkdownTokenEstimationReason.TOKENIZER_EXECUTION_FAILED
            ) from exc

        return ContextMarkdownTokenEstimate(
            estimator_identity=QWEN35_27B_CONTEXT_MARKDOWN_TOKEN_ESTIMATOR_V1,
            source_rendered_context=source,
            estimated_tokens=len(encoding.ids),
        )


def _contains_surrogate(text: str) -> bool:
    return any("\ud800" <= character <= "\udfff" for character in text)
