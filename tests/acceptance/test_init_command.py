import json
import sqlite3
from pathlib import Path

from typer.testing import CliRunner

from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    BENCHMARK_TRACE_SCHEMA_VERSION,
)
from smc.cli.main import app

runner = CliRunner()


def test_help_is_available() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "Small Model Coding Runtime" in result.stdout


def test_init_is_idempotent_and_json_is_machine_readable(tmp_path: Path) -> None:
    first = runner.invoke(app, ["init", str(tmp_path), "--format", "json"])
    second = runner.invoke(app, ["init", str(tmp_path), "--format", "json"])

    assert first.exit_code == 0, first.stdout
    assert second.exit_code == 0, second.stdout
    first_payload = json.loads(first.stdout)
    second_payload = json.loads(second.stdout)
    assert ".smc/config.yaml" in first_payload["created"]
    assert ".smc/config.yaml" in second_payload["existing"]
    assert ".smc/benchmark-traces.db" in first_payload["created"]
    assert ".smc/benchmark-traces.db" in second_payload["existing"]
    assert (tmp_path / ".smc/smc.db").is_file()
    assert (tmp_path / ".smc/benchmark-traces.db").is_file()
    assert (tmp_path / "knowledge").is_dir()
    assert (tmp_path / "patterns").is_dir()


def test_init_creates_migrated_benchmark_trace_database(tmp_path: Path) -> None:
    result = runner.invoke(app, ["init", str(tmp_path), "--format", "json"])

    assert result.exit_code == 0, result.stdout
    with sqlite3.connect(tmp_path / ".smc/benchmark-traces.db") as connection:
        versions = [row[0] for row in connection.execute("SELECT version FROM schema_version")]
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
    assert versions == list(range(1, BENCHMARK_TRACE_SCHEMA_VERSION + 1))
    assert "user_prompt_only_completed_human_scoring_sheets" in tables
    assert "user_prompt_only_trace_sets" in tables


def test_init_preserves_stored_benchmark_evidence(tmp_path: Path) -> None:
    first = runner.invoke(app, ["init", str(tmp_path), "--format", "json"])
    assert first.exit_code == 0, first.stdout
    with sqlite3.connect(tmp_path / ".smc/benchmark-traces.db") as connection:
        connection.execute(
            "INSERT INTO user_prompt_only_trace_sets(run_id, document) VALUES (?, ?)",
            ("run-1", b"{}\n"),
        )

    second = runner.invoke(app, ["init", str(tmp_path), "--format", "json"])

    assert second.exit_code == 0, second.stdout
    with sqlite3.connect(tmp_path / ".smc/benchmark-traces.db") as connection:
        rows = connection.execute(
            "SELECT run_id, document FROM user_prompt_only_trace_sets"
        ).fetchall()
    assert rows == [("run-1", b"{}\n")]


def test_init_does_not_overwrite_existing_configuration(tmp_path: Path) -> None:
    config = tmp_path / ".smc/config.yaml"
    config.parent.mkdir()
    config.write_text("user-owned: true\n", encoding="utf-8")

    result = runner.invoke(app, ["init", str(tmp_path), "--format", "json"])

    assert result.exit_code == 0
    assert config.read_text(encoding="utf-8") == "user-owned: true\n"
