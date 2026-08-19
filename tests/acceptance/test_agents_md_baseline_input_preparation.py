from __future__ import annotations

import json
from pathlib import Path

from smc.adapters.filesystem.agents_md_source import FilesystemAgentsMdSource
from smc.adapters.filesystem.benchmark_suite_json_loader import (
    ExplicitPathBenchmarkSuiteJsonLoader,
)
from smc.application.prepare_agents_md_baseline_input import (
    DeterministicAgentsMdBaselineInputPreparer,
)
from smc.application.prepare_benchmark_task import DeterministicBenchmarkTaskPreparer
from smc.domain.agents_md_baseline_input_preparation import (
    AgentsMdBaselineInputPreparationSuccess,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationSuccess

REVISION = "1" * 40
FIXTURE = Path(__file__).parents[1] / "fixtures/expected/phase5-benchmark-suite-json-v1.json"


def test_root_agents_md_is_exact_pinned_baseline_evidence(tmp_path: Path) -> None:
    repository = tmp_path / "repository"
    repository.mkdir()
    instructions = "Use the project architecture.\n"
    (repository / "AGENTS.md").write_text(instructions, encoding="utf-8", newline="")
    suite_value = json.loads(FIXTURE.read_text(encoding="utf-8"))
    suite_value["tasks"][0]["repository_version"] = REVISION
    suite_path = tmp_path / "suite.json"
    suite_path.write_text(
        json.dumps(suite_value, ensure_ascii=True, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="",
    )
    loaded = ExplicitPathBenchmarkSuiteJsonLoader().load(suite_path)
    assert isinstance(loaded, BenchmarkSuiteJsonLoadSuccess)
    preparation = DeterministicBenchmarkTaskPreparer().prepare(
        loaded, "customer-filtering", BenchmarkBaselineIdentity.AGENTS_MD
    )
    assert isinstance(preparation, BenchmarkTaskPreparationSuccess)

    result = DeterministicAgentsMdBaselineInputPreparer(
        FilesystemAgentsMdSource(repository)
    ).prepare(preparation, REVISION)

    assert isinstance(result, AgentsMdBaselineInputPreparationSuccess)
    assert result.source_preparation is preparation
    assert result.baseline_input == instructions
    assert result.document_bytes == instructions.encode()
    assert result.model_dump().keys() == {
        "format_identity",
        "outcome",
        "source_preparation",
        "repository_revision",
        "logical_path",
        "maximum_size_bytes",
        "document_bytes",
        "baseline_input",
    }
