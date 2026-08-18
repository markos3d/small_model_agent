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


def _workspace_with_comparable_sheets(tmp_path: Path) -> None:
    initialized = runner.invoke(app, ["init", str(tmp_path)])
    assert initialized.exit_code == 0, initialized.stdout
    database = tmp_path / ".smc/benchmark-traces.db"
    trace_storage = UserPromptOnlyTraceSetStorageCoordinator(
        SQLiteUserPromptOnlyTraceSetStore(database)
    )
    completed_storage = UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator(
        SQLiteUserPromptOnlyCompletedHumanScoringSheetStore(database),
        trace_storage,
    )
    for run_id, offset in (("reference-run", 0), ("candidate-run", 1)):
        trace_set = _trace_set(run_id)
        trace_storage.store(StoreUserPromptOnlyTraceSetRequest(trace_set=trace_set))
        completed_storage.store(
            StoreUserPromptOnlyCompletedHumanScoringSheetRequest(
                completed_sheet=_completed_sheet(trace_set, offset=offset)
            )
        )


def test_json_command_emits_exact_ordered_comparison_without_source_contract_changes(
    tmp_path: Path,
) -> None:
    _workspace_with_comparable_sheets(tmp_path)

    result = runner.invoke(
        app,
        [
            "benchmark",
            "compare-human-scores",
            str(tmp_path),
            "--reference-run-id",
            "reference-run",
            "--candidate-run-id",
            "candidate-run",
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["command"] == "benchmark compare-human-scores"
    assert payload["status"] == "compared"
    comparison = payload["comparison"]
    assert comparison["format_identity"] == {
        "name": "canonical_user_prompt_only_human_score_comparison",
        "version": 1,
    }
    assert comparison["reference_run_id"] == "reference-run"
    assert comparison["candidate_run_id"] == "candidate-run"
    assert comparison["suite_id"] == "phase5-core"
    assert comparison["baseline_identity"] == "user_prompt_only"
    assert comparison["model_checkpoint"] == {
        "repository_id": "unsloth/Qwen3.8-27B-NVFP4",
        "revision": "7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108",
    }
    assert comparison["task_count"] == 2
    first = comparison["rubric_comparisons"][0]
    assert first == {
        "rubric": "task_understanding",
        "reference": {
            "rubric": "task_understanding",
            "earned_score": 1,
            "possible_score": 8,
        },
        "candidate": {
            "rubric": "task_understanding",
            "earned_score": 3,
            "possible_score": 8,
        },
        "difference": {"numerator": 2, "denominator": 8},
    }
    assert [item["difference"]["numerator"] for item in comparison["rubric_comparisons"]] == [
        2,
        2,
        2,
        -3,
        -3,
        2,
    ]
    assert comparison["cross_rubric_comparison"] == {
        "reference": {"earned_score": 21, "possible_score": 48},
        "candidate": {"earned_score": 23, "possible_score": 48},
        "difference": {"numerator": 2, "denominator": 48},
    }
    assert "report" not in payload
    assert "reference_aggregation" not in result.stdout
    assert "candidate_aggregation" not in result.stdout
    assert "source_completed_sheet" not in result.stdout
    assert "document_bytes" not in result.stdout


def test_human_command_is_deterministic_and_keeps_signed_exact_differences(
    tmp_path: Path,
) -> None:
    _workspace_with_comparable_sheets(tmp_path)

    result = runner.invoke(
        app,
        [
            "benchmark",
            "compare-human-scores",
            str(tmp_path),
            "--reference-run-id",
            "reference-run",
            "--candidate-run-id",
            "candidate-run",
        ],
    )

    assert result.exit_code == 0, result.stderr
    assert result.stdout == (
        "Human-score comparison\n"
        "Identity: canonical_user_prompt_only_human_score_comparison v1\n"
        "Reference run: reference-run\n"
        "Candidate run: candidate-run\n"
        "Suite: phase5-core\n"
        "Baseline: user_prompt_only\n"
        "Model repository: unsloth/Qwen3.8-27B-NVFP4\n"
        "Model revision: 7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108\n"
        "Task count: 2\n"
        "Rubric comparisons:\n"
        "- task_understanding: reference=1/8 candidate=3/8 difference=+2/8\n"
        "- selected_files: reference=3/8 candidate=5/8 difference=+2/8\n"
        "- selected_patterns: reference=5/8 candidate=7/8 difference=+2/8\n"
        "- rule_compliance: reference=7/8 candidate=4/8 difference=-3/8\n"
        "- plan_feasibility: reference=4/8 candidate=1/8 difference=-3/8\n"
        "- risk_awareness: reference=1/8 candidate=3/8 difference=+2/8\n"
        "Cross-rubric comparison: reference=21/48 candidate=23/48 difference=+2/48\n"
    )


def test_missing_sheet_and_run_role_failures_are_sanitized(tmp_path: Path) -> None:
    initialized = runner.invoke(app, ["init", str(tmp_path)])
    assert initialized.exit_code == 0

    invocations = (
        ("missing-reference", "candidate-run", "not_found"),
        (" invalid", "candidate-run", "invalid_reference_run_id"),
        ("same-run", "same-run", "identical_run_ids"),
    )
    outputs = []
    for reference_run_id, candidate_run_id, expected_reason in invocations:
        result = runner.invoke(
            app,
            [
                "benchmark",
                "compare-human-scores",
                str(tmp_path),
                "--reference-run-id",
                reference_run_id,
                "--candidate-run-id",
                candidate_run_id,
                "--format",
                "json",
            ],
        )
        assert result.exit_code == 10
        payload = json.loads(result.stdout)
        assert payload["reason"] == expected_reason
        assert payload["reference_run_id"] == reference_run_id
        assert payload["candidate_run_id"] == candidate_run_id
        assert "comparison" not in payload
        outputs.append(result.stdout)

    failure_output = "".join(outputs)
    assert "earned_score" not in failure_output
    assert "difference" not in failure_output
    assert "task_count" not in failure_output
    assert "suite_id" not in failure_output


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
            "compare-human-scores",
            str(tmp_path),
            "--reference-run-id",
            "reference-run",
            "--candidate-run-id",
            "candidate-run",
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 10
    payload = json.loads(result.stdout)
    assert payload["code"] == "missing_benchmark_trace_database"
    assert payload["corrective_action"].startswith("run smc init")
    assert not database.exists()
