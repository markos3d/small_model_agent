import json
import sys

import pytest

from smc.adapters.configuration.model import ExecutionConfig
from smc.adapters.runners.patch_verification import run_verification
from smc.adapters.runners.vllm_patch_model import VllmPatchModel
from smc.domain.controlled_patch import (
    ControlledPatch,
    ModelPatchProposal,
    PatchFile,
    patch_digest,
    validate_patch_path,
)


@pytest.mark.parametrize(
    "path",
    [
        "",
        "../secret",
        "/absolute",
        "a\\b",
        "C:/a",
        "a//b",
        ".git/config",
        "a/.SMC/config",
        "a/./b",
        "a:stream",
        "a. ",
        "a\n",
    ],
)
def test_patch_paths_reject_escape_and_metadata(path):
    with pytest.raises(ValueError, match="invalid_patch_path"):
        validate_patch_path(path)


def file(path="src/app.py"):
    return PatchFile(
        path=path,
        before="old",
        after="new",
        before_sha256=patch_digest("old"),
        after_sha256=patch_digest("new"),
    )


def test_patch_preimages_cannot_be_changed_without_matching_hashes():
    value = file().model_dump()
    value["before"] = "tampered"
    with pytest.raises(ValueError, match="invalid_patch_evidence"):
        PatchFile.model_validate(value)


def test_patch_rejects_duplicate_case_aliases():
    with pytest.raises(ValueError, match="duplicate_patch_path"):
        ControlledPatch(
            repository_id="repo",
            commit_sha="a" * 40,
            task="task",
            rationale="Change code.",
            files=(file(), file("src/App.py")),
        )


@pytest.mark.parametrize(
    "commands",
    [{"x": []}, {"x": ["tool.cmd"]}, {"x": ["tool.bat"]}, {"x": ["tool", "\x00"]}, {"": ["tool"]}],
)
def test_test_command_policy_rejects_ambiguous_commands(commands):
    with pytest.raises(ValueError):
        ExecutionConfig(test_commands=commands)


def test_verification_treats_shell_metacharacters_as_literal_arguments(tmp_path):
    policy = ExecutionConfig(
        test_commands={
            "test": (
                sys.executable,
                "-c",
                "import sys; print(sys.argv[1])",
                "a; $(echo secret) & b",
            )
        }
    )
    result = run_verification(tmp_path, policy)[0]
    assert result["status"] == "passed"
    assert result["output"].strip() == "a; $(echo secret) & b"


@pytest.mark.parametrize(
    "code,reason",
    [
        ("import time; time.sleep(30)", "timeout"),
        ("print('x' * 100000)", "output_limit"),
    ],
)
def test_verification_limits_fail_and_stop_remaining_commands(tmp_path, code, reason):
    policy = ExecutionConfig(
        test_timeout_seconds=1,
        test_output_bytes=1024,
        test_commands={
            "first": (sys.executable, "-c", code),
            "second": (sys.executable, "-c", "raise AssertionError('should not run')"),
        },
    )
    results = run_verification(tmp_path, policy)
    assert len(results) == 1
    assert results[0]["status"] == "failed"
    assert results[0]["reason"] == reason
    assert len(results[0]["output"]) <= 1024


def test_patch_transport_keeps_shape_but_validates_string_lengths_locally(monkeypatch):
    content = 'def add(left, right):\r\n\treturn left + right\r\n# "quotes" and \\path\r\n'
    text = json.dumps(
        {
            "rationale": "Preserve valid source text.",
            "files": [{"path": "a.py", "content": content}],
        }
    )
    model = VllmPatchModel("http://localhost:8080", "model", 10)
    calls = []

    def post(path, body):
        calls.append(body)
        return {
            "model": "model",
            "choices": [{"message": {"content": text}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 20, "completion_tokens": 50, "total_tokens": 70},
        }

    monkeypatch.setattr(model, "_post", post)
    schema = ModelPatchProposal.model_json_schema()
    answer = model.structured_answer([], 100, "controlled_patch_proposal_v1", schema)
    wire_schema = calls[0]["response_format"]["json_schema"]["schema"]
    assert "maxLength" not in wire_schema["$defs"]["ProposedFile"]["properties"]["content"]
    assert "minLength" not in wire_schema["properties"]["rationale"]
    assert wire_schema["properties"]["files"]["maxItems"] == 8
    assert wire_schema["required"] == ["rationale", "files"]
    assert wire_schema["additionalProperties"] is False
    assert schema["$defs"]["ProposedFile"]["properties"]["content"]["maxLength"] == 200000
    assert ModelPatchProposal.model_validate_json(answer.text).files[0].content == content
    invalid = json.loads(text)
    invalid["files"][0]["content"] = "x" * 200001
    with pytest.raises(ValueError):
        ModelPatchProposal.model_validate(invalid)


def test_patch_default_reserves_output_for_content_in_both_requests(monkeypatch):
    model = VllmPatchModel("http://localhost:8080", "model", 10)
    calls = []

    def post(path, body):
        calls.append(body)
        if path == "/tokenize":
            return {"count": 20, "max_model_len": 1000}
        return {
            "model": "model",
            "choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 20, "completion_tokens": 2, "total_tokens": 22},
        }

    monkeypatch.setattr(model, "_post", post)
    assert model.count([]) == (20, 1000)
    model.structured_answer([], 100, "controlled_patch_proposal_v1", {})
    assert len(calls) == 2
    assert all(body["chat_template_kwargs"] == {"enable_thinking": False} for body in calls)
