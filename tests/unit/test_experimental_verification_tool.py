import subprocess
import sys

import pytest

from smc.adapters.configuration.model import ExecutionConfig
from smc.adapters.runners.experimental_verification_tool import verification_tool
from smc.application.tool_governor import ToolGovernor, ToolPolicyFailure


@pytest.fixture
def workspace(tmp_path):
    subprocess.run(["git", "init", str(tmp_path)], check=True, capture_output=True)
    (tmp_path / "pyproject.toml").write_text('[project]\nname="smc-runtime"\n', encoding="utf-8")
    return tmp_path


def policy(**kwargs):
    return ExecutionConfig(
        enabled=True, test_commands={"smoke": (sys.executable, "-c", "print('verified')")}, **kwargs
    )


def test_named_verification_runs_configured_argv_and_records_output(workspace):
    governor = ToolGovernor((verification_tool(workspace, policy()),))
    schema = governor.visible_tools()[0]["parameters"]
    assert schema["properties"]["name"]["enum"] == ["smoke"]
    result = governor.call("run_verification", {"name": "smoke"})
    assert result["results"][0]["status"] == "passed"
    assert result["results"][0]["output"].strip() == "verified"
    assert result["results"][0]["argv"] == list(policy().test_commands["smoke"])


@pytest.mark.parametrize(
    "arguments", [{"name": "smoke;whoami"}, {"name": "smoke", "argv": ["whoami"]}]
)
def test_model_cannot_supply_commands(workspace, monkeypatch, arguments):
    def no_execution(*args):
        raise AssertionError("must not run")

    monkeypatch.setattr("smc.adapters.git.patch_workspace.GitPatchWorkspace.verify", no_execution)
    governor = ToolGovernor((verification_tool(workspace, policy()),))
    with pytest.raises(ToolPolicyFailure, match="invalid_arguments"):
        governor.call("run_verification", arguments)
    assert not (workspace / ".smc").exists()


def test_disabled_policy_and_non_smc_target_are_refused(workspace):
    with pytest.raises(ValueError, match="not_enabled"):
        verification_tool(workspace, ExecutionConfig())
    (workspace / "pyproject.toml").write_text('[project]\nname="solar"\n')
    with pytest.raises(ValueError, match="requires_smc"):
        verification_tool(workspace, policy())


def test_command_failure_is_retained_as_tool_data(workspace):
    failed = ExecutionConfig(
        enabled=True, test_commands={"check": (sys.executable, "-c", "raise SystemExit(3)")}
    )
    result = ToolGovernor((verification_tool(workspace, failed),)).call(
        "run_verification", {"name": "check"}
    )
    assert result["results"][0]["exit_code"] == 3
    assert result["results"][0]["status"] == "failed"
