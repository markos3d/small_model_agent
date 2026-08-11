from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import pytest

import smc.adapters.qwen35_context_json_token_estimator as adapter_module
from smc.adapters.qwen35_context_json_token_estimator import (
    QWEN35_27B_CONTEXT_JSON_TOKEN_ESTIMATOR_V1,
    Qwen35ContextJsonTokenEstimationError,
    Qwen35ContextJsonTokenEstimationReason,
    Qwen35ContextJsonTokenEstimator,
    Qwen35ContextJsonTokenEstimatorInitializationError,
    Qwen35ContextJsonTokenEstimatorInitializationReason,
)
from smc.application.ports.context_json_token_estimator import (
    ContextJsonTokenEstimateRequest,
    ContextJsonTokenEstimatorPort,
)
from smc.domain.context_json import RenderedContextJson
from tests.unit.test_render_context_json import _aggregate, _render


class _Encoding:
    def __init__(self, ids: list[int]) -> None:
        self.ids = ids


class _FakeTokenizer:
    constructed_from: list[bytes] = []
    instances: list[_FakeTokenizer] = []
    construction_error: Exception | None = None

    def __init__(self) -> None:
        self.no_truncation_calls = 0
        self.no_padding_calls = 0
        self.encode_calls: list[tuple[str, bool]] = []
        self.encode_error: Exception | None = None
        self.__class__.instances.append(self)

    @classmethod
    def from_buffer(cls, artifact_bytes: bytes) -> _FakeTokenizer:
        cls.constructed_from.append(artifact_bytes)
        if cls.construction_error is not None:
            raise cls.construction_error
        return cls()

    def no_truncation(self) -> None:
        self.no_truncation_calls += 1

    def no_padding(self) -> None:
        self.no_padding_calls += 1

    def encode(self, text: str, *, add_special_tokens: bool) -> _Encoding:
        self.encode_calls.append((text, add_special_tokens))
        if self.encode_error is not None:
            raise self.encode_error
        return _Encoding([21, 22, 23, 24])


@pytest.fixture(autouse=True)
def _reset_fake_tokenizer() -> None:
    _FakeTokenizer.constructed_from = []
    _FakeTokenizer.instances = []
    _FakeTokenizer.construction_error = None


def _configured_adapter(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    artifact_bytes: bytes = b'{"verified":"tokenizer"}',
) -> Qwen35ContextJsonTokenEstimator:
    artifact_path = tmp_path / "tokenizer.json"
    artifact_path.write_bytes(artifact_bytes)
    monkeypatch.setattr(adapter_module, "Tokenizer", _FakeTokenizer)
    monkeypatch.setattr(
        adapter_module,
        "_QWEN35_27B_TOKENIZER_SHA256",
        hashlib.sha256(artifact_bytes).hexdigest(),
    )
    return Qwen35ContextJsonTokenEstimator(artifact_path)


def test_identity_is_independent_json_qwen35_contract() -> None:
    assert QWEN35_27B_CONTEXT_JSON_TOKEN_ESTIMATOR_V1.name == ("qwen35_27b_context_json_tokenizer")
    assert QWEN35_27B_CONTEXT_JSON_TOKEN_ESTIMATOR_V1.version == 1
    assert adapter_module._QWEN35_27B_TOKENIZER_SHA256 == (
        "5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42"
    )


def test_initialization_uses_verified_bytes_once_and_disables_count_changing_modes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    artifact_bytes = b"exact artifact bytes"
    read_calls = 0
    original_read_bytes = Path.read_bytes

    def counting_read_bytes(path: Path) -> bytes:
        nonlocal read_calls
        read_calls += 1
        return original_read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", counting_read_bytes)
    adapter = _configured_adapter(tmp_path, monkeypatch, artifact_bytes)

    assert isinstance(adapter, Qwen35ContextJsonTokenEstimator)
    assert read_calls == 1
    assert _FakeTokenizer.constructed_from == [artifact_bytes]
    assert len(_FakeTokenizer.instances) == 1
    assert _FakeTokenizer.instances[0].no_truncation_calls == 1
    assert _FakeTokenizer.instances[0].no_padding_calls == 1


@pytest.mark.parametrize("configured_path", (Path("tokenizer.json"), "tokenizer.json"))
def test_initialization_rejects_non_absolute_path_or_non_path(configured_path: Any) -> None:
    with pytest.raises(Qwen35ContextJsonTokenEstimatorInitializationError) as captured:
        Qwen35ContextJsonTokenEstimator(configured_path)

    assert captured.value.reason is (
        Qwen35ContextJsonTokenEstimatorInitializationReason.INVALID_ARTIFACT_PATH
    )


def test_initialization_reports_unavailable_for_missing_or_non_regular_artifact(
    tmp_path: Path,
) -> None:
    for configured_path in (tmp_path / "missing.json", tmp_path):
        with pytest.raises(Qwen35ContextJsonTokenEstimatorInitializationError) as captured:
            Qwen35ContextJsonTokenEstimator(configured_path)

        assert captured.value.reason is (
            Qwen35ContextJsonTokenEstimatorInitializationReason.ARTIFACT_UNAVAILABLE
        )


def test_initialization_rejects_changed_artifact(tmp_path: Path) -> None:
    artifact_path = tmp_path / "tokenizer.json"
    artifact_path.write_bytes(b"changed")

    with pytest.raises(Qwen35ContextJsonTokenEstimatorInitializationError) as captured:
        Qwen35ContextJsonTokenEstimator(artifact_path)

    assert captured.value.reason is (
        Qwen35ContextJsonTokenEstimatorInitializationReason.ARTIFACT_DIGEST_MISMATCH
    )
    assert captured.value.__cause__ is None


def test_initialization_chains_invalid_verified_artifact(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    artifact_bytes = b"invalid tokenizer"
    artifact_path = tmp_path / "tokenizer.json"
    artifact_path.write_bytes(artifact_bytes)
    failure = ValueError("invalid tokenizer JSON")
    _FakeTokenizer.construction_error = failure
    monkeypatch.setattr(adapter_module, "Tokenizer", _FakeTokenizer)
    monkeypatch.setattr(
        adapter_module,
        "_QWEN35_27B_TOKENIZER_SHA256",
        hashlib.sha256(artifact_bytes).hexdigest(),
    )

    with pytest.raises(Qwen35ContextJsonTokenEstimatorInitializationError) as captured:
        Qwen35ContextJsonTokenEstimator(artifact_path)

    assert captured.value.reason is (
        Qwen35ContextJsonTokenEstimatorInitializationReason.ARTIFACT_INVALID
    )
    assert captured.value.__cause__ is failure


def test_estimate_encodes_complete_exact_json_once_and_preserves_source_identity(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = _configured_adapter(tmp_path, monkeypatch)
    rendered = _render(_aggregate())

    result = adapter.estimate(ContextJsonTokenEstimateRequest(source_rendered_context=rendered))

    assert result.estimator_identity is QWEN35_27B_CONTEXT_JSON_TOKEN_ESTIMATOR_V1
    assert result.source_rendered_context is rendered
    assert result.estimated_tokens == 4
    assert _FakeTokenizer.instances[0].encode_calls == [(rendered.text, False)]
    assert rendered.text.endswith("\n")


def test_adapter_retains_one_tokenizer_without_memoizing_results(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = _configured_adapter(tmp_path, monkeypatch)
    rendered = _render(_aggregate())
    request = ContextJsonTokenEstimateRequest(source_rendered_context=rendered)

    first = adapter.estimate(request)
    second = adapter.estimate(request)

    assert first is not second
    assert len(_FakeTokenizer.instances) == 1
    assert _FakeTokenizer.instances[0].encode_calls == [
        (rendered.text, False),
        (rendered.text, False),
    ]


def test_unpaired_surrogate_in_exact_rendered_text_fails_without_tokenizer_call(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = _configured_adapter(tmp_path, monkeypatch)
    rendered = _render(_aggregate())
    invalid_rendered = RenderedContextJson.model_construct(
        source_context_sections=rendered.source_context_sections,
        renderer_identity=rendered.renderer_identity,
        media_type=rendered.media_type,
        text='{"value":"before\ud800after"}\n',
    )

    with pytest.raises(Qwen35ContextJsonTokenEstimationError) as captured:
        adapter.estimate(ContextJsonTokenEstimateRequest(source_rendered_context=invalid_rendered))

    assert captured.value.reason is (
        Qwen35ContextJsonTokenEstimationReason.UNSUPPORTED_UNICODE_SCALAR
    )
    assert captured.value.__cause__ is None
    assert _FakeTokenizer.instances[0].encode_calls == []


def test_tokenizer_execution_failure_is_chained_without_retry(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter = _configured_adapter(tmp_path, monkeypatch)
    failure = RuntimeError("tokenizer failed")
    _FakeTokenizer.instances[0].encode_error = failure
    rendered = _render(_aggregate())

    with pytest.raises(Qwen35ContextJsonTokenEstimationError) as captured:
        adapter.estimate(ContextJsonTokenEstimateRequest(source_rendered_context=rendered))

    assert captured.value.reason is (
        Qwen35ContextJsonTokenEstimationReason.TOKENIZER_EXECUTION_FAILED
    )
    assert captured.value.__cause__ is failure
    assert _FakeTokenizer.instances[0].encode_calls == [(rendered.text, False)]


def test_adapter_directly_satisfies_json_application_port(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    adapter: ContextJsonTokenEstimatorPort = _configured_adapter(tmp_path, monkeypatch)

    assert adapter.identity is QWEN35_27B_CONTEXT_JSON_TOKEN_ESTIMATOR_V1
