import json
import sqlite3
from pathlib import Path

import pytest
from typer.testing import CliRunner

from smc.adapters.persistence.sqlite_contextual_trace_set_document_store import (
    SQLiteContextualTraceSetDocumentStore,
)
from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    SQLiteUserPromptOnlyTraceSetStore,
)
from smc.application.store_contextual_trace_set import (
    ContextualTraceSetStorageCoordinator,
    StoreContextualTraceSetRequest,
)
from smc.application.store_user_prompt_only_trace_set import (
    StoreUserPromptOnlyTraceSetRequest,
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.cli.main import app
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from tests.unit.test_contextual_baseline_trace_set_json import (
    _contextual_trace_set,
)
from tests.unit.test_contextual_baseline_trace_set_json import (
    _trace_set as _agents_trace_set,
)
from tests.unit.test_user_prompt_only_trace_set import _trace_set as _user_trace_set

runner = CliRunner()


def _store_run(root: Path, baseline: BenchmarkBaselineIdentity) -> str:
    initialized = runner.invoke(app, ["init", str(root)])
    assert initialized.exit_code == 0, initialized.stdout
    database = root / ".smc/benchmark-traces.db"
    if baseline is BenchmarkBaselineIdentity.USER_PROMPT_ONLY:
        trace = _user_trace_set()
        result = UserPromptOnlyTraceSetStorageCoordinator(
            SQLiteUserPromptOnlyTraceSetStore(database)
        ).store(StoreUserPromptOnlyTraceSetRequest(trace_set=trace))
        run_id = trace.run_id
    else:
        contextual_trace = (
            _agents_trace_set(root)
            if baseline is BenchmarkBaselineIdentity.AGENTS_MD
            else _contextual_trace_set(root / "fixture", baseline)
        )
        result = ContextualTraceSetStorageCoordinator(
            SQLiteContextualTraceSetDocumentStore(database)
        ).store(StoreContextualTraceSetRequest(trace_set=contextual_trace))
        run_id = contextual_trace.run_id
    assert result.outcome.value == "stored"
    return run_id


def _report(root: Path, baseline: BenchmarkBaselineIdentity, run_id: str, fmt: str = "json"):
    return runner.invoke(
        app,
        [
            "benchmark",
            "report-metrics",
            str(root),
            "--baseline",
            baseline.value,
            "--run-id",
            run_id,
            "--format",
            fmt,
        ],
    )


@pytest.mark.parametrize("baseline", tuple(BenchmarkBaselineIdentity))
def test_reports_all_four_persisted_baselines_without_content_or_writes(
    tmp_path: Path, baseline: BenchmarkBaselineIdentity
) -> None:
    run_id = _store_run(tmp_path, baseline)
    database = tmp_path / ".smc/benchmark-traces.db"
    before = database.read_bytes()
    first = _report(tmp_path, baseline, run_id)
    second = _report(tmp_path, baseline, run_id)
    human = _report(tmp_path, baseline, run_id, "human")

    assert first.exit_code == second.exit_code == human.exit_code == 0, first.stdout
    assert first.stdout == second.stdout
    assert database.read_bytes() == before
    assert str(tmp_path) not in first.stdout
    report = json.loads(first.stdout)["report"]
    assert report["baseline_identity"] == baseline.value
    assert report["run_id"] == run_id
    assert len(report["suite_sha256"]) == 64
    summary = report["summary"]
    assert summary["task_count"] == len(report["tasks"])
    assert summary["succeeded_task_count"] + summary["failed_task_count"] == len(report["tasks"])
    for forbidden in ("output_text", "system_input", "document_bytes", "source_suite", "scorer"):
        assert forbidden not in first.stdout
    if baseline is BenchmarkBaselineIdentity.USER_PROMPT_ONLY:
        assert summary["additional_context_utf8_bytes"] == 0
        assert summary["retrieval"]["selected_file_precision"] == {
            "numerator_count": 0,
            "denominator_count": 0,
        }
        assert summary["retrieval"]["required_artifact_recall"]["denominator_count"] > 0
    elif baseline is BenchmarkBaselineIdentity.AGENTS_MD:
        assert summary["retrieval"] is None
        assert summary["retrieval_unavailable_task_count"] == len(report["tasks"])
        assert all(task["retrieval_unavailable_reason"] for task in report["tasks"])
        assert summary["context_estimated_tokens"]["total"] is None
    elif baseline is BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES:
        assert summary["retrieval"]["selected_file_precision"]["denominator_count"] > 0
        assert summary["context_estimated_tokens"]["total"] is None
    else:
        assert summary["context_estimated_tokens"]["total"] > 0
        assert report["tasks"][0]["context_estimator_identity"] is not None
        assert summary["retrieval_observed_task_count"] == len(report["tasks"])


def test_missing_invalid_and_corrupt_runs_fail_without_leaking_evidence(tmp_path: Path) -> None:
    baseline = BenchmarkBaselineIdentity.USER_PROMPT_ONLY
    run_id = _store_run(tmp_path, baseline)
    for requested, reason in (("absent", "not_found"), ("../secret", "invalid_run_id")):
        result = _report(tmp_path, baseline, requested)
        assert result.exit_code == 15
        assert json.loads(result.stdout)["reason"] == reason
        assert requested not in result.stdout

    database = tmp_path / ".smc/benchmark-traces.db"
    with sqlite3.connect(database) as connection:
        table = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%trace_sets%' "
            "AND name LIKE '%user_prompt_only%'"
        ).fetchone()[0]
        columns = connection.execute(f"PRAGMA table_info({table})").fetchall()
        document_column = next(column[1] for column in columns if column[1] != "run_id")
        connection.execute(
            f"UPDATE {table} SET {document_column} = ?", (b"private-corrupt-content",)
        )
    result = _report(tmp_path, baseline, run_id)
    assert result.exit_code == 15
    assert json.loads(result.stdout)["reason"] == "invalid_stored_evidence"
    assert "private-corrupt-content" not in result.stdout


def test_reporting_does_not_initialize_a_missing_database(tmp_path: Path) -> None:
    _store_run(tmp_path, BenchmarkBaselineIdentity.USER_PROMPT_ONLY)
    config = tmp_path / ".smc/config.yaml"
    config.write_text(
        config.read_text(encoding="utf-8").replace("benchmark-traces.db", "absent-traces.db"),
        encoding="utf-8",
    )
    database = tmp_path / ".smc/absent-traces.db"
    result = _report(tmp_path, BenchmarkBaselineIdentity.USER_PROMPT_ONLY, "absent")
    assert result.exit_code == 15
    assert not database.exists()
    assert json.loads(result.stdout)["reason"] == "missing_benchmark_trace_database"


def test_compares_baselines_with_the_same_run_id_and_exact_suite(tmp_path: Path) -> None:
    from tests.acceptance.test_contextual_human_scoring_commands import _workspace

    run_id, _, _ = _workspace(tmp_path)
    arguments = [
        "benchmark",
        "compare-metrics",
        str(tmp_path),
        "--reference-baseline",
        "user_prompt_only",
        "--reference-run-id",
        run_id,
        "--candidate-baseline",
        "agents_md",
        "--candidate-run-id",
        run_id,
        "--format",
        "json",
    ]
    first = runner.invoke(app, arguments)
    second = runner.invoke(app, arguments)
    assert first.exit_code == second.exit_code == 0, first.stdout
    assert first.stdout == second.stdout
    comparison = json.loads(first.stdout)["comparison"]
    assert comparison["reference"]["run_id"] == comparison["candidate"]["run_id"]
    assert comparison["selected_file_precision"]["unavailable_reason"] == "unavailable_retrieval"
    assert str(tmp_path) not in first.stdout
    assert "output_text" not in first.stdout
    arguments[-1] = "human"
    human = runner.invoke(app, arguments)
    assert human.exit_code == 0, human.stdout
    assert "candidate minus reference" in human.stdout


def test_comparison_failure_does_not_return_partial_report(tmp_path: Path) -> None:
    run_id = _store_run(tmp_path, BenchmarkBaselineIdentity.USER_PROMPT_ONLY)
    result = runner.invoke(
        app,
        [
            "benchmark",
            "compare-metrics",
            str(tmp_path),
            "--reference-baseline",
            "user_prompt_only",
            "--reference-run-id",
            run_id,
            "--candidate-baseline",
            "agents_md",
            "--candidate-run-id",
            "missing",
            "--format",
            "json",
        ],
    )
    assert result.exit_code == 15
    value = json.loads(result.stdout)
    assert value["source_role"] == "candidate"
    assert value["source_reason"] == "not_found"
    assert "comparison" not in value
