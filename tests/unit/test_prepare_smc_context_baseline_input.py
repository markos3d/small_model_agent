from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from smc.adapters.filesystem.benchmark_suite_json_loader import (
    ExplicitPathBenchmarkSuiteJsonLoader,
)
from smc.adapters.filesystem.repository_context_content import (
    FilesystemRepositoryContextContentReader,
)
from smc.adapters.filesystem.smc_context_baseline_plan_loader import (
    ExplicitPathSmcContextBaselinePlanLoader,
)
from smc.adapters.patterns.yaml_source import YamlPatternSource
from smc.adapters.repository_context_token_estimator import (
    Utf8BytesRepositoryContextTokenEstimator,
)
from smc.application.prepare_benchmark_task import DeterministicBenchmarkTaskPreparer
from smc.application.prepare_smc_context_baseline_input import (
    DeterministicSmcContextBaselineInputPreparer,
)
from smc.application.run_context_json_use_case import DeterministicContextJsonUseCase
from smc.domain.artifact import RepositoryArtifact
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationSuccess
from smc.domain.context_patterns import ProjectStackVersion
from smc.domain.knowledge import KnowledgeItem
from smc.domain.repository import RepositoryDescriptor
from smc.domain.scan import RepositoryScanSnapshot, ScanRecord, ScanStatus
from smc.domain.smc_context_baseline_input_preparation import (
    SmcContextBaselineInputPreparationFailure,
    SmcContextBaselineInputPreparationFailureReason,
    SmcContextBaselineInputPreparationSuccess,
)
from smc.domain.smc_context_baseline_plan import (
    CANONICAL_SMC_CONTEXT_BASELINE_PLAN_V1,
    SmcContextBaselinePlan,
    SmcContextBaselinePlanEntry,
    canonical_smc_context_baseline_plan_json_text,
)
from tests.acceptance.test_context_json_use_case import AcceptanceContextJsonTokenEstimator

FIXTURE_ROOT = Path(__file__).parents[1] / "fixtures"
EXPECTED_ROOT = FIXTURE_ROOT / "expected"
REPOSITORY = FIXTURE_ROOT / "angular_spring_repository"
REVISION = "c" * 40


def _evidence(
    tmp_path: Path,
    baseline: BenchmarkBaselineIdentity = BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
) -> tuple[
    object,
    object,
    RepositoryDescriptor,
    RepositoryScanSnapshot,
    tuple[KnowledgeItem, ...],
    tuple[object, ...],
]:
    suite_value = json.loads(
        (EXPECTED_ROOT / "phase5-benchmark-suite-json-v1.json").read_text(encoding="utf-8")
    )
    for task in suite_value["tasks"]:
        task["repository_version"] = REVISION
    suite_path = tmp_path / "suite.json"
    suite_path.write_text(
        json.dumps(suite_value, ensure_ascii=True, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="",
    )
    loaded = ExplicitPathBenchmarkSuiteJsonLoader().load(suite_path)
    assert isinstance(loaded, BenchmarkSuiteJsonLoadSuccess)
    preparation = DeterministicBenchmarkTaskPreparer().prepare(
        loaded, loaded.decoding_result.suite.tasks[0].task_id, baseline
    )
    assert isinstance(preparation, BenchmarkTaskPreparationSuccess)

    plan = SmcContextBaselinePlan(
        format_identity=CANONICAL_SMC_CONTEXT_BASELINE_PLAN_V1,
        suite_id=loaded.decoding_result.suite.suite_id,
        tasks=tuple(
            SmcContextBaselinePlanEntry(
                task_id=task.task_id,
                repository_version=task.repository_version,
                task_intents=("add_filtering",),
                project_stack_versions=(ProjectStackVersion(stack="angular", version="21"),),
                known_feature_modules=("customer",),
                maximum_included_candidates=5,
                maximum_tokens=10_000,
                model_output_reserve_tokens=1_000,
            )
            for task in loaded.decoding_result.suite.tasks
        ),
    )
    plan_path = tmp_path / "plan.json"
    plan_path.write_text(
        canonical_smc_context_baseline_plan_json_text(plan), encoding="utf-8", newline=""
    )
    plan_load = ExplicitPathSmcContextBaselinePlanLoader().load(plan_path)

    candidate_fixture = json.loads(
        (EXPECTED_ROOT / "phase3-lexical-candidate-generation-v1.json").read_text(encoding="utf-8")
    )
    artifacts = tuple(
        RepositoryArtifact.model_validate(item) for item in candidate_fixture["artifacts"]
    )
    mandatory_fixture = json.loads(
        (EXPECTED_ROOT / "phase4-context-mandatory-rules-section-planning-v1.json").read_text(
            encoding="utf-8"
        )
    )
    knowledge = tuple(
        KnowledgeItem.model_validate(item) for item in mandatory_fixture["knowledge_inventory"]
    )
    timestamp = datetime(2026, 8, 19, tzinfo=UTC)
    snapshot = RepositoryScanSnapshot(
        scan=ScanRecord(
            id="scan-1",
            repository_id="repository-1",
            started_at=timestamp,
            completed_at=timestamp,
            status=ScanStatus.COMPLETED,
            schema_version=1,
        ),
        artifacts=artifacts,
    )
    repository = RepositoryDescriptor(id="repository-1", root=REPOSITORY, commit_sha=REVISION)
    patterns = YamlPatternSource(
        FIXTURE_ROOT / "pattern_repository",
        FIXTURE_ROOT / "pattern_repository/patterns",
    ).load()
    return preparation, plan_load, repository, snapshot, knowledge, patterns


def _preparer() -> DeterministicSmcContextBaselineInputPreparer:
    return DeterministicSmcContextBaselineInputPreparer(
        DeterministicContextJsonUseCase(
            FilesystemRepositoryContextContentReader(REPOSITORY),
            Utf8BytesRepositoryContextTokenEstimator(),
            AcceptanceContextJsonTokenEstimator(),
        )
    )


def test_composes_exact_plan_entry_and_phase4_json(tmp_path: Path) -> None:
    evidence = _evidence(tmp_path)

    result = _preparer().prepare(*evidence)

    assert isinstance(result, SmcContextBaselineInputPreparationSuccess)
    assert result.source_preparation is evidence[0]
    assert result.source_plan_load is evidence[1]
    assert result.source_scan_snapshot is evidence[3]
    assert result.baseline_input is result.source_context_accounting.source_rendered_context.text
    assert json.loads(result.baseline_input)["task"]["text"] == (
        result.source_preparation.selected_task.prompt
    )


def test_rejects_unsupported_baseline_before_plan_and_repository_use(tmp_path: Path) -> None:
    evidence = _evidence(tmp_path, BenchmarkBaselineIdentity.AGENTS_MD)

    result = _preparer().prepare(*evidence)

    assert isinstance(result, SmcContextBaselineInputPreparationFailure)
    assert result.reason is (
        SmcContextBaselineInputPreparationFailureReason.UNSUPPORTED_BASELINE_IDENTITY
    )


def test_rejects_checkout_and_scan_mismatch_before_phase4(tmp_path: Path) -> None:
    preparation, plan_load, repository, snapshot, knowledge, patterns = _evidence(tmp_path)
    wrong_revision = repository.model_copy(update={"commit_sha": "d" * 40})
    result = _preparer().prepare(
        preparation, plan_load, wrong_revision, snapshot, knowledge, patterns
    )
    assert isinstance(result, SmcContextBaselineInputPreparationFailure)
    assert (
        result.reason
        is SmcContextBaselineInputPreparationFailureReason.REPOSITORY_REVISION_MISMATCH
    )

    wrong_scan = snapshot.model_copy(
        update={"scan": snapshot.scan.model_copy(update={"repository_id": "other"})}
    )
    result = _preparer().prepare(
        preparation, plan_load, repository, wrong_scan, knowledge, patterns
    )
    assert isinstance(result, SmcContextBaselineInputPreparationFailure)
    assert result.reason is SmcContextBaselineInputPreparationFailureReason.REPOSITORY_SCAN_MISMATCH
