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
from smc.domain.smc_context_baseline_input_preparation import (
    SmcContextBaselineInputPreparationSuccess,
)
from tests.unit.test_account_context_json_tokens import TestJsonEstimator
from tests.unit.test_render_context_markdown import _aggregate

FIXTURE = Path(__file__).parents[1] / "fixtures/expected/phase5-benchmark-suite-json-v1.json"
REVISION = "4" * 40


def test_exact_phase4_json_becomes_pinned_smc_baseline_input(tmp_path: Path) -> None:
    suite = json.loads(FIXTURE.read_text(encoding="utf-8"))
    task = suite["tasks"][0]
    task["repository_version"] = REVISION
    suite_path = tmp_path / "suite.json"
    suite_path.write_text(
        json.dumps(suite, ensure_ascii=True, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="",
    )
    loaded = ExplicitPathBenchmarkSuiteJsonLoader().load(suite_path)
    assert isinstance(loaded, BenchmarkSuiteJsonLoadSuccess)
    preparation = DeterministicBenchmarkTaskPreparer().prepare(
        loaded, "customer-filtering", BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET
    )
    assert isinstance(preparation, BenchmarkTaskPreparationSuccess)
    context = DeterministicContextJsonProductionCoordinator(TestJsonEstimator(50)).produce(
        ProduceContextJsonRequest(
            context_sections_result=_aggregate(task_text=task["prompt"], maximum_context_tokens=100)
        )
    )
    assert isinstance(context, ContextJsonTokenAccounting)

    result = DeterministicSmcContextBaselineInputPreparer().prepare(preparation, context, REVISION)

    assert isinstance(result, SmcContextBaselineInputPreparationSuccess)
    assert result.source_context_accounting is context
    assert result.baseline_input == context.source_rendered_context.text
    assert json.loads(result.baseline_input)["task"]["text"] == task["prompt"]
