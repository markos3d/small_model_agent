"""Acceptance: smc benchmark run maps every closed outcome onto sanitized output."""

from __future__ import annotations

import json
import sqlite3
from functools import partial
from pathlib import Path

import pytest
from typer.testing import CliRunner

import smc.cli.main as cli_main
from smc.bootstrap import build_user_prompt_only_benchmark_run
from smc.cli.main import app
from tests.acceptance.test_user_prompt_only_production_runner import (
    OneSuccessThenTimeoutTransport,
)

runner = CliRunner()

SUITE_DOCUMENT = Path(__file__).parents[1] / "fixtures/expected/phase5-benchmark-suite-json-v1.json"


def _initialized_workspace_with_suite(tmp_path: Path) -> Path:
    result = runner.invoke(app, ["init", str(tmp_path)])
    assert result.exit_code == 0, result.stdout
    suite_path = tmp_path / "suite.json"
    suite_path.write_bytes(SUITE_DOCUMENT.read_bytes())
    return suite_path


def _inject_transport(
    monkeypatch: pytest.MonkeyPatch,
    transport: OneSuccessThenTimeoutTransport,
) -> None:
    monkeypatch.setattr(
        cli_main,
        "build_user_prompt_only_benchmark_run",
        partial(build_user_prompt_only_benchmark_run, transport=transport),
    )


def test_stored_suite_run_exits_zero_with_task_count(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _initialized_workspace_with_suite(tmp_path)
    _inject_transport(monkeypatch, OneSuccessThenTimeoutTransport())

    result = runner.invoke(
        app,
        [
            "benchmark",
            "run",
            str(tmp_path),
            "--run-id",
            "suite-run-001",
            "--suite",
            "suite.json",
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 0, result.stdout
    payload = json.loads(result.stdout)
    assert payload == {
        "command": "benchmark run",
        "status": "stored",
        "run_id": "suite-run-001",
        "suite_path": str(tmp_path.resolve() / "suite.json"),
        "task_count": 2,
    }
    with sqlite3.connect(tmp_path / ".smc/benchmark-traces.db") as connection:
        stored_run_ids = [
            row[0] for row in connection.execute("SELECT run_id FROM user_prompt_only_trace_sets")
        ]
    assert stored_run_ids == ["suite-run-001"]


def test_invalid_run_id_fails_closed_without_invocation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    suite_path = _initialized_workspace_with_suite(tmp_path)
    transport = OneSuccessThenTimeoutTransport()
    _inject_transport(monkeypatch, transport)

    result = runner.invoke(
        app,
        [
            "benchmark",
            "run",
            str(tmp_path),
            "--run-id",
            " invalid",
            "--suite",
            str(suite_path),
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 5, result.stdout
    payload = json.loads(result.stdout)
    assert payload["status"] == "failed"
    assert payload["contract"] == "canonical_user_prompt_only_trace_construction"
    assert payload["reason"] == "invalid_run_id"
    assert payload["task_id"] is None
    assert transport.calls == 0


def test_missing_suite_document_fails_closed_without_execution(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _initialized_workspace_with_suite(tmp_path)
    transport = OneSuccessThenTimeoutTransport()
    _inject_transport(monkeypatch, transport)

    result = runner.invoke(
        app,
        [
            "benchmark",
            "run",
            str(tmp_path),
            "--run-id",
            "suite-run-001",
            "--suite",
            "absent.json",
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 5, result.stdout
    payload = json.loads(result.stdout)
    assert payload["status"] == "failed"
    assert payload["contract"] == "canonical_benchmark_suite_json_loader"
    assert payload["reason"] == "missing_file"
    assert transport.calls == 0


def test_noncanonical_suite_document_reports_the_decoder_contract(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _initialized_workspace_with_suite(tmp_path)
    transport = OneSuccessThenTimeoutTransport()
    _inject_transport(monkeypatch, transport)
    (tmp_path / "suite.json").write_bytes(b"{}\n")

    result = runner.invoke(
        app,
        [
            "benchmark",
            "run",
            str(tmp_path),
            "--run-id",
            "suite-run-001",
            "--suite",
            "suite.json",
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 5, result.stdout
    payload = json.loads(result.stdout)
    assert payload["status"] == "failed"
    assert payload["contract"] == "canonical_benchmark_suite_json_decoder"
    assert transport.calls == 0


def test_missing_benchmark_trace_database_fails_before_any_model_work(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    suite_path = _initialized_workspace_with_suite(tmp_path)
    transport = OneSuccessThenTimeoutTransport()
    _inject_transport(monkeypatch, transport)
    (tmp_path / ".smc/config.yaml").write_text(
        "schema_version: 1\nstorage:\n  benchmark_traces_path: never-created/traces.db\n",
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        [
            "benchmark",
            "run",
            str(tmp_path),
            "--run-id",
            "suite-run-001",
            "--suite",
            str(suite_path),
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 5, result.stdout
    payload = json.loads(result.stdout)
    assert payload["status"] == "failed"
    assert payload["code"] == "missing_benchmark_trace_database"
    assert "smc init" in payload["error"]
    assert transport.calls == 0


def test_unconfigured_workspace_reports_invalid_configuration(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    transport = OneSuccessThenTimeoutTransport()
    _inject_transport(monkeypatch, transport)

    result = runner.invoke(
        app,
        [
            "benchmark",
            "run",
            str(tmp_path),
            "--run-id",
            "suite-run-001",
            "--suite",
            "suite.json",
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 2, result.stdout
    payload = json.loads(result.stdout)
    assert payload["status"] == "failed"
    assert transport.calls == 0
