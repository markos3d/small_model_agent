import json
import subprocess
import sys
from datetime import UTC, datetime, timedelta

import pytest
from typer.testing import CliRunner

from smc.adapters.configuration.model import ExecutionConfig
from smc.adapters.git.patch_workspace import GitPatchWorkspace
from smc.adapters.persistence.sqlite_runtime_sessions import SQLiteRuntimeSessions
from smc.application.controlled_execution import (
    ControlledExecution,
    PatchFailure,
    prepare_controlled_patch,
)
from smc.application.generate_controlled_patch import generate_controlled_patch
from smc.application.plan_repository_task import PlanningAnswer
from smc.cli.main import app
from smc.domain.controlled_patch import ModelPatchProposal


def git(root, *args):
    return subprocess.run(
        ["git", "-C", str(root), *args],
        check=True,
        capture_output=True,
        timeout=5,
    ).stdout


@pytest.fixture
def repository(tmp_path):
    git(tmp_path, "init", "--quiet")
    git(tmp_path, "config", "user.name", "Patch Test")
    git(tmp_path, "config", "user.email", "patch@example.invalid")
    git(tmp_path, "config", "core.autocrlf", "false")
    (tmp_path / "first.py").write_bytes(b"value = 1\r\n")
    (tmp_path / "second.py").write_bytes(b"value = 2")
    git(tmp_path, "add", "first.py", "second.py")
    git(tmp_path, "commit", "--quiet", "-m", "Fixture")
    (tmp_path / ".smc").mkdir()
    (tmp_path / ".smc/config.yaml").write_text("schema_version: 1\n", encoding="utf-8")
    return tmp_path


def prepared(repository, *, workspace=None, two_files=False, enabled=True):
    workspace = workspace or GitPatchWorkspace(repository)
    originals = {"first.py": workspace.read("first.py")}
    files = [{"path": "first.py", "content": "value = 10\r\n"}]
    if two_files:
        originals["second.py"] = workspace.read("second.py")
        files.append({"path": "second.py", "content": "value = 20"})
    patch = prepare_controlled_patch(
        workspace,
        "Change the values",
        originals,
        ModelPatchProposal.model_validate(
            {"rationale": "Change only the specified values.", "files": files}
        ),
    )
    store = SQLiteRuntimeSessions(repository)
    execution = ControlledExecution(workspace, store, enabled=enabled)
    return workspace, store, execution, execution.prepare(patch)


def test_preview_apply_and_rollback_preserve_exact_bytes_and_head(repository):
    head = git(repository, "rev-parse", "HEAD")
    _, store, execution, session = prepared(repository, two_files=True)
    assert (repository / "first.py").read_bytes() == b"value = 1\r\n"
    assert "No newline at end of file" in session.artifact["diff"]
    assert session.artifact["source_modified"] is False
    applied = execution.apply(session.id)
    assert applied.artifact["state"] == "applied"
    assert (repository / "first.py").read_bytes() == b"value = 10\r\n"
    assert store.expire(datetime.now(UTC) + timedelta(days=100)) == 0
    result = ControlledExecution(GitPatchWorkspace(repository), store).rollback(session.id)
    assert result.artifact["state"] == "rolled_back"
    assert (repository / "first.py").read_bytes() == b"value = 1\r\n"
    assert (repository / "second.py").read_bytes() == b"value = 2"
    assert git(repository, "rev-parse", "HEAD") == head
    assert store.expire(datetime.now(UTC) + timedelta(days=100)) == 1


def test_disabled_execution_does_not_touch_source_or_session(repository):
    _, store, execution, session = prepared(repository, enabled=False)
    with pytest.raises(PatchFailure, match="execution_disabled"):
        execution.apply(session.id)
    assert store.get(session.id) == session
    assert (repository / "first.py").read_bytes() == b"value = 1\r\n"


def test_dirty_worktree_is_rejected_before_prepare_and_apply(repository):
    workspace, store, execution, session = prepared(repository)
    (repository / "second.py").write_text("user edit", encoding="utf-8")
    with pytest.raises(PatchFailure, match="clean_worktree_required"):
        execution.apply(session.id)
    with pytest.raises(PatchFailure, match="clean_worktree_required"):
        prepared(repository, workspace=workspace)
    assert store.get(session.id) == session
    assert (repository / "second.py").read_text() == "user edit"


def test_untracked_and_binary_files_cannot_be_patch_inputs(repository):
    workspace = GitPatchWorkspace(repository)
    (repository / "untracked.py").write_text("x", encoding="utf-8")
    with pytest.raises(PatchFailure, match="tracked_patch_file_required"):
        workspace.read("untracked.py")
    (repository / "first.py").write_bytes(b"binary\x00content")
    with pytest.raises(PatchFailure, match="unsupported_patch_content"):
        workspace.read("first.py")


def test_project_lock_serializes_independent_executors(repository):
    workspace, _, execution, session = prepared(repository)
    with workspace.exclusive(), pytest.raises(PatchFailure, match="execution_busy"):
        execution.apply(session.id)
    assert execution.apply(session.id).artifact["state"] == "applied"


def test_later_user_edit_blocks_all_rollback_writes(repository):
    _, _, execution, session = prepared(repository, two_files=True)
    execution.apply(session.id)
    (repository / "first.py").write_bytes(b"user edit\n")
    result = execution.rollback(session.id)
    assert result.artifact["state"] == "recovery_required"
    assert (repository / "first.py").read_bytes() == b"user edit\n"
    assert (repository / "second.py").read_bytes() == b"value = 20"


def test_partial_apply_failure_restores_already_written_files(repository, monkeypatch):
    workspace, _, execution, session = prepared(repository, two_files=True)
    real_replace = workspace.replace
    calls = 0

    def fail_second(path, expected, content):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("injected write failure")
        real_replace(path, expected, content)

    monkeypatch.setattr(workspace, "replace", fail_second)
    result = execution.apply(session.id)
    assert result.artifact["state"] == "rolled_back"
    assert result.phase == "failed"
    assert (repository / "first.py").read_bytes() == b"value = 1\r\n"
    assert (repository / "second.py").read_bytes() == b"value = 2"


def test_crash_journal_is_retained_and_recoverable(repository, monkeypatch):
    class Crash(BaseException):
        pass

    workspace, store, execution, session = prepared(repository, two_files=True)
    real_replace = workspace.replace

    def crash_after_first(path, expected, content):
        real_replace(path, expected, content)
        raise Crash()

    monkeypatch.setattr(workspace, "replace", crash_after_first)
    with pytest.raises(Crash):
        execution.apply(session.id)
    assert store.get(session.id).artifact["state"] == "applying"
    assert store.expire(datetime.now(UTC) + timedelta(days=100)) == 0
    recovered = ControlledExecution(GitPatchWorkspace(repository), store).rollback(session.id)
    assert recovered.artifact["state"] == "rolled_back"
    assert (repository / "first.py").read_bytes() == b"value = 1\r\n"


@pytest.mark.parametrize("exit_code", [0, 7])
def test_configured_tests_are_captured_and_failure_rolls_back(repository, exit_code):
    policy = ExecutionConfig(
        test_commands={
            "check": (
                sys.executable,
                "-c",
                f"print('verification output'); raise SystemExit({exit_code})",
            ),
        }
    )
    workspace = GitPatchWorkspace(repository, policy)
    _, _, execution, session = prepared(repository, workspace=workspace)
    result = execution.apply(session.id)
    test = result.artifact["tests"][0]
    assert test["exit_code"] == exit_code
    assert "verification output" in test["output"]
    assert result.artifact["state"] == ("applied" if exit_code == 0 else "rolled_back")
    if exit_code:
        assert (repository / "first.py").read_bytes() == b"value = 1\r\n"


def test_test_command_rewriting_source_is_not_reported_as_verified(repository):
    policy = ExecutionConfig(
        test_commands={
            "check": (
                sys.executable,
                "-c",
                "from pathlib import Path; Path('first.py').write_text('oops')",
            ),
        }
    )
    _, _, execution, session = prepared(repository, workspace=GitPatchWorkspace(repository, policy))
    result = execution.apply(session.id)
    assert result.artifact["state"] == "recovery_required"
    assert result.artifact["tests"][-1]["reason"] == "verification_changed_patch"
    assert (repository / "first.py").read_text() == "oops"


def test_finalization_releases_retention_and_reapplication_is_rejected(repository):
    _, store, execution, session = prepared(repository)
    execution.apply(session.id)
    with pytest.raises(PatchFailure, match="patch_not_prepared"):
        execution.apply(session.id)
    execution.finalize(session.id)
    with pytest.raises(PatchFailure, match="patch_not_applied"):
        execution.rollback(session.id)
    assert store.expire(datetime.now(UTC) + timedelta(days=100)) == 1
    assert (repository / "first.py").read_bytes() == b"value = 10\r\n"


def test_repository_head_change_invalidates_prepared_session(repository):
    _, store, execution, session = prepared(repository)
    git(repository, "commit", "--quiet", "--allow-empty", "-m", "New HEAD")
    with pytest.raises(PatchFailure, match="repository_changed"):
        execution.apply(session.id)
    assert store.get(session.id) == session


def test_out_of_scope_model_proposal_is_rejected(repository):
    workspace = GitPatchWorkspace(repository)
    proposal = ModelPatchProposal.model_validate(
        {
            "rationale": "Attempt an unrelated file change.",
            "files": [{"path": "second.py", "content": "oops"}],
        }
    )
    with pytest.raises(PatchFailure, match="proposal_outside_scope"):
        prepare_controlled_patch(
            workspace, "task", {"first.py": workspace.read("first.py")}, proposal
        )


def test_tests_changing_other_files_are_reported_without_overwriting_them(repository):
    policy = ExecutionConfig(
        test_commands={
            "check": (
                sys.executable,
                "-c",
                "from pathlib import Path; Path('second.py').write_text('side effect')",
            )
        }
    )
    _, _, execution, session = prepared(repository, workspace=GitPatchWorkspace(repository, policy))
    result = execution.apply(session.id)
    assert result.artifact["state"] == "rolled_back"
    assert result.artifact["source_modified"] is True
    assert result.artifact["tests"][-1]["reason"] == "verification_outside_scope"
    assert result.artifact["tests"][-1]["paths"] == ["second.py"]
    assert (repository / "first.py").read_bytes() == b"value = 1\r\n"
    assert (repository / "second.py").read_text() == "side effect"


def test_test_command_index_changes_are_reported_and_not_silently_undone(repository):
    policy = ExecutionConfig(test_commands={"check": ("git", "add", "first.py")})
    _, _, execution, session = prepared(repository, workspace=GitPatchWorkspace(repository, policy))
    result = execution.apply(session.id)
    assert result.artifact["verification"] == "failed"
    assert result.artifact["tests"][-1]["reason"] == "verification_changed_index"
    assert result.artifact["source_modified"] is True
    assert git(repository, "diff", "--cached", "--name-only").strip() == b"first.py"


def test_finalize_after_operator_commit_keeps_source_and_releases_journal(repository):
    _, store, execution, session = prepared(repository)
    execution.apply(session.id)
    git(repository, "add", "first.py")
    git(repository, "commit", "--quiet", "-m", "Operator accepts change")
    assert execution.finalize(session.id).artifact["state"] == "finalized"
    assert store.expire(datetime.now(UTC) + timedelta(days=100)) == 1


def test_session_write_failure_after_source_mutation_keeps_recovery_evidence(
    repository, monkeypatch
):
    _, store, execution, session = prepared(repository)
    original_update = store.update

    def fail_applied(changed):
        if changed.artifact["state"] == "applied":
            raise OSError("injected journal failure")
        original_update(changed)

    monkeypatch.setattr(store, "update", fail_applied)
    with pytest.raises(OSError, match="journal failure"):
        execution.apply(session.id)
    retained = store.get(session.id)
    assert retained.artifact["state"] == "applying"
    assert retained.artifact["patch"]["files"][0]["before"] == "value = 1\r\n"
    assert store.expire(datetime.now(UTC) + timedelta(days=100)) == 0
    assert execution.rollback(session.id).artifact["state"] == "rolled_back"


def test_expired_prepared_patch_does_not_write(repository):
    _, store, execution, session = prepared(repository)
    expired = session.model_copy(
        update={
            "revision": session.revision + 1,
            "created_at": datetime.now(UTC) - timedelta(days=4),
            "expires_at": datetime.now(UTC) - timedelta(days=1),
        }
    )
    store.update(expired)
    with pytest.raises(PatchFailure, match="patch_not_prepared"):
        execution.apply(session.id)
    assert (repository / "first.py").read_bytes() == b"value = 1\r\n"


def test_hardlinks_cannot_be_written_as_patch_targets(repository):
    import os

    os.link(repository / "first.py", repository / ".smc/alias.py")
    with pytest.raises(PatchFailure, match="regular_patch_file_required"):
        GitPatchWorkspace(repository).read("first.py")


def test_symbolic_link_targets_are_rejected(repository):
    target = repository / ".smc/target.py"
    target.write_text("target", encoding="utf-8")
    link = repository / "link.py"
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("symlinks are unavailable")
    with pytest.raises(PatchFailure, match="linked_patch_path"):
        GitPatchWorkspace(repository).read("link.py")


class Model:
    def __init__(self, *, count=20, finish="stop"):
        self.tokens, self.finish, self.calls = count, finish, []

    def count(self, messages):
        self.calls.append(messages)
        return self.tokens, 1000

    def structured_answer(self, messages, maximum_output, schema_name, schema):
        self.calls.append(messages)
        assert schema_name == "controlled_patch_proposal_v1"
        assert "content" in schema["$defs"]["ProposedFile"]["properties"]
        return PlanningAnswer(
            json.dumps(
                {
                    "rationale": "Change the one requested value.",
                    "files": [{"path": "first.py", "content": "value = 10\r\n"}],
                }
            ),
            self.finish,
            self.tokens,
            50,
        )


def test_model_generation_counts_exact_prompt_and_never_writes(repository):
    workspace, model = GitPatchWorkspace(repository), Model()
    patch, evidence = generate_controlled_patch(
        workspace,
        model,
        "Update the value",
        {"first.py": workspace.read("first.py")},
        "Use the project's conventions.",
        maximum_tokens=1000,
        maximum_output=100,
    )
    assert model.calls[0] == model.calls[1]
    assert "Use the project's conventions." in model.calls[0][1]["content"]
    prompt = json.loads(model.calls[0][1]["content"])
    assert prompt["response_schema"]["required"] == ["rationale", "files"]
    assert patch.files[0].before == "value = 1\r\n"
    assert evidence["prompt_tokens"] == 20
    assert (repository / "first.py").read_bytes() == b"value = 1\r\n"


def test_nonconforming_live_response_is_rejected_without_normalization(repository, monkeypatch):
    workspace, model = GitPatchWorkspace(repository), Model()
    wrong_shape = json.dumps(
        {
            "explanation": "Correct the arithmetic.",
            "files": {"first.py": "value = 10\r\n"},
        }
    )
    monkeypatch.setattr(
        model, "structured_answer", lambda *args: PlanningAnswer(wrong_shape, "stop", 20, 50)
    )
    with pytest.raises(PatchFailure, match="invalid_patch_proposal"):
        generate_controlled_patch(
            workspace,
            model,
            "Update the value",
            {"first.py": workspace.read("first.py")},
            "",
            maximum_tokens=1000,
            maximum_output=100,
        )
    assert (repository / "first.py").read_bytes() == b"value = 1\r\n"


@pytest.mark.parametrize(
    "model,reason",
    [
        (Model(count=950), "patch_context_over_budget"),
        (Model(finish="length"), "incomplete_patch_proposal"),
    ],
)
def test_model_budget_and_truncation_fail_closed(repository, model, reason):
    workspace = GitPatchWorkspace(repository)
    with pytest.raises(PatchFailure, match=reason):
        generate_controlled_patch(
            workspace,
            model,
            "Update the value",
            {"first.py": workspace.read("first.py")},
            "",
            maximum_tokens=1000,
            maximum_output=100,
        )
    assert (repository / "first.py").read_bytes() == b"value = 1\r\n"


def test_truncated_patch_reports_budget_without_exposing_source(repository):
    workspace = GitPatchWorkspace(repository)
    with pytest.raises(PatchFailure) as failure:
        generate_controlled_patch(
            workspace,
            Model(finish="length"),
            "Update the value",
            {"first.py": workspace.read("first.py")},
            "",
            maximum_tokens=1000,
            maximum_output=100,
        )
    message = str(failure.value)
    assert "incomplete_patch_proposal" in message
    assert "finish_reason=length" in message
    assert "generated_tokens=50" in message
    assert "maximum_output=100" in message
    assert "value =" not in message
    assert (repository / "first.py").read_bytes() == b"value = 1\r\n"


def test_cli_offline_preview_explicit_apply_review_and_rollback(repository):
    proposal = repository / ".smc/proposal.json"
    proposal.write_text(
        json.dumps(
            {
                "rationale": "Change one value only.",
                "files": [
                    {"path": "first.py", "content": "value = 10\r\n"},
                ],
            }
        ),
        encoding="utf-8",
    )
    runner = CliRunner()
    result = runner.invoke(
        app,
        [
            "execute",
            "Update value",
            "--allow-path",
            "first.py",
            "--proposal",
            str(proposal),
            "--project",
            str(repository),
            "--format",
            "json",
        ],
    )
    assert result.exit_code == 0, result.output
    session_id = json.loads(result.output)["session"]["id"]
    common = [session_id, "--project", str(repository), "--format", "json"]
    disabled = runner.invoke(app, ["patches", "apply", *common])
    assert disabled.exit_code == 6
    assert json.loads(disabled.output)["reason"] == "execution_disabled"
    (repository / ".smc/config.yaml").write_text(
        "schema_version: 1\nexecution:\n  enabled: true\n", encoding="utf-8"
    )
    applied = runner.invoke(app, ["patches", "apply", *common])
    assert applied.exit_code == 0, applied.output
    review = runner.invoke(app, ["review", session_id, "--project", str(repository)])
    assert "Patch state: applied" in review.output
    assert "+value = 10" in review.output
    assert runner.invoke(app, ["patches", "rollback", *common]).exit_code == 0
    assert (repository / "first.py").read_bytes() == b"value = 1\r\n"
