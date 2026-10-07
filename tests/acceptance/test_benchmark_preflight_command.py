import hashlib
import json

import pytest
from typer.testing import CliRunner

import smc.bootstrap as bootstrap
from scripts.canonicalize_benchmark import canonicalize
from smc.cli.main import app
from smc.domain.repository import RepositoryDescriptor
from tests.integration.test_qwen35_context_json_token_estimator import (
    _write_tokenizer_with_count_changing_modes,
)
from tests.unit.test_manual_file_selection import _manifest_bytes, _suite_and_preparation
from tests.unit.test_prepare_smc_context_baseline_input import _evidence

runner = CliRunner()


def _workspace(tmp_path, monkeypatch):
    assert runner.invoke(app, ["init", str(tmp_path)]).exit_code == 0
    loaded, _ = _suite_and_preparation(tmp_path)
    (tmp_path / "manual.json").write_bytes(_manifest_bytes())
    (tmp_path / "AGENTS.md").write_text("Private project instructions.\n", encoding="utf-8")
    (tmp_path / "src").mkdir()
    (tmp_path / "src/A.java").write_text("class A {}\n", encoding="utf-8")
    (tmp_path / "src/B.ts").write_text("export const b = 1;\n", encoding="utf-8")
    monkeypatch.setattr(
        bootstrap.GitRepositoryMetadata,
        "describe",
        lambda _, root: RepositoryDescriptor(id="repo", root=root, commit_sha="a" * 40),
    )
    monkeypatch.setattr(bootstrap.GitRepositoryMetadata, "working_tree_is_clean", lambda _: True)

    def forbidden(*args, **kwargs):
        pytest.fail("offline preflight must never construct a model runner")

    monkeypatch.setattr(bootstrap, "OpenAiCompatibleContextualBaselineRunner", forbidden)
    monkeypatch.setattr(bootstrap, "OpenAiCompatibleUserPromptOnlyRunner", forbidden)
    return loaded


def _command(tmp_path, *options):
    return runner.invoke(
        app,
        [
            "benchmark",
            "preflight",
            str(tmp_path),
            "--suite",
            "suite.json",
            "--manifest",
            "manual.json",
            "--plan",
            "plan.json",
            "--format",
            "json",
            *options,
        ],
    )


def test_missing_tokenizer_reports_all_tasks_without_model_or_database_writes(
    tmp_path, monkeypatch
):
    _workspace(tmp_path, monkeypatch)
    database = tmp_path / ".smc/benchmark-traces.db"
    before = database.read_bytes()
    result = _command(tmp_path)
    assert result.exit_code == 15, result.output
    payload = json.loads(result.stdout)
    assert not payload["ready"] and len(payload["checks"]) == 16
    failed = [row for row in payload["checks"] if row["reason"]]
    assert len(failed) == 4 and all(row["reason"] == "tokenizer_required" for row in failed)
    assert all(row["messages_sha256"] is None for row in failed)
    assert "Private project" not in result.output and str(tmp_path) not in result.output
    assert database.read_bytes() == before
    # Preparation does not need a benchmark database and must not recreate it.
    database.unlink()
    assert _command(tmp_path).exit_code == 15
    assert not database.exists()


def test_manifest_missing_late_task_blocks_entire_c_baseline(tmp_path, monkeypatch):
    _workspace(tmp_path, monkeypatch)
    manifest = json.loads(_manifest_bytes())
    manifest["tasks"].pop()
    (tmp_path / "manual.json").write_bytes(canonicalize("manual", json.dumps(manifest).encode()))
    result = _command(tmp_path)
    checks = json.loads(result.stdout)["checks"]
    manual = [row for row in checks if row["baseline"] == "manually_selected_files"]
    assert all(row["reason"] == "manifest_task_coverage_mismatch" for row in manual)
    assert result.exit_code == 15


def test_dirty_tree_fails_without_private_git_details(tmp_path, monkeypatch):
    _workspace(tmp_path, monkeypatch)
    monkeypatch.setattr(bootstrap.GitRepositoryMetadata, "working_tree_is_clean", lambda _: False)
    result = _command(tmp_path)
    assert result.exit_code == 15
    assert json.loads(result.stdout)["reason"] == "repository_not_clean"
    assert json.loads(result.stdout)["checks"] == []


def test_missing_index_is_not_created_by_preflight(tmp_path, monkeypatch):
    _workspace(tmp_path, monkeypatch)
    metadata = tmp_path / ".smc/smc.db"
    metadata.unlink()
    result = _command(tmp_path, "--tokenizer", "tokenizer.json")
    assert result.exit_code == 15
    assert not metadata.exists()
    checks = json.loads(result.stdout)["checks"]
    assert all(row["reason"] for row in checks if row["baseline"] == "smc_context_packet")


def test_all_baselines_use_production_d_preparer_and_verify_tokenizer(tmp_path, monkeypatch):
    import smc.adapters.qwen35_context_json_token_estimator as tokenizer_adapter

    _workspace(tmp_path, monkeypatch)
    preparation, plan, repository, snapshot, knowledge, patterns = _evidence(tmp_path)
    config = bootstrap.YamlConfigLoader().load(tmp_path / ".smc/config.yaml")
    config = config.model_copy(
        update={"project": config.project.model_copy(update={"root": repository.root})}
    )
    monkeypatch.setattr(bootstrap.YamlConfigLoader, "load", lambda *_: config)
    monkeypatch.setattr(bootstrap.GitRepositoryMetadata, "describe", lambda *_: repository)
    monkeypatch.setattr(
        bootstrap.SQLiteArtifactIndex, "load_latest_completed_scan", lambda *_: snapshot
    )
    monkeypatch.setattr(bootstrap.MarkdownKnowledgeSource, "load", lambda *_: knowledge)
    monkeypatch.setattr(bootstrap.YamlPatternSource, "load", lambda *_: patterns)
    # B and C also use the fixture repository: select a real tracked fixture source.
    from smc.adapters.filesystem.agents_md_source import FilesystemAgentsMdSource
    from tests.unit.test_prepare_agents_md_baseline_input import _content

    monkeypatch.setattr(FilesystemAgentsMdSource, "read", lambda *_: _content())
    source = next(repository.root.rglob("*.ts")).relative_to(repository.root).as_posix()
    suite = preparation.source_load_result.decoding_result.suite
    manifest = {
        "format_identity": {"name": "canonical_manual_file_selection_manifest", "version": 1},
        "suite_id": suite.suite_id,
        "tasks": [
            {
                "task_id": task.task_id,
                "repository_version": task.repository_version,
                "selected_file_paths": [source],
            }
            for task in suite.tasks
        ],
    }
    (tmp_path / "manual.json").write_bytes(canonicalize("manual", json.dumps(manifest).encode()))
    tokenizer = tmp_path / "tokenizer.json"
    artifact = _write_tokenizer_with_count_changing_modes(tokenizer)
    # A real valid tokenizer with the wrong digest is refused; no fallback estimator.
    refused = _command(tmp_path, "--tokenizer", "tokenizer.json")
    assert refused.exit_code == 15
    checks = json.loads(refused.stdout)["checks"]
    assert any(row["reason"] == "tokenizer_artifact_digest_mismatch" for row in checks)
    monkeypatch.setattr(
        tokenizer_adapter, "_QWEN35_27B_TOKENIZER_SHA256", hashlib.sha256(artifact).hexdigest()
    )
    success = _command(tmp_path, "--tokenizer", "tokenizer.json")
    assert success.exit_code == 0, success.output
    assert json.loads(success.stdout)["stable"] is True


def test_malformed_suite_and_config_errors_are_sanitized(tmp_path, monkeypatch):
    _workspace(tmp_path, monkeypatch)
    (tmp_path / "suite.json").write_text("private invalid JSON", encoding="utf-8")
    result = _command(tmp_path)
    assert result.exit_code == 15 and "private invalid" not in result.output
    assert json.loads(result.stdout)["reason"] == "suite_decode_failed"
    (tmp_path / ".smc/config.yaml").write_text("secret: [broken", encoding="utf-8")
    result = _command(tmp_path)
    assert result.exit_code == 15 and "secret" not in result.output
    assert json.loads(result.stdout)["reason"] == "preflight_unavailable"
