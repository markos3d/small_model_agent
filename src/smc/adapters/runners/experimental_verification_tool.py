"""Explicit SMC-only named verification; argv never comes from model arguments."""

import tomllib
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, create_model, field_validator

from smc.adapters.configuration.model import ExecutionConfig
from smc.adapters.git.patch_workspace import GitPatchWorkspace
from smc.application.tool_governor import ToolDefinition
from smc.domain.tool_policy import READ_PHASES


def verification_tool(root: Path, policy: ExecutionConfig) -> ToolDefinition:
    root = root.resolve(strict=True)
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    if project.get("project", {}).get("name") != "smc-runtime":
        raise ValueError("verification_requires_smc_workspace")
    if not policy.enabled or not policy.test_commands:
        raise ValueError("named_verification_not_enabled")

    def validate_name(value: str) -> str:
        if value not in policy.test_commands:
            raise ValueError("unknown_verification_name")
        return value

    parameters = create_model(
        "NamedVerification",
        __config__=ConfigDict(extra="forbid", strict=True),
        __validators__={"known_name": field_validator("name")(validate_name)},
        name=(
            str,
            Field(json_schema_extra={"enum": [str(n) for n in sorted(policy.test_commands)]}),
        ),
    )

    def invoke(arguments: BaseModel) -> dict[str, object]:
        name = arguments.model_dump()["name"]
        if name not in policy.test_commands:
            raise ValueError("unknown_verification_name")
        selected = policy.model_copy(update={"test_commands": {name: policy.test_commands[name]}})
        workspace = GitPatchWorkspace(root, selected)
        with workspace.exclusive():
            return {"results": workspace.verify(), "workspace": str(root)}

    return ToolDefinition(
        "run_verification",
        "Run one operator-configured test/build in the explicitly enabled SMC workspace. "
        "These trusted commands may write build outputs; this is not a shell sandbox.",
        READ_PHASES,
        parameters,
        invoke,
    )
