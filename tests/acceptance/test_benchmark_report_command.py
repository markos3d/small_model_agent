from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from smc.adapters.persistence.sqlite_user_prompt_only_completed_human_scoring_sheet_store import (
    SQLiteUserPromptOnlyCompletedHumanScoringSheetStore,
)
from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    SQLiteUserPromptOnlyTraceSetStore,
)
from smc.application.store_user_prompt_only_completed_human_scoring_sheet import (
    StoreUserPromptOnlyCompletedHumanScoringSheetRequest,
    UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator,
)
from smc.application.store_user_prompt_only_trace_set import (
    StoreUserPromptOnlyTraceSetRequest,
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.cli.main import app
from tests.unit.test_store_user_prompt_only_completed_human_scoring_sheet import (
    _completed_sheet,
)
from tests.unit.test_user_prompt_only_trace_set import _trace_set

runner = CliRunner()


def _workspace_with_completed_sheet(tmp_path: Path) -> None:
    initialized = runner.invoke(app, ["init", str(tmp_path)])
    assert initialized.exit_code == 0, initialized.stdout
    database = tmp_path / ".smc/benchmark-traces.db"
    trace_storage = UserPromptOnlyTraceSetStorageCoordinator(
        SQLiteUserPromptOnlyTraceSetStore(database)
    )
    trace_set = _trace_set()
    trace_storage.store(StoreUserPromptOnlyTraceSetRequest(trace_set=trace_set))
    completed_storage = UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator(
        SQLiteUserPromptOnlyCompletedHumanScoringSheetStore(database),
        trace_storage,
    )
    completed_storage.store(
        StoreUserPromptOnlyCompletedHumanScoringSheetRequest(
            completed_sheet=_completed_sheet(trace_set)
        )
    )


def test_json_report_presents_exact_canonical_task_scores_without_aggregates(
    tmp_path: Path,
) -> None:
    _workspace_with_completed_sheet(tmp_path)

    result = runner.invoke(
        app,
        [
            "benchmark",
            "report",
            str(tmp_path),
            "--run-id",
            "suite-run-001",
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["command"] == "benchmark report"
    assert payload["status"] == "reported"
    report = payload["report"]
    assert report["format_identity"] == {
        "name": "canonical_user_prompt_only_human_scoring_report",
        "version": 1,
    }
    assert report["run_id"] == "suite-run-001"
    assert report["suite_id"] == "phase5-core"
    assert report["baseline_identity"] == "user_prompt_only"
    assert report["model_checkpoint"] == {
        "repository_id": "unsloth/Qwen3.8-27B-NVFP4",
        "revision": "7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108",
    }
    assert [item["task_id"] for item in report["task_scores"]] == [
        "customer-filtering",
        "invoice-query",
    ]
    assert list(report["task_scores"][0]["scores"]) == [
        "plan_feasibility",
        "risk_awareness",
        "rule_compliance",
        "selected_files",
        "selected_patterns",
        "task_understanding",
    ]
    assert not {"total", "average", "ratio", "percentage", "threshold"}.intersection(report)
    assert "output_text" not in result.stdout
    assert "document_bytes" not in result.stdout


def test_human_report_is_deterministic_and_contains_no_summary(tmp_path: Path) -> None:
    _workspace_with_completed_sheet(tmp_path)

    result = runner.invoke(
        app,
        ["benchmark", "report", str(tmp_path), "--run-id", "suite-run-001"],
    )

    assert result.exit_code == 0, result.stderr
    assert result.stdout == (
        "Human-only scoring report\n"
        "Identity: canonical_user_prompt_only_human_scoring_report v1\n"
        "Run: suite-run-001\n"
        "Suite: phase5-core\n"
        "Baseline: user_prompt_only\n"
        "Model repository: unsloth/Qwen3.8-27B-NVFP4\n"
        "Model revision: 7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108\n"
        "Task scores:\n"
        "- customer-filtering (cross_stack_feature)\n"
        "  task_understanding=0\n"
        "  selected_files=1\n"
        "  selected_patterns=2\n"
        "  rule_compliance=3\n"
        "  plan_feasibility=4\n"
        "  risk_awareness=0\n"
        "- invoice-query (repository_query)\n"
        "  task_understanding=1\n"
        "  selected_files=2\n"
        "  selected_patterns=3\n"
        "  rule_compliance=4\n"
        "  plan_feasibility=0\n"
        "  risk_awareness=1\n"
    )
    assert "Total" not in result.stdout
    assert "Average" not in result.stdout


def test_missing_sheet_and_invalid_run_id_are_sanitized(tmp_path: Path) -> None:
    initialized = runner.invoke(app, ["init", str(tmp_path)])
    assert initialized.exit_code == 0

    missing = runner.invoke(
        app,
        [
            "benchmark",
            "report",
            str(tmp_path),
            "--run-id",
            "suite-run-404",
            "--format",
            "json",
        ],
    )
    invalid = runner.invoke(
        app,
        [
            "benchmark",
            "report",
            str(tmp_path),
            "--run-id",
            " invalid",
            "--format",
            "json",
        ],
    )

    assert missing.exit_code == invalid.exit_code == 8
    missing_payload = json.loads(missing.stdout)
    invalid_payload = json.loads(invalid.stdout)
    assert missing_payload["reason"] == "not_found"
    assert invalid_payload["reason"] == "invalid_run_id"
    assert "report" not in missing_payload
    assert "report" not in invalid_payload
    assert "scores" not in missing.stdout + invalid.stdout


def test_report_requires_existing_database_without_creating_it(tmp_path: Path) -> None:
    initialized = runner.invoke(app, ["init", str(tmp_path)])
    assert initialized.exit_code == 0
    database = tmp_path / "absent/benchmark-traces.db"
    (tmp_path / ".smc/config.yaml").write_text(
        "schema_version: 1\nstorage:\n  benchmark_traces_path: absent/benchmark-traces.db\n",
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        [
            "benchmark",
            "report",
            str(tmp_path),
            "--run-id",
            "suite-run-001",
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 8
    payload = json.loads(result.stdout)
    assert payload["code"] == "missing_benchmark_trace_database"
    assert payload["corrective_action"].startswith("run smc init")
    assert not database.exists()
