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
from smc.application.account_context_json_tokens import (
    AccountContextJsonTokensRequest,
    DeterministicContextJsonTokenAccountant,
)
from smc.domain.context_json_accounting import ContextJsonTokenAccounting
from tests.unit.test_account_context_json_tokens import _accounting_aggregate, _render


def _write_tokenizer_with_count_changing_modes(path: Path) -> bytes:
    tokenizer = Tokenizer(WordLevel(vocab={"[UNK]": 0}, unk_token="[UNK]"))
    tokenizer.pre_tokenizer = Whitespace()
    tokenizer.enable_truncation(max_length=1)
    tokenizer.enable_padding(length=50, pad_id=0, pad_token="[UNK]")
    artifact_bytes = tokenizer.to_str().encode("utf-8")
    path.write_bytes(artifact_bytes)
    return artifact_bytes


def test_qwen_json_adapter_integrates_at_independent_json_accounting_seam(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    artifact_path = tmp_path / "tokenizer.json"
    artifact_bytes = _write_tokenizer_with_count_changing_modes(artifact_path)
    monkeypatch.setattr(
        adapter_module,
        "_QWEN35_27B_TOKENIZER_SHA256",
        hashlib.sha256(artifact_bytes).hexdigest(),
    )
    rendered = _render(_accounting_aggregate(maximum_context_tokens=10_000))
    adapter = Qwen35ContextJsonTokenEstimator(artifact_path)

    result = DeterministicContextJsonTokenAccountant(adapter).account(
        AccountContextJsonTokensRequest(rendering_result=rendered)
    )

    assert isinstance(result, ContextJsonTokenAccounting)
    assert result.source_rendered_context is rendered
    assert result.estimator_identity is QWEN35_27B_CONTEXT_JSON_TOKEN_ESTIMATOR_V1
    assert 1 < result.estimated_tokens != 50
