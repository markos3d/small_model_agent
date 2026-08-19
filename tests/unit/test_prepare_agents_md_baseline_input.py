from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from smc.adapters.filesystem.benchmark_suite_json_loader import (
    ExplicitPathBenchmarkSuiteJsonLoader,
)
from smc.application.ports.agents_md_source import (
    AgentsMdSourceContent,
    AgentsMdSourceFailure,
)
from smc.application.prepare_agents_md_baseline_input import (
    DeterministicAgentsMdBaselineInputPreparer,
)
from smc.application.prepare_benchmark_task import DeterministicBenchmarkTaskPreparer
from smc.domain.agents_md_baseline_input_preparation import (
    CANONICAL_AGENTS_MD_BASELINE_INPUT_PREPARATION_V1,
    CANONICAL_AGENTS_MD_MAX_SIZE_BYTES,
    CANONICAL_AGENTS_MD_PATH,
    AgentsMdBaselineInputPreparationFailure,
    AgentsMdBaselineInputPreparationFailureReason,
    AgentsMdBaselineInputPreparationSuccess,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationSuccess

REVISION = "a" * 40
FIXTURE = Path(__file__).parents[1] / "fixtures/expected/phase5-benchmark-suite-json-v1.json"


class _Source:
    def __init__(self, result: AgentsMdSourceContent | AgentsMdSourceFailure) -> None:
        self.result = result
        self.calls = 0

    def read(self) -> AgentsMdSourceContent | AgentsMdSourceFailure:
        self.calls += 1
        return self.result


def _preparation(
    tmp_path: Path,
    baseline: BenchmarkBaselineIdentity,
) -> BenchmarkTaskPreparationSuccess:
    value = json.loads(FIXTURE.read_text(encoding="utf-8"))
    value["tasks"][0]["repository_version"] = REVISION
    path = tmp_path / "suite.json"
    path.write_text(
        json.dumps(value, ensure_ascii=True, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="",
    )
    loaded = ExplicitPathBenchmarkSuiteJsonLoader().load(path)
    assert isinstance(loaded, BenchmarkSuiteJsonLoadSuccess)
    result = DeterministicBenchmarkTaskPreparer().prepare(loaded, "customer-filtering", baseline)
    assert isinstance(result, BenchmarkTaskPreparationSuccess)
    return result


def _content(text: str = "Follow repository rules.\n") -> AgentsMdSourceContent:
    return AgentsMdSourceContent(
        logical_path=CANONICAL_AGENTS_MD_PATH,
        maximum_size_bytes=CANONICAL_AGENTS_MD_MAX_SIZE_BYTES,
        document_bytes=text.encode(),
        text=text,
    )


def test_prepares_exact_agents_md_input_and_preserves_task_source(tmp_path: Path) -> None:
    preparation = _preparation(tmp_path, BenchmarkBaselineIdentity.AGENTS_MD)
    source = _Source(_content())

    result = DeterministicAgentsMdBaselineInputPreparer(source).prepare(preparation, REVISION)

    assert isinstance(result, AgentsMdBaselineInputPreparationSuccess)
    assert result.format_identity is CANONICAL_AGENTS_MD_BASELINE_INPUT_PREPARATION_V1
    assert result.source_preparation is preparation
    assert result.repository_revision == REVISION
    assert result.document_bytes == b"Follow repository rules.\n"
    assert result.baseline_input == "Follow repository rules.\n"
    assert source.calls == 1


def test_rejects_other_baseline_and_revision_before_reading(tmp_path: Path) -> None:
    source = _Source(_content())
    preparer = DeterministicAgentsMdBaselineInputPreparer(source)

    unsupported = preparer.prepare(
        _preparation(tmp_path, BenchmarkBaselineIdentity.USER_PROMPT_ONLY), REVISION
    )
    assert isinstance(unsupported, AgentsMdBaselineInputPreparationFailure)
    assert unsupported.reason is (
        AgentsMdBaselineInputPreparationFailureReason.UNSUPPORTED_BASELINE_IDENTITY
    )

    mismatch = preparer.prepare(
        _preparation(tmp_path, BenchmarkBaselineIdentity.AGENTS_MD), "b" * 40
    )
    assert isinstance(mismatch, AgentsMdBaselineInputPreparationFailure)
    assert mismatch.reason is (
        AgentsMdBaselineInputPreparationFailureReason.REPOSITORY_REVISION_MISMATCH
    )
    assert source.calls == 0


def test_source_failures_are_sanitized_and_inconsistent_evidence_closes(
    tmp_path: Path,
) -> None:
    preparation = _preparation(tmp_path, BenchmarkBaselineIdentity.AGENTS_MD)
    unavailable = _Source(
        AgentsMdSourceFailure(
            reason=AgentsMdBaselineInputPreparationFailureReason.MISSING_INPUT,
            logical_path=CANONICAL_AGENTS_MD_PATH,
            maximum_size_bytes=CANONICAL_AGENTS_MD_MAX_SIZE_BYTES,
        )
    )
    failure = DeterministicAgentsMdBaselineInputPreparer(unavailable).prepare(preparation, REVISION)
    assert isinstance(failure, AgentsMdBaselineInputPreparationFailure)
    assert failure.reason is AgentsMdBaselineInputPreparationFailureReason.MISSING_INPUT
    assert "document_bytes" not in failure.model_dump()
    assert "repository_revision" not in failure.model_dump()

    inconsistent = _Source(replace(_content(), text="rewritten"))
    failure = DeterministicAgentsMdBaselineInputPreparer(inconsistent).prepare(
        preparation, REVISION
    )
    assert isinstance(failure, AgentsMdBaselineInputPreparationFailure)
    assert failure.reason is (
        AgentsMdBaselineInputPreparationFailureReason.INCONSISTENT_SOURCE_EVIDENCE
    )


def test_empty_instructions_fail_closed(tmp_path: Path) -> None:
    result = DeterministicAgentsMdBaselineInputPreparer(_Source(_content(" \n"))).prepare(
        _preparation(tmp_path, BenchmarkBaselineIdentity.AGENTS_MD), REVISION
    )
    assert isinstance(result, AgentsMdBaselineInputPreparationFailure)
    assert result.reason is AgentsMdBaselineInputPreparationFailureReason.EMPTY_INPUT
