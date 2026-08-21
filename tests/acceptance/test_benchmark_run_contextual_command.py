from __future__ import annotations

import json
import sqlite3
from functools import partial
from pathlib import Path

import pytest
from typer.testing import CliRunner

import smc.bootstrap as bootstrap
import smc.cli.main as cli_main
from smc.bootstrap import build_contextual_benchmark_run
from smc.cli.main import app
from smc.domain.repository import RepositoryDescriptor
from tests.acceptance.test_user_prompt_only_production_runner import (
    OneSuccessThenTimeoutTransport,
)

runner = CliRunner()
SUITE = Path(__file__).parents[1] / "fixtures/expected/phase5-benchmark-suite-json-v1.json"
REVISION = "9" * 40


def _workspace(tmp_path: Path) -> Path:
    initialized = runner.invoke(app, ["init", str(tmp_path)])
    assert initialized.exit_code == 0, initialized.stdout
    value = json.loads(SUITE.read_text(encoding="utf-8"))
    for task in value["tasks"]:
        task["repository_version"] = REVISION
    suite = tmp_path / "suite.json"
    suite.write_text(
        json.dumps(value, ensure_ascii=True, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="",
    )
    (tmp_path / "AGENTS.md").write_text("Use repository conventions.\n", encoding="utf-8")
    return suite


def _inject_production_fakes(
    monkeypatch: pytest.MonkeyPatch,
    transport: OneSuccessThenTimeoutTransport,
) -> None:
    monkeypatch.setattr(
        bootstrap.GitRepositoryMetadata,
        "describe",
        lambda _self, root: RepositoryDescriptor(
            id="repository-1", root=root.resolve(), commit_sha=REVISION
        ),
    )
    monkeypatch.setattr(
        cli_main,
        "build_contextual_benchmark_run",
        partial(build_contextual_benchmark_run, transport=transport),
    )


def test_agents_md_contextual_run_stores_path_free_success(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _workspace(tmp_path)
    transport = OneSuccessThenTimeoutTransport()
    _inject_production_fakes(monkeypatch, transport)

    result = runner.invoke(
        app,
        [
            "benchmark",
            "run-contextual",
            str(tmp_path),
            "--run-id",
            "agents-suite-run",
            "--suite",
            "suite.json",
            "--baseline",
            "agents_md",
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 0, result.stdout
    assert json.loads(result.stdout) == {
        "command": "benchmark run-contextual",
        "status": "stored",
        "baseline": "agents_md",
        "run_id": "agents-suite-run",
        "task_count": 2,
    }
    assert str(tmp_path.resolve()) not in result.stdout
    with sqlite3.connect(tmp_path / ".smc/benchmark-traces.db") as connection:
        rows = connection.execute("SELECT run_id FROM agents_md_trace_sets").fetchall()
    assert rows == [("agents-suite-run",)]


def test_invalid_run_id_stops_before_contextual_transport(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _workspace(tmp_path)
    transport = OneSuccessThenTimeoutTransport()
    _inject_production_fakes(monkeypatch, transport)

    result = runner.invoke(
        app,
        [
            "benchmark",
            "run-contextual",
            str(tmp_path),
            "--run-id",
            " invalid",
            "--suite",
            "suite.json",
            "--baseline",
            "agents_md",
            "--format",
            "json",
        ],
    )

    payload = json.loads(result.stdout)
    assert result.exit_code == 5
    assert payload["contract"] == "canonical_contextual_baseline_trace_construction"
    assert payload["reason"] == "invalid_run_id"
    assert transport.calls == 0
    assert str(tmp_path.resolve()) not in result.stdout


def test_baseline_specific_option_mismatch_is_sanitized_invalid_configuration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _workspace(tmp_path)
    transport = OneSuccessThenTimeoutTransport()
    _inject_production_fakes(monkeypatch, transport)

    result = runner.invoke(
        app,
        [
            "benchmark",
            "run-contextual",
            str(tmp_path),
            "--run-id",
            "agents-suite-run",
            "--suite",
            "suite.json",
            "--baseline",
            "agents_md",
            "--manifest",
            "secret-manifest.json",
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 2
    assert json.loads(result.stdout) == {
        "command": "benchmark run-contextual",
        "status": "failed",
        "error": "invalid configuration",
    }
    assert "secret-manifest" not in result.stdout
    assert transport.calls == 0
