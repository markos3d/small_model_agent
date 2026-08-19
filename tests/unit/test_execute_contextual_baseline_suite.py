from __future__ import annotations

import json
from pathlib import Path

import pytest

from smc.adapters.filesystem.benchmark_suite_json_loader import (
    ExplicitPathBenchmarkSuiteJsonLoader,
)
from smc.adapters.runners.openai_compatible_contextual_baseline_runner import (
    OpenAiCompatibleContextualBaselineRunner,
)
from smc.adapters.runners.openai_compatible_user_prompt_only_runner import (
    _failed_attempt_evidence,
)
from smc.application.execute_contextual_baseline_suite import (
    ContextualBaselineSuiteExecutionCoordinator,
)
from smc.application.prepare_agents_md_baseline_input import (
    DeterministicAgentsMdBaselineInputPreparer,
)
from smc.application.prepare_contextual_baseline_run_specification import (
    ContextualBaselineInputPreparationResult,
)
from smc.domain.agents_md_baseline_input_preparation import (
    AgentsMdBaselineInputPreparationFailure,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingFailure
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationSuccess
from smc.domain.contextual_baseline_run_specification import (
    ContextualBaselineRunSpecificationSuccess,
)
from smc.domain.contextual_baseline_runtime_observation_set import (
    ContextualBaselineRuntimeObservationSet,
)
from smc.domain.contextual_baseline_suite_execution import (
    ContextualBaselineSuiteExecutionFailure,
    ContextualBaselineSuiteExecutionFailureReason,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
)
from tests.unit.test_openai_compatible_user_prompt_only_runner import (
    RecordingTransport,
    _completion_document,
    _configuration,
    _response,
)
from tests.unit.test_prepare_agents_md_baseline_input import _content, _Source

FIXTURE = Path(__file__).parents[1] / "fixtures/expected/phase5-benchmark-suite-json-v1.json"
REVISION = "9" * 40


def _load(tmp_path: Path) -> BenchmarkSuiteJsonLoadSuccess:
    value = json.loads(FIXTURE.read_text(encoding="utf-8"))
    for task in value["tasks"]:
        task["repository_version"] = REVISION
    path = tmp_path / "suite.json"
    path.write_text(
        json.dumps(value, ensure_ascii=True, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="",
    )
    result = ExplicitPathBenchmarkSuiteJsonLoader().load(path)
    assert isinstance(result, BenchmarkSuiteJsonLoadSuccess)
    return result


class _AgentsInputPreparer:
    def __init__(self, *, missing: bool = False) -> None:
        self.missing = missing
        self.calls: list[str] = []

    def prepare(
        self, task_preparation: BenchmarkTaskPreparationSuccess
    ) -> ContextualBaselineInputPreparationResult:
        self.calls.append(task_preparation.selected_task.task_id)
        source = _Source(_content())
        if self.missing:
            from smc.application.ports.agents_md_source import AgentsMdSourceFailure
            from smc.domain.agents_md_baseline_input_preparation import (
                CANONICAL_AGENTS_MD_MAX_SIZE_BYTES,
                CANONICAL_AGENTS_MD_PATH,
                AgentsMdBaselineInputPreparationFailureReason,
            )

            source = _Source(
                AgentsMdSourceFailure(
                    reason=AgentsMdBaselineInputPreparationFailureReason.MISSING_INPUT,
                    logical_path=CANONICAL_AGENTS_MD_PATH,
                    maximum_size_bytes=CANONICAL_AGENTS_MD_MAX_SIZE_BYTES,
                )
            )
        return DeterministicAgentsMdBaselineInputPreparer(source).prepare(
            task_preparation, REVISION
        )


class _MissingEvidenceRunner:
    def __init__(self, delegate: OpenAiCompatibleContextualBaselineRunner) -> None:
        self.delegate = delegate

    def invoke(self, specification: ContextualBaselineRunSpecificationSuccess):
        return self.delegate.invoke(specification)

    def take_invocation_evidence(self):
        raise ValueError("missing")


class _IncompatibleEvidenceRunner(_MissingEvidenceRunner):
    def take_invocation_evidence(self):
        return _failed_attempt_evidence()


def _runner(
    transport: RecordingTransport | None = None,
) -> OpenAiCompatibleContextualBaselineRunner:
    return OpenAiCompatibleContextualBaselineRunner(
        _configuration(), transport or RecordingTransport(_response(_completion_document()))
    )


def test_executes_every_task_sequentially_and_returns_complete_observations(
    tmp_path: Path,
) -> None:
    transport = RecordingTransport(_response(_completion_document()))
    preparer = _AgentsInputPreparer()

    result = ContextualBaselineSuiteExecutionCoordinator(preparer, _runner(transport)).execute(
        _load(tmp_path),
        BenchmarkBaselineIdentity.AGENTS_MD,
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )

    assert isinstance(result, ContextualBaselineRuntimeObservationSet)
    task_ids = tuple(task.task_id for task in result.source_attempt_set.source_suite.tasks)
    assert preparer.calls == list(task_ids)
    assert len(transport.calls) == len(task_ids)
    assert tuple(item.source_attempt.task_id for item in result.observations) == task_ids


def test_input_failure_passes_through_before_any_invocation(tmp_path: Path) -> None:
    transport = RecordingTransport(_response(_completion_document()))
    result = ContextualBaselineSuiteExecutionCoordinator(
        _AgentsInputPreparer(missing=True), _runner(transport)
    ).execute(
        _load(tmp_path),
        BenchmarkBaselineIdentity.AGENTS_MD,
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )
    assert isinstance(result, AgentsMdBaselineInputPreparationFailure)
    assert transport.calls == []


@pytest.mark.parametrize(
    ("wrapper", "reason"),
    (
        (
            _MissingEvidenceRunner,
            ContextualBaselineSuiteExecutionFailureReason.MISSING_INVOCATION_EVIDENCE,
        ),
        (
            _IncompatibleEvidenceRunner,
            ContextualBaselineSuiteExecutionFailureReason.INCOMPATIBLE_INVOCATION_EVIDENCE,
        ),
    ),
)
def test_closes_missing_or_incompatible_taken_evidence(
    tmp_path: Path,
    wrapper: type[_MissingEvidenceRunner],
    reason: ContextualBaselineSuiteExecutionFailureReason,
) -> None:
    result = ContextualBaselineSuiteExecutionCoordinator(
        _AgentsInputPreparer(), wrapper(_runner())
    ).execute(
        _load(tmp_path),
        BenchmarkBaselineIdentity.AGENTS_MD,
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )
    assert isinstance(result, ContextualBaselineSuiteExecutionFailure)
    assert result.reason is reason


def test_decoder_failure_passes_through_and_user_prompt_only_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "suite.json"
    path.write_bytes(FIXTURE.read_bytes().removesuffix(b"\n"))
    loaded = ExplicitPathBenchmarkSuiteJsonLoader().load(path)
    assert isinstance(loaded, BenchmarkSuiteJsonLoadSuccess)
    coordinator = ContextualBaselineSuiteExecutionCoordinator(_AgentsInputPreparer(), _runner())
    result = coordinator.execute(
        loaded,
        BenchmarkBaselineIdentity.AGENTS_MD,
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )
    assert isinstance(result, BenchmarkSuiteJsonDecodingFailure)
    with pytest.raises(ValueError, match="baseline B, C, or D"):
        coordinator.execute(
            _load(tmp_path),
            BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
            QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
        )
