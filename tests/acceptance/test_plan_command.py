import json
import shutil
from pathlib import Path

import pytest
from ruamel.yaml import YAML
from typer.testing import CliRunner

import smc.cli.main as main
from smc.application.plan_repository_task import PlanningFailure

runner = CliRunner()


@pytest.mark.parametrize("task", ["", " ", "\t\n"])
def test_blank_task_has_actionable_error_before_loading_project(tmp_path: Path, task: str):
    project = tmp_path / "not-initialized"
    result = runner.invoke(main.app, ["plan", task, "--project", str(project), "--format", "json"])
    assert result.exit_code == 1
    payload = json.loads(result.stdout)
    assert payload["reason"] == "invalid_request"
    assert "Provide a task" in payload["corrective_action"]
    assert not project.exists()


def test_surrounding_task_whitespace_is_normalized_through_real_preparation(tmp_path: Path):
    project = tmp_path / "repository"
    fixture = Path(__file__).parents[1] / "fixtures/angular_spring_repository"
    shutil.copytree(fixture, project)
    assert runner.invoke(main.app, ["init", str(project), "--format", "json"]).exit_code == 0
    analyzed = runner.invoke(main.app, ["analyze", str(project), "--format", "json"])
    assert analyzed.exit_code == 0, analyzed.stdout
    result = runner.invoke(
        main.app,
        [
            "plan",
            " \tSpring service\n",
            "--project",
            str(project),
            "--prepare-only",
            "--format",
            "json",
        ],
    )
    assert result.exit_code == 0, result.stdout
    payload = json.loads(result.stdout)
    assert payload["status"] == "prepared"
    assert payload["plan"]["task"] == "Spring service"
    assert payload["plan"]["model_invoked"] is False


def test_configured_planning_profile_is_used_and_cli_flags_override_it(tmp_path: Path):
    project = tmp_path / "repository"
    fixture = Path(__file__).parents[1] / "fixtures/angular_spring_repository"
    shutil.copytree(fixture, project)
    assert runner.invoke(main.app, ["init", str(project), "--format", "json"]).exit_code == 0
    assert runner.invoke(main.app, ["analyze", str(project), "--format", "json"]).exit_code == 0
    yaml = YAML()
    path = project / ".smc/config.yaml"
    config = yaml.load(path)
    config["planning"] = {
        "maximum_tokens": 65536,
        "maximum_output": 4096,
        "thinking": False,
        "evidence_rounds": 1,
        "repair_attempts": 1,
    }
    with path.open("w", encoding="utf-8") as stream:
        yaml.dump(config, stream)
    prepared = runner.invoke(
        main.app,
        ["plan", "Spring service", "--project", str(project), "--prepare-only", "--format", "json"],
    )
    assert prepared.exit_code == 0, prepared.stdout
    result = json.loads(prepared.stdout)["plan"]
    assert (
        result["maximum_tokens"],
        result["maximum_output"],
        result["maximum_evidence_rounds"],
        result["maximum_repair_attempts"],
        result["enable_thinking"],
    ) == (65536, 4096, 1, 1, False)
    overridden = runner.invoke(
        main.app,
        [
            "plan",
            "Spring service",
            "--project",
            str(project),
            "--prepare-only",
            "--maximum-tokens",
            "32768",
            "--maximum-output",
            "2048",
            "--thinking",
            "--evidence-rounds",
            "2",
            "--repair-attempts",
            "0",
            "--format",
            "json",
        ],
    )
    assert overridden.exit_code == 0, overridden.stdout
    result = json.loads(overridden.stdout)["plan"]
    assert (
        result["maximum_tokens"],
        result["maximum_output"],
        result["maximum_evidence_rounds"],
        result["maximum_repair_attempts"],
        result["enable_thinking"],
    ) == (32768, 2048, 2, 0, True)


def test_plan_saves_full_utf8_answer_and_renders_literal_model_text(monkeypatch, tmp_path: Path):
    answer = "Elektrana čćšđž [bold]source text[/bold]"
    monkeypatch.setattr(
        main,
        "run_read_only_plan",
        lambda *args, **kwargs: {
            "answer": answer,
            "complete": True,
            "selected_evidence": [],
        },
    )
    output = tmp_path / "plan.json"
    result = runner.invoke(main.app, ["plan", "availability", "--output", str(output)])
    assert result.exit_code == 0, result.stdout
    assert answer in result.stdout
    assert json.loads(output.read_text(encoding="utf-8"))["plan"]["answer"] == answer


def test_existing_output_is_not_overwritten_and_model_is_not_called(monkeypatch, tmp_path: Path):
    def unexpected(*args, **kwargs):
        raise AssertionError("model must not be called")

    monkeypatch.setattr(main, "run_read_only_plan", unexpected)
    output = tmp_path / "existing.json"
    output.write_bytes(b"keep existing evidence")
    result = runner.invoke(main.app, ["plan", "task", "--output", str(output), "--format", "json"])
    assert result.exit_code == 2
    assert json.loads(result.stdout)["reason"] == "output_exists"
    assert output.read_bytes() == b"keep existing evidence"


def test_offline_plan_is_prepared_not_completed(monkeypatch, tmp_path: Path):
    def prepare(*args, **kwargs):
        assert kwargs["prepare_only"] is True
        return {
            "model_invoked": False,
            "token_budget_status": "not_checked",
            "selected_evidence": [],
            "messages": [],
        }

    monkeypatch.setattr(main, "run_read_only_plan", prepare)
    result = runner.invoke(main.app, ["plan", "task", "--prepare-only", "--format", "json"])
    assert result.exit_code == 0, result.stdout
    value = json.loads(result.stdout)
    assert value["status"] == "prepared"
    assert value["plan"]["model_invoked"] is False


def test_server_failure_has_actionable_sanitized_output(monkeypatch):
    def fail(*args, **kwargs):
        raise PlanningFailure("server_unavailable") from RuntimeError("private details")

    monkeypatch.setattr(main, "run_read_only_plan", fail)
    result = runner.invoke(main.app, ["plan", "task", "--format", "json"])
    assert result.exit_code == 1
    assert json.loads(result.stdout)["reason"] == "server_unavailable"
    assert "private details" not in result.stdout


def test_truncated_answer_is_saved_and_marked_incomplete(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(
        main,
        "run_read_only_plan",
        lambda *args, **kwargs: {
            "answer": "Partial answer",
            "complete": False,
            "selected_evidence": [],
        },
    )
    output = tmp_path / "partial.json"
    result = runner.invoke(main.app, ["plan", "task", "--output", str(output), "--format", "json"])
    assert result.exit_code == 1
    assert json.loads(output.read_text(encoding="utf-8"))["status"] == "incomplete"


def test_reasoning_exhaustion_is_actionable_and_no_thinking_is_forwarded(monkeypatch):
    def generate(*args, **kwargs):
        assert kwargs["enable_thinking"] is False
        return {
            "answer": "",
            "complete": False,
            "selected_evidence": [],
            "incomplete_reason": "generation_budget_exhausted",
        }

    monkeypatch.setattr(main, "run_read_only_plan", generate)
    result = runner.invoke(main.app, ["plan", "task", "--no-thinking"])
    assert result.exit_code == 1
    assert "exhausted the output budget" in result.stdout
    assert "invalid_server_response" not in result.stdout


def test_invalid_citations_are_saved_and_explained_without_claiming_output_limit(
    monkeypatch,
    tmp_path: Path,
):
    def generate(*args, **kwargs):
        assert kwargs["evidence_rounds"] == 1
        return {
            "answer": "",
            "raw_answer": "unsupported claim",
            "complete": False,
            "selected_evidence": [],
            "incomplete_reason": "answer_validation_failed",
            "answer_validation": {"status": "invalid_citations"},
        }

    monkeypatch.setattr(main, "run_read_only_plan", generate)
    output = tmp_path / "invalid.json"
    result = runner.invoke(
        main.app,
        ["plan", "task", "--evidence-rounds", "1", "--output", str(output)],
    )
    assert result.exit_code == 1
    assert "failed schema or source-citation validation" in result.stdout
    assert "Output limit" not in result.stdout
    assert "unsupported claim" not in result.stdout
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["plan"]["raw_answer"] == "unsupported claim"
    assert payload["status"] == "incomplete"


@pytest.mark.parametrize("rounds", ["0", "3"])
def test_cli_rejects_unbounded_evidence_rounds(monkeypatch, rounds):
    def unexpected(*args, **kwargs):
        raise AssertionError("invalid options must not invoke the model")

    monkeypatch.setattr(main, "run_read_only_plan", unexpected)
    result = runner.invoke(main.app, ["plan", "task", "--evidence-rounds", rounds])
    assert result.exit_code == 2
