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


def test_json_command_emits_exact_aggregation_without_report_or_source_evidence(
    tmp_path: Path,
) -> None:
    _workspace_with_completed_sheet(tmp_path)

    result = runner.invoke(
        app,
        [
            "benchmark",
            "aggregate-human-scores",
            str(tmp_path),
            "--run-id",
            "suite-run-001",
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["command"] == "benchmark aggregate-human-scores"
    assert payload["status"] == "aggregated"
    aggregation = payload["aggregation"]
    assert aggregation["format_identity"] == {
        "name": "canonical_user_prompt_only_human_score_aggregation",
        "version": 1,
    }
    assert aggregation["run_id"] == "suite-run-001"
    assert aggregation["suite_id"] == "phase5-core"
    assert aggregation["baseline_identity"] == "user_prompt_only"
    assert aggregation["model_checkpoint"] == {
        "repository_id": "unsloth/Qwen3.8-27B-NVFP4",
        "revision": "7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108",
    }
    assert aggregation["task_count"] == 2
    assert aggregation["rubric_aggregations"] == [
        {"rubric": "task_understanding", "earned_score": 1, "possible_score": 8},
        {"rubric": "selected_files", "earned_score": 3, "possible_score": 8},
        {"rubric": "selected_patterns", "earned_score": 5, "possible_score": 8},
        {"rubric": "rule_compliance", "earned_score": 7, "possible_score": 8},
        {"rubric": "plan_feasibility", "earned_score": 4, "possible_score": 8},
        {"rubric": "risk_awareness", "earned_score": 1, "possible_score": 8},
    ]
    assert aggregation["cross_rubric_aggregation"] == {
        "earned_score": 21,
        "possible_score": 48,
    }
    assert "report" not in payload
    assert "source_completed_sheet" not in result.stdout
    assert "document_bytes" not in result.stdout
    assert "task_scores" not in result.stdout


def test_human_command_is_deterministic_and_uses_unreduced_pairs(tmp_path: Path) -> None:
    _workspace_with_completed_sheet(tmp_path)

    result = runner.invoke(
        app,
        [
            "benchmark",
            "aggregate-human-scores",
            str(tmp_path),
            "--run-id",
            "suite-run-001",
        ],
    )

    assert result.exit_code == 0, result.stderr
    assert result.stdout == (
        "Human-score aggregation\n"
        "Identity: canonical_user_prompt_only_human_score_aggregation v1\n"
        "Run: suite-run-001\n"
        "Suite: phase5-core\n"
        "Baseline: user_prompt_only\n"
        "Model repository: unsloth/Qwen3.8-27B-NVFP4\n"
        "Model revision: 7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108\n"
        "Task count: 2\n"
        "Rubric aggregations:\n"
        "- task_understanding=1/8\n"
        "- selected_files=3/8\n"
        "- selected_patterns=5/8\n"
        "- rule_compliance=7/8\n"
        "- plan_feasibility=4/8\n"
        "- risk_awareness=1/8\n"
        "Cross-rubric aggregation: 21/48\n"
    )


def test_missing_sheet_and_invalid_run_id_are_sanitized(tmp_path: Path) -> None:
    initialized = runner.invoke(app, ["init", str(tmp_path)])
    assert initialized.exit_code == 0

    missing = runner.invoke(
        app,
        [
            "benchmark",
            "aggregate-human-scores",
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
            "aggregate-human-scores",
            str(tmp_path),
            "--run-id",
            " invalid",
            "--format",
            "json",
        ],
    )

    assert missing.exit_code == invalid.exit_code == 9
    missing_payload = json.loads(missing.stdout)
    invalid_payload = json.loads(invalid.stdout)
    assert missing_payload["reason"] == "not_found"
    assert invalid_payload["reason"] == "invalid_run_id"
    assert "aggregation" not in missing_payload
    assert "aggregation" not in invalid_payload
    failure_output = missing.stdout + invalid.stdout
    assert "earned_score" not in failure_output
    assert "possible_score" not in failure_output
    assert "task_count" not in failure_output


def test_command_requires_existing_database_without_creating_it(tmp_path: Path) -> None:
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
            "aggregate-human-scores",
            str(tmp_path),
            "--run-id",
            "suite-run-001",
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 9
    payload = json.loads(result.stdout)
    assert payload["code"] == "missing_benchmark_trace_database"
    assert payload["corrective_action"].startswith("run smc init")
    assert not database.exists()
