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


def _workspace_with_trace(tmp_path: Path) -> None:
    initialized = runner.invoke(app, ["init", str(tmp_path)])
    assert initialized.exit_code == 0, initialized.stdout
    trace_set = _trace_set()
    stored = UserPromptOnlyTraceSetStorageCoordinator(
        SQLiteUserPromptOnlyTraceSetStore(tmp_path / ".smc/benchmark-traces.db")
    ).store(StoreUserPromptOnlyTraceSetRequest(trace_set=trace_set))
    assert stored.outcome.value == "stored"


def test_command_submits_relative_file_and_exact_repeat_idempotently(tmp_path: Path) -> None:
    _workspace_with_trace(tmp_path)
    completed = _completed_sheet(_trace_set())
    source_path = tmp_path / "review/completed.json"
    source_path.parent.mkdir()
    source_path.write_bytes(completed.document_bytes)

    first = runner.invoke(
        app,
        [
            "benchmark",
            "submit-scoring-sheet",
            str(tmp_path),
            "--sheet",
            "review/completed.json",
            "--format",
            "json",
        ],
    )
    repeated = runner.invoke(
        app,
        [
            "benchmark",
            "submit-scoring-sheet",
            str(tmp_path),
            "--sheet",
            str(source_path),
            "--format",
            "json",
        ],
    )

    assert first.exit_code == repeated.exit_code == 0
    first_payload = json.loads(first.stdout)
    repeated_payload = json.loads(repeated.stdout)
    assert (
        first_payload
        == repeated_payload
        == {
            "command": "benchmark submit-scoring-sheet",
            "run_id": "suite-run-001",
            "sheet_path": str(source_path),
            "status": "stored",
            "task_count": 2,
        }
    )


def test_command_reports_conflict_without_replacing_stored_document(tmp_path: Path) -> None:
    _workspace_with_trace(tmp_path)
    trace_set = _trace_set()
    first = _completed_sheet(trace_set)
    conflict = _completed_sheet(trace_set, offset=1)
    source_path = tmp_path / "completed.json"
    source_path.write_bytes(first.document_bytes)
    first_result = runner.invoke(
        app,
        ["benchmark", "submit-scoring-sheet", str(tmp_path), "--sheet", str(source_path)],
    )
    assert first_result.exit_code == 0
    source_path.write_bytes(conflict.document_bytes)

    result = runner.invoke(
        app,
        [
            "benchmark",
            "submit-scoring-sheet",
            str(tmp_path),
            "--sheet",
            str(source_path),
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 7
    payload = json.loads(result.stdout)
    assert payload["reason"] == "already_exists"
    assert payload["run_id"] == trace_set.run_id
    assert "scores" not in result.stdout
    stored = SQLiteUserPromptOnlyCompletedHumanScoringSheetStore(
        tmp_path / ".smc/benchmark-traces.db"
    ).get(trace_set.run_id)
    assert stored == first.document_bytes


def test_command_sanitizes_filesystem_and_decoder_failures(tmp_path: Path) -> None:
    _workspace_with_trace(tmp_path)
    missing_path = tmp_path / "missing.json"
    missing = runner.invoke(
        app,
        [
            "benchmark",
            "submit-scoring-sheet",
            str(tmp_path),
            "--sheet",
            str(missing_path),
            "--format",
            "json",
        ],
    )
    invalid_path = tmp_path / "invalid.json"
    invalid_path.write_bytes(b"sensitive invalid review bytes")
    invalid = runner.invoke(
        app,
        [
            "benchmark",
            "submit-scoring-sheet",
            str(tmp_path),
            "--sheet",
            str(invalid_path),
            "--format",
            "json",
        ],
    )

    assert missing.exit_code == invalid.exit_code == 7
    missing_payload = json.loads(missing.stdout)
    invalid_payload = json.loads(invalid.stdout)
    assert missing_payload["reason"] == "missing_file"
    assert invalid_payload["reason"] == "malformed_json"
    assert "run_id" not in missing_payload
    assert "run_id" not in invalid_payload
    assert "sensitive invalid review bytes" not in invalid.stdout
    assert "document_bytes" not in invalid.stdout


def test_command_requires_existing_database_before_reading_sheet(tmp_path: Path) -> None:
    initialized = runner.invoke(app, ["init", str(tmp_path)])
    assert initialized.exit_code == 0
    (tmp_path / ".smc/config.yaml").write_text(
        "schema_version: 1\nstorage:\n  benchmark_traces_path: absent/benchmark-traces.db\n",
        encoding="utf-8",
    )
    source_path = tmp_path / "also-absent.json"

    result = runner.invoke(
        app,
        [
            "benchmark",
            "submit-scoring-sheet",
            str(tmp_path),
            "--sheet",
            str(source_path),
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 7
    payload = json.loads(result.stdout)
    assert payload["code"] == "missing_benchmark_trace_database"
    assert payload["corrective_action"].startswith("run smc init")
    assert not source_path.exists()
    assert not (tmp_path / "absent/benchmark-traces.db").exists()
