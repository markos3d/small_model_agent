from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from typer.testing import CliRunner

from smc.cli.main import app
from tests.acceptance.test_benchmark_submit_authenticated_scoring_sheet_command import _workspace

runner = CliRunner()


def _submit(tmp_path: Path) -> None:
    proof_path, sheet_path = _workspace(tmp_path, b"one scorer controlled opaque bearer proof")
    result = runner.invoke(
        app,
        [
            "benchmark",
            "submit-authenticated-scoring-sheet",
            str(tmp_path),
            "--sheet",
            str(sheet_path),
            "--authentication-proof",
            str(proof_path),
            "--format",
            "json",
        ],
    )
    assert result.exit_code == 0, result.stdout


def test_report_exposes_only_versioned_scorer_provenance(tmp_path: Path) -> None:
    _submit(tmp_path)

    result = runner.invoke(
        app,
        [
            "benchmark",
            "report-scorer-provenance",
            str(tmp_path),
            "--run-id",
            "suite-run-001",
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 0, result.stdout
    assert json.loads(result.stdout) == {
        "command": "benchmark report-scorer-provenance",
        "status": "reported",
        "provenance": {
            "format_identity": {
                "name": "canonical_user_prompt_only_human_scorer_provenance",
                "version": 1,
            },
            "run_id": "suite-run-001",
            "scorer_identity": {
                "format_identity": {
                    "name": "canonical_human_scorer_identity",
                    "version": 1,
                },
                "issuer_id": "local-benchmark-team",
                "principal_id": "scorer-001",
            },
        },
    }
    for forbidden in ("scores", "task-", "proof", "registry", "benchmark-traces.db"):
        assert forbidden not in result.stdout


def test_absent_and_invalid_stored_provenance_fail_closed_with_exit_13(tmp_path: Path) -> None:
    _submit(tmp_path)
    absent = runner.invoke(
        app,
        [
            "benchmark",
            "report-scorer-provenance",
            str(tmp_path),
            "--run-id",
            "missing-run",
            "--format",
            "json",
        ],
    )
    assert absent.exit_code == 13
    assert json.loads(absent.stdout)["reason"] == "not_found"

    with sqlite3.connect(tmp_path / ".smc/benchmark-traces.db") as connection:
        connection.execute(
            "UPDATE user_prompt_only_human_scorer_provenance SET document = ? WHERE run_id = ?",
            (b"secret corrupt evidence", "suite-run-001"),
        )
    invalid = runner.invoke(
        app,
        [
            "benchmark",
            "report-scorer-provenance",
            str(tmp_path),
            "--run-id",
            "suite-run-001",
            "--format",
            "json",
        ],
    )
    assert invalid.exit_code == 13
    assert json.loads(invalid.stdout)["reason"] == "invalid_stored_evidence"
    assert "secret corrupt" not in invalid.stdout
