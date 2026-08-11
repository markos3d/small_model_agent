from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from tokenizers import Tokenizer
from tokenizers.models import WordLevel
from tokenizers.pre_tokenizers import Whitespace

import smc.adapters.qwen35_context_json_token_estimator as adapter_module
from smc.adapters.qwen35_context_json_token_estimator import (
    QWEN35_27B_CONTEXT_JSON_TOKEN_ESTIMATOR_V1,
    Qwen35ContextJsonTokenEstimator,
)
from smc.application.produce_context_json import (
    DeterministicContextJsonProductionCoordinator,
    ProduceContextJsonRequest,
)
from smc.domain.context_json_accounting import ContextJsonTokenAccounting
from tests.unit.test_render_context_markdown import _aggregate


def _write_tokenizer(path: Path) -> bytes:
    tokenizer = Tokenizer(WordLevel(vocab={"[UNK]": 0}, unk_token="[UNK]"))
    tokenizer.pre_tokenizer = Whitespace()
    artifact_bytes = tokenizer.to_str().encode("utf-8")
    path.write_bytes(artifact_bytes)
    return artifact_bytes


def test_qwen_json_production_runs_all_completed_json_stages_end_to_end(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    artifact_path = tmp_path / "tokenizer.json"
    artifact_bytes = _write_tokenizer(artifact_path)
    monkeypatch.setattr(
        adapter_module,
        "_QWEN35_27B_TOKENIZER_SHA256",
        hashlib.sha256(artifact_bytes).hexdigest(),
    )
    aggregate = _aggregate(maximum_context_tokens=10_000)
    estimator = Qwen35ContextJsonTokenEstimator(artifact_path)

    result = DeterministicContextJsonProductionCoordinator(estimator).produce(
        ProduceContextJsonRequest(context_sections_result=aggregate)
    )

    assert isinstance(result, ContextJsonTokenAccounting)
    assert result.source_rendered_context.source_context_sections is aggregate
    assert result.estimator_identity is QWEN35_27B_CONTEXT_JSON_TOKEN_ESTIMATOR_V1
    assert result.estimated_tokens > 1
    assert result.source_rendered_context.text.startswith('{"task":')
    assert result.source_rendered_context.text.endswith("\n")
