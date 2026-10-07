"""Freeze or explicitly execute a separate repository tool experiment. Prepare is offline."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from smc.adapters.configuration.yaml_loader import YamlConfigLoader
from smc.adapters.filesystem.guarded_planning_source import GuardedPlanningSource
from smc.adapters.git.repository_metadata import GitRepositoryMetadata
from smc.adapters.persistence.sqlite_artifact_index import SQLiteArtifactIndex
from smc.adapters.runners.experimental_tool_model import ExperimentalToolModel
from smc.adapters.runners.openai_compatible_user_prompt_only_runner import (
    OpenAiCompatibleRunnerEndpointConfiguration,
)
from smc.application.experimental_tool_runner import (
    GUIDANCE,
    IDENTITY,
    ExperimentalToolRunner,
    LoopConfiguration,
    encode,
)
from smc.application.tool_governor import ToolGovernor
from smc.bootstrap import build_runtime_tools
from smc.domain.policies import production_pattern_eligibility
from smc.domain.tool_policy import ToolLimits, ToolPhase

IMPLEMENTATION = (
    "scripts/experimental_tool_loop.py",
    "src/smc/application/experimental_tool_runner.py",
    "src/smc/application/repository_tools.py",
    "src/smc/application/tool_governor.py",
    "src/smc/application/planning_evidence.py",
    "src/smc/domain/tool_policy.py",
    "src/smc/adapters/filesystem/guarded_planning_source.py",
    "src/smc/adapters/filesystem/planning_source.py",
    "src/smc/adapters/filesystem/ignore_rules.py",
    "src/smc/adapters/runners/experimental_tool_model.py",
    "src/smc/adapters/runners/experimental_verification_tool.py",
    "src/smc/adapters/runners/patch_verification.py",
    "src/smc/adapters/git/patch_workspace.py",
    "src/smc/bootstrap.py",
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(encode(value) + "\n")


def implementation():
    root = Path(__file__).resolve().parents[1]
    return {name: digest((root / name).read_bytes()) for name in IMPLEMENTATION}


def repository_state(project):
    project = project.resolve(strict=True)
    config = YamlConfigLoader().load(project / ".smc/config.yaml")
    if config.project.root.resolve() != project:
        raise ValueError("approved_repository_root_mismatch")
    repository = GitRepositoryMetadata().describe(project)
    if not repository.commit_sha or not GitRepositoryMetadata.working_tree_is_clean(project):
        raise ValueError("clean_pinned_target_required")
    snapshot = SQLiteArtifactIndex(config.storage.path).load_latest_completed_scan(repository.id)
    if snapshot is None:
        raise ValueError("scan_required")
    unsafe = {a.path for a in snapshot.artifacts if not production_pattern_eligibility(a).eligible}
    paths = sorted({a.path for a in snapshot.artifacts if a.path not in unsafe})
    source = GuardedPlanningSource(project, snapshot.fingerprints)
    sources = {path: digest(source.read(path).encode("utf-8")) for path in paths}
    return {
        "root": str(project),
        "revision": repository.commit_sha,
        "snapshot_sha256": digest(snapshot.model_dump_json().encode()),
        "source_manifest_sha256": digest(encode(sources).encode()),
        "eligible_files": len(paths),
        "config_sha256": digest((project / ".smc/config.yaml").read_bytes()),
    }, sources


def verification_state(workspace):
    if workspace is None:
        return None
    workspace = workspace.resolve(strict=True)
    config = YamlConfigLoader().load(workspace / ".smc/config.yaml")
    return {"root": str(workspace), "policy": config.execution.model_dump(mode="json")}


def prepare(project, controls, output, verification_workspace=None, reuse_read_context=False):
    if output.exists():
        raise FileExistsError("new_experiment_directory_required")
    state, sources = repository_state(project)
    control_freeze = json.loads((controls / "freeze.json").read_bytes())
    if control_freeze["repository_revision"] != state["revision"]:
        raise ValueError("control_revision_mismatch")
    endpoint = OpenAiCompatibleRunnerEndpointConfiguration.model_validate(
        control_freeze["endpoint"]
    )
    tool_limits = ToolLimits(max_phase_duration_seconds=360)
    files = {}
    tasks = []
    for name, expected in sorted(control_freeze["requests"].items()):
        if not name.startswith("linked-no-tools-"):
            continue
        data = (controls / name).read_bytes()
        if digest(data) != expected:
            raise ValueError("control_request_changed")
        body = json.loads(data)
        if "tools" in body or "tool_choice" in body:
            raise ValueError("tool_free_control_required")
        messages = body["messages"]
        if messages[-2]["role"] != "system" or not messages[-2]["content"].startswith(
            "This experiment provides no tools and no tool execution loop. "
        ):
            raise ValueError("explicit_tool_free_control_required")
        messages[-2] = {"role": "system", "content": GUIDANCE}
        configuration = LoopConfiguration(
            model=body["model"],
            max_tokens=body["max_tokens"],
            enable_thinking=body["chat_template_kwargs"]["enable_thinking"],
            request_timeout_ms=endpoint.request_timeout_ms,
            reuse_read_context=reuse_read_context,
        )
        governor = build_runtime_tools(
            project,
            ToolPhase.ANALYZE,
            repository_only=True,
            limits=tool_limits,
            verification_workspace=verification_workspace,
        )
        runner = ExperimentalToolRunner(ExperimentalToolModel(endpoint), governor, configuration)
        task = name.removeprefix("linked-no-tools-").removesuffix(".json")
        request = runner.initial_request(messages)
        files[f"control-{task}.json"] = data
        files[f"tools-{task}.json"] = (encode(request) + "\n").encode()
        control_configuration = configuration.model_copy(
            update={
                "tools_enabled": False,
                "reuse_read_context": False,
                "limits": configuration.limits.model_copy(update={"max_steps": 1}),
            }
        )
        tasks.append(
            {
                "task_id": task,
                "configuration": configuration.model_dump(mode="json"),
                "control_configuration": control_configuration.model_dump(mode="json"),
            }
        )
    if not tasks:
        raise ValueError("no_tool_free_controls")
    manifest = {
        "format_identity": IDENTITY,
        "status": "offline_not_run",
        "repository": state,
        "endpoint": endpoint.model_dump(mode="json"),
        "tool_limits": tool_limits.model_dump(),
        "verification": verification_state(verification_workspace),
        "tasks": tasks,
        "files": {name: digest(data) for name, data in files.items()},
        "implementation_sha256": implementation(),
        "control_freeze_sha256": digest((controls / "freeze.json").read_bytes()),
        "context_accounting": "exact serialized request bytes; serving template tokens unverified",
        "live_authorization": "required_for_endpoint_initial_messages_and_dynamic_eligible_sources",
    }
    output.mkdir(parents=True)
    for name, data in files.items():
        with (output / name).open("xb") as stream:
            stream.write(data)
    write_json(output / "source-manifest.json", sources)
    write_json(output / "freeze.json", manifest)
    return manifest


def run(frozen, task, output, authorization, *, mode="tools", transport=None):
    if output.exists():
        raise FileExistsError("new_run_directory_required")
    freeze_bytes = (frozen / "freeze.json").read_bytes()
    manifest = json.loads(freeze_bytes)
    if (
        manifest["format_identity"] != IDENTITY
        or manifest["implementation_sha256"] != implementation()
    ):
        raise ValueError("experiment_implementation_changed")
    authority = json.loads(authorization.read_bytes())
    if authority != {
        "freeze_sha256": digest(freeze_bytes),
        "endpoint": manifest["endpoint"],
        "allow_dynamic_eligible_source_content": True,
        "allow_named_verification": manifest["verification"] is not None,
    }:
        raise ValueError("exact_experiment_authorization_required")
    project = Path(manifest["repository"]["root"])
    state, sources = repository_state(project)
    if state != manifest["repository"] or sources != json.loads(
        (frozen / "source-manifest.json").read_bytes()
    ):
        raise ValueError("frozen_repository_changed")
    verification = manifest["verification"]
    verification_root = Path(verification["root"]) if verification else None
    if verification_state(verification_root) != verification:
        raise ValueError("verification_configuration_changed")
    for name, expected in manifest["files"].items():
        if digest((frozen / name).read_bytes()) != expected:
            raise ValueError("frozen_request_changed")
    configuration = LoopConfiguration.model_validate(
        next(
            t["configuration" if mode == "tools" else "control_configuration"]
            for t in manifest["tasks"]
            if t["task_id"] == task
        )
    )
    endpoint = OpenAiCompatibleRunnerEndpointConfiguration.model_validate(manifest["endpoint"])
    model = (
        ExperimentalToolModel(endpoint)
        if transport is None
        else ExperimentalToolModel(endpoint, transport)
    )
    governor = build_runtime_tools(
        project,
        ToolPhase.ANALYZE,
        repository_only=True,
        limits=ToolLimits.model_validate(manifest["tool_limits"]),
        verification_workspace=verification_root,
    )
    if mode == "control":
        governor = ToolGovernor((), limits=ToolLimits.model_validate(manifest["tool_limits"]))
    runner = ExperimentalToolRunner(model, governor, configuration)
    initial_body = (frozen / f"{mode}-{task}.json").read_bytes().decode("utf-8")
    request = json.loads(initial_body)
    if runner.initial_request(request["messages"]) != request:
        raise ValueError("frozen_tool_definitions_changed")
    output.mkdir(parents=True)
    write_json(
        output / "run.json",
        {
            "task_id": task,
            "mode": mode,
            "freeze_sha256": digest(freeze_bytes),
            "endpoint": manifest["endpoint"],
            "authorization_sha256": digest(authorization.read_bytes()),
        },
    )
    with (output / "events.jsonl").open("x", encoding="utf-8", newline="\n") as stream:

        def record(event):
            stream.write(encode(event) + "\n")
            stream.flush()
            os.fsync(stream.fileno())

        result = runner.run(request["messages"], record=record, initial_body=initial_body)
    write_json(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prep = commands.add_parser("prepare")
    prep.add_argument("--project", type=Path, required=True)
    prep.add_argument("--controls", type=Path, required=True)
    prep.add_argument("--output", type=Path, required=True)
    prep.add_argument("--verification-workspace", type=Path)
    prep.add_argument("--reuse-read-context", action="store_true")
    execute = commands.add_parser("run")
    execute.add_argument("--frozen", type=Path, required=True)
    execute.add_argument("--task", required=True)
    execute.add_argument("--output", type=Path, required=True)
    execute.add_argument("--authorization", type=Path, required=True)
    execute.add_argument("--mode", choices=("tools", "control"), default="tools")
    args = vars(parser.parse_args())
    command = args.pop("command")
    result = prepare(**args) if command == "prepare" else run(**args)
    print(json.dumps({"status": result.get("status", result.get("termination"))}))


if __name__ == "__main__":
    main()
