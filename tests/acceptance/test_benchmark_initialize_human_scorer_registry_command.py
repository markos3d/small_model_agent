import hashlib
import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

import smc.cli.main as cli_main
from smc.adapters.configuration.yaml_loader import YamlConfigLoader
from smc.cli.main import app

runner = CliRunner()


def _initialized_workspace(tmp_path: Path) -> Path:
    initialized = runner.invoke(app, ["init", str(tmp_path)])
    assert initialized.exit_code == 0, initialized.stdout
    proof = tmp_path / "proof"
    proof.write_bytes(b"one externally generated opaque scorer proof")
    return proof


def test_json_success_is_exact_sanitized_and_compatible(tmp_path: Path) -> None:
    proof = _initialized_workspace(tmp_path)

    result = runner.invoke(
        app,
        [
            "benchmark",
            "initialize-human-scorer-registry",
            str(tmp_path),
            "--issuer-id",
            "issuer-1",
            "--principal-id",
            "principal-1",
            "--authentication-proof",
            str(proof),
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 0, result.stdout
    assert json.loads(result.stdout) == {
        "command": "benchmark initialize-human-scorer-registry",
        "status": "initialized",
    }
    assert str(proof) not in result.stdout
    assert "issuer-1" not in result.stdout
    assert "principal-1" not in result.stdout
    registry = tmp_path / ".smc/human-scorer-authentication.json"
    assert registry.read_bytes().endswith(b"\n")
    assert json.loads(registry.read_bytes())["principals"][0]["proof_sha256"] == (
        hashlib.sha256(proof.read_bytes()).hexdigest()
    )


def test_closed_failure_uses_exit_14_and_exact_sanitized_fields(tmp_path: Path) -> None:
    proof = _initialized_workspace(tmp_path)
    registry = tmp_path / ".smc/human-scorer-authentication.json"
    registry.write_text("malformed existing state", encoding="utf-8")

    result = runner.invoke(
        app,
        [
            "benchmark",
            "initialize-human-scorer-registry",
            str(tmp_path),
            "--issuer-id",
            "issuer-secret",
            "--principal-id",
            "principal-secret",
            "--authentication-proof",
            str(proof),
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 14
    assert json.loads(result.stdout) == {
        "command": "benchmark initialize-human-scorer-registry",
        "status": "failed",
        "contract": "canonical_local_human_scorer_authentication_registry_initialization",
        "outcome": "refused",
        "reason": "registry_already_exists",
    }
    assert "issuer-secret" not in result.stdout
    assert "principal-secret" not in result.stdout
    assert str(proof) not in result.stdout


def test_invalid_configuration_precedes_initialization_and_uses_exit_2(tmp_path: Path) -> None:
    smc = tmp_path / ".smc"
    smc.mkdir()
    (smc / "config.yaml").write_text("schema_version: 2\n", encoding="utf-8")

    result = runner.invoke(
        app,
        [
            "benchmark",
            "initialize-human-scorer-registry",
            str(tmp_path),
            "--issuer-id",
            " invalid",
            "--principal-id",
            " invalid",
            "--authentication-proof",
            "secret-proof",
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 2
    assert json.loads(result.stdout) == {
        "command": "benchmark initialize-human-scorer-registry",
        "status": "failed",
        "reason": "invalid_configuration",
    }
    assert "secret-proof" not in result.stdout


def test_human_output_is_deterministic_and_sanitized(tmp_path: Path) -> None:
    proof = _initialized_workspace(tmp_path)

    result = runner.invoke(
        app,
        [
            "benchmark",
            "initialize-human-scorer-registry",
            str(tmp_path),
            "--issuer-id",
            "issuer",
            "--principal-id",
            "principal",
            "--authentication-proof",
            str(proof),
        ],
    )

    assert result.exit_code == 0
    assert result.stdout.strip() == "Human-scorer registry initialized."


def test_command_requires_and_creates_no_benchmark_database(tmp_path: Path) -> None:
    smc = tmp_path / ".smc"
    smc.mkdir()
    (smc / "config.yaml").write_text(YamlConfigLoader().render_default(), encoding="utf-8")
    proof = tmp_path / "proof"
    proof.write_bytes(b"one externally generated opaque scorer proof")

    result = runner.invoke(
        app,
        [
            "benchmark",
            "initialize-human-scorer-registry",
            str(tmp_path),
            "--issuer-id",
            "issuer",
            "--principal-id",
            "principal",
            "--authentication-proof",
            str(proof),
        ],
    )

    assert result.exit_code == 0, result.stdout
    assert not (smc / "benchmark-traces.db").exists()
    assert not (smc / "smc.db").exists()


def test_truly_unexpected_failure_uses_exit_1_and_debug_reraises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    proof = _initialized_workspace(tmp_path)

    def fail_composition(root: Path) -> object:
        raise RuntimeError("sensitive host detail")

    monkeypatch.setattr(
        cli_main,
        "build_local_human_scorer_authentication_registry_initialization",
        fail_composition,
    )
    arguments = [
        "benchmark",
        "initialize-human-scorer-registry",
        str(tmp_path),
        "--issuer-id",
        "issuer",
        "--principal-id",
        "principal",
        "--authentication-proof",
        str(proof),
        "--format",
        "json",
    ]

    closed = runner.invoke(app, arguments)
    debug = runner.invoke(app, ["--debug", *arguments])

    assert closed.exit_code == 1
    assert json.loads(closed.stdout)["reason"] == "unexpected_failure"
    assert "sensitive host detail" not in closed.stdout
    assert isinstance(debug.exception, RuntimeError)
