from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    SQLiteUserPromptOnlyTraceSetStore,
)
from smc.application.store_user_prompt_only_trace_set import (
    StoreUserPromptOnlyTraceSetRequest,
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.cli.main import app
from smc.domain.user_prompt_only_trace_storage import UserPromptOnlyTraceSetStored
from tests.unit.test_user_prompt_only_trace_set import _trace_set

runner = CliRunner()


def _initialized_workspace(tmp_path: Path) -> None:
    result = runner.invoke(app, ["init", str(tmp_path)])
    assert result.exit_code == 0, result.stdout


def _store_trace_set(tmp_path: Path) -> None:
    trace_set = _trace_set()
    result = UserPromptOnlyTraceSetStorageCoordinator(
        SQLiteUserPromptOnlyTraceSetStore(tmp_path / ".smc/benchmark-traces.db")
    ).store(StoreUserPromptOnlyTraceSetRequest(trace_set=trace_set))
    assert isinstance(result, UserPromptOnlyTraceSetStored)


def test_command_emits_exact_sheet_from_stored_run_without_runtime_evidence(
    tmp_path: Path,
) -> None:
    _initialized_workspace(tmp_path)
    _store_trace_set(tmp_path)

    result = runner.invoke(
        app,
        ["benchmark", "scoring-sheet", str(tmp_path), "--run-id", "suite-run-001"],
    )

    assert result.exit_code == 0, result.stderr
    document = json.loads(result.stdout)
    assert document["run_id"] == "suite-run-001"
    assert document["model_checkpoint"] == {
        "repository_id": "unsloth/Qwen3.8-27B-NVFP4",
        "revision": "7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108",
    }
    assert [item["trace_identity"] for item in document["task_scoring_items"]] == [
        {"run_id": "suite-run-001", "task_id": "customer-filtering"},
        {"run_id": "suite-run-001", "task_id": "invoice-query"},
    ]
    assert all(
        all(score is None for score in item["scores"].values())
        for item in document["task_scoring_items"]
    )
    assert "runtime_observation" not in result.stdout
    assert "source_path" not in result.stdout


def test_command_reports_not_found_and_invalid_run_id_without_partial_sheet(
    tmp_path: Path,
) -> None:
    _initialized_workspace(tmp_path)

    missing = runner.invoke(
        app,
        ["benchmark", "scoring-sheet", str(tmp_path), "--run-id", "suite-run-404"],
    )
    invalid = runner.invoke(
        app,
        ["benchmark", "scoring-sheet", str(tmp_path), "--run-id", " invalid"],
    )

    assert missing.exit_code == 6
    assert missing.stdout == ""
    assert "canonical_user_prompt_only_trace_storage/not_found/not_found" in missing.stderr
    assert invalid.exit_code == 6
    assert invalid.stdout == ""
    assert "canonical_user_prompt_only_human_scoring_sheet_production" in invalid.stderr
    assert "invalid_run_id" in invalid.stderr


def test_command_requires_existing_database_and_never_creates_it(tmp_path: Path) -> None:
    _initialized_workspace(tmp_path)
    database = tmp_path / "never-created/benchmark-traces.db"
    (tmp_path / ".smc/config.yaml").write_text(
        "schema_version: 1\nstorage:\n  benchmark_traces_path: never-created/benchmark-traces.db\n",
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        ["benchmark", "scoring-sheet", str(tmp_path), "--run-id", "suite-run-001"],
    )

    assert result.exit_code == 6
    assert result.stdout == ""
    assert "missing_benchmark_trace_database" in result.stderr
    assert "smc init" in result.stderr
    assert not database.exists()
