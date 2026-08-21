import hashlib
from pathlib import Path

import pytest

import smc.adapters.qwen35_context_json_token_estimator as tokenizer_adapter
import smc.bootstrap as bootstrap
from smc.adapters.configuration.yaml_loader import YamlConfigLoader
from smc.adapters.persistence.sqlite_artifact_index import SQLiteArtifactIndex
from smc.bootstrap import build_contextual_benchmark_run, build_initialize_project
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_trace_storage import ContextualTraceSetStored
from smc.domain.repository import RepositoryDescriptor
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
)
from tests.integration.test_qwen35_context_json_token_estimator import (
    _write_tokenizer_with_count_changing_modes,
)
from tests.unit.test_manual_file_selection import (
    REVISION as MANUAL_REVISION,
)
from tests.unit.test_manual_file_selection import _manifest_load, _suite_and_preparation
from tests.unit.test_openai_compatible_user_prompt_only_runner import (
    RecordingTransport,
    _completion_document,
    _response,
)
from tests.unit.test_prepare_smc_context_baseline_input import (
    REPOSITORY as SMC_REPOSITORY_ROOT,
)
from tests.unit.test_prepare_smc_context_baseline_input import _evidence as smc_evidence


def _initialize(tmp_path: Path) -> None:
    initializer = build_initialize_project()
    initializer.execute(tmp_path)


def _transport() -> RecordingTransport:
    return RecordingTransport(_response(_completion_document()))


def test_manual_bootstrap_binds_manifest_checkout_files_runner_and_storage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _initialize(tmp_path)
    loaded, _ = _suite_and_preparation(tmp_path)
    manifest = _manifest_load(tmp_path)
    (tmp_path / "src").mkdir()
    (tmp_path / "src/A.java").write_text("class A {}\n", encoding="utf-8")
    (tmp_path / "src/B.ts").write_text("export const b = 1;\n", encoding="utf-8")
    monkeypatch.setattr(
        bootstrap.GitRepositoryMetadata,
        "describe",
        lambda _self, root: RepositoryDescriptor(
            id="repository-1", root=root, commit_sha=MANUAL_REVISION
        ),
    )
    transport = _transport()

    coordinator = build_contextual_benchmark_run(
        tmp_path,
        BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES,
        manifest_path=manifest.source_path,
        transport=transport,
    )
    result = coordinator.execute(
        "manual-bootstrap-run",
        loaded,
        BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES,
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )

    assert isinstance(result, ContextualTraceSetStored)
    assert result.source_trace_set.baseline_identity is (
        BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES
    )
    assert len(transport.calls) == len(result.source_trace_set.traces)


def test_smc_bootstrap_binds_plan_scan_inventories_tokenizer_runner_and_storage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _initialize(tmp_path)
    preparation, plan_load, repository, snapshot, knowledge, patterns = smc_evidence(tmp_path)
    loaded = preparation.source_load_result
    tokenizer = tmp_path / "tokenizer.json"
    tokenizer_bytes = _write_tokenizer_with_count_changing_modes(tokenizer)
    monkeypatch.setattr(
        tokenizer_adapter,
        "_QWEN35_27B_TOKENIZER_SHA256",
        hashlib.sha256(tokenizer_bytes).hexdigest(),
    )
    original_config = YamlConfigLoader().load(tmp_path / ".smc/config.yaml")
    configured = original_config.model_copy(
        update={"project": original_config.project.model_copy(update={"root": SMC_REPOSITORY_ROOT})}
    )
    monkeypatch.setattr(bootstrap.YamlConfigLoader, "load", lambda _self, _path: configured)
    monkeypatch.setattr(
        bootstrap.GitRepositoryMetadata, "describe", lambda _self, _root: repository
    )
    monkeypatch.setattr(
        SQLiteArtifactIndex,
        "load_latest_completed_scan",
        lambda _self, _repository_id: snapshot,
    )
    monkeypatch.setattr(bootstrap.MarkdownKnowledgeSource, "load", lambda _self: knowledge)
    monkeypatch.setattr(bootstrap.YamlPatternSource, "load", lambda _self: patterns)
    transport = _transport()

    coordinator = build_contextual_benchmark_run(
        tmp_path,
        BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
        plan_path=plan_load.source_path,
        tokenizer_path=tokenizer,
        transport=transport,
    )
    result = coordinator.execute(
        "smc-bootstrap-run",
        loaded,
        BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )

    assert isinstance(result, ContextualTraceSetStored)
    assert result.source_trace_set.baseline_identity is (
        BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET
    )
    assert len(transport.calls) == len(result.source_trace_set.traces)
