from __future__ import annotations

import json
from pathlib import Path

from smc.adapters.filesystem.benchmark_suite_json_loader import (
    ExplicitPathBenchmarkSuiteJsonLoader,
)
from smc.application.prepare_benchmark_task import DeterministicBenchmarkTaskPreparer
from smc.application.prepare_smc_context_baseline_input import (
    DeterministicSmcContextBaselineInputPreparer,
)
from smc.application.produce_context_json import (
    DeterministicContextJsonProductionCoordinator,
    ProduceContextJsonRequest,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationSuccess
from smc.domain.context_json_accounting import ContextJsonTokenAccounting
from smc.domain.context_json_budget_response import ContextJsonBudgetExceededFailure
from smc.domain.smc_context_baseline_input_preparation import (
    SmcContextBaselineInputPreparationFailure,
    SmcContextBaselineInputPreparationFailureReason,
    SmcContextBaselineInputPreparationSuccess,
)
from tests.unit.test_account_context_json_tokens import TestJsonEstimator
from tests.unit.test_render_context_markdown import _aggregate

FIXTURE = Path(__file__).parents[1] / "fixtures/expected/phase5-benchmark-suite-json-v1.json"
PROMPT = "Prepare the exact SMC context."
REVISION = "c" * 40


def _preparation(
    tmp_path: Path,
    baseline: BenchmarkBaselineIdentity = BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
) -> BenchmarkTaskPreparationSuccess:
    value = json.loads(FIXTURE.read_text(encoding="utf-8"))
    value["tasks"][0]["prompt"] = PROMPT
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


def _context(task_text: str = PROMPT, tokens: int = 50) -> object:
    return DeterministicContextJsonProductionCoordinator(TestJsonEstimator(tokens)).produce(
        ProduceContextJsonRequest(
            context_sections_result=_aggregate(
                task_text=task_text,
                maximum_context_tokens=100,
            )
        )
    )


def test_preserves_exact_within_budget_json_and_source_objects(tmp_path: Path) -> None:
    preparation = _preparation(tmp_path)
    context = _context()
    assert isinstance(context, ContextJsonTokenAccounting)

    result = DeterministicSmcContextBaselineInputPreparer().prepare(preparation, context, REVISION)

    assert isinstance(result, SmcContextBaselineInputPreparationSuccess)
    assert result.source_preparation is preparation
    assert result.source_context_accounting is context
    assert result.baseline_input is context.source_rendered_context.text
    assert result.baseline_input.startswith('{"task":')


def test_rejects_other_baseline_revision_and_task_mismatch(tmp_path: Path) -> None:
    preparer = DeterministicSmcContextBaselineInputPreparer()
    context = _context()
    assert isinstance(context, ContextJsonTokenAccounting)

    unsupported = preparer.prepare(
        _preparation(tmp_path, BenchmarkBaselineIdentity.AGENTS_MD), context, REVISION
    )
    assert isinstance(unsupported, SmcContextBaselineInputPreparationFailure)
    assert unsupported.reason is (
        SmcContextBaselineInputPreparationFailureReason.UNSUPPORTED_BASELINE_IDENTITY
    )

    revision = preparer.prepare(_preparation(tmp_path), context, "d" * 40)
    assert isinstance(revision, SmcContextBaselineInputPreparationFailure)
    assert revision.reason is (
        SmcContextBaselineInputPreparationFailureReason.REPOSITORY_REVISION_MISMATCH
    )

    task = preparer.prepare(_preparation(tmp_path), _context("Different task"), REVISION)
    assert isinstance(task, SmcContextBaselineInputPreparationFailure)
    assert task.reason is SmcContextBaselineInputPreparationFailureReason.TASK_CONTEXT_MISMATCH


def test_phase4_failure_passes_through_unchanged(tmp_path: Path) -> None:
    context_failure = _context(tokens=101)
    assert isinstance(context_failure, ContextJsonBudgetExceededFailure)

    result = DeterministicSmcContextBaselineInputPreparer().prepare(
        _preparation(tmp_path), context_failure, REVISION
    )

    assert result is context_failure
