"""Check a frozen quality package offline, or execute its schedule once with authorization."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path, PurePosixPath

from experimental_tool_loop import digest, implementation, repository_state, run, write_json

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PACKAGE = ROOT / "docs/benchmarks/solar-tool-loop/quality-six"
STOP_REASONS = {"transport_failed", "http_error"}


def load(path):
    return json.loads(path.read_bytes())


def contained(root, name):
    """Accept canonical relative paths and reject filesystem redirects."""
    relative = PurePosixPath(name)
    if (
        not name
        or relative.is_absolute()
        or ".." in relative.parts
        or "\\" in name
        or ":" in name
        or str(relative) != name
    ):
        raise ValueError("noncanonical_package_path")
    root = root.resolve(strict=True)
    path = root
    for part in relative.parts:
        path /= part
        if path.is_symlink() or path.is_junction():
            raise ValueError("redirected_package_path")
    if not path.resolve().is_relative_to(root):
        raise ValueError("package_path_outside_root")
    return path


def verify_hashes(root, hashes):
    for name, expected in hashes.items():
        if digest(contained(root, name).read_bytes()) != expected:
            raise ValueError(f"frozen_file_changed: {name}")


def validate_schedule(tasks, schedule, manifest):
    """Require exactly one counterbalanced pair per task, in the frozen task order."""
    ids = [task["task_id"] for task in tasks]
    configurations = {task["task_id"]: task for task in manifest["tasks"]}
    if not ids or len(set(ids)) != len(ids) or set(ids) != set(configurations):
        raise ValueError("schedule_task_mismatch")
    expected = []
    for position, task_id in enumerate(ids):
        modes = ("control", "tools") if position % 2 == 0 else ("tools", "control")
        for mode in modes:
            config = configurations[task_id][
                "configuration" if mode == "tools" else "control_configuration"
            ]
            if config["reuse_read_context"] or config["tools_enabled"] != (mode == "tools"):
                raise ValueError("quality_treatment_changed")
            maximum = 8 if mode == "tools" else 1
            if config["limits"]["max_steps"] != maximum:
                raise ValueError("quality_step_limit_changed")
            attempt = len(expected) + 1
            expected.append(
                {
                    "attempt": attempt,
                    "task_id": task_id,
                    "mode": mode,
                    "output": f"runs/{attempt:02d}-{task_id}-{mode}",
                    "max_http_requests": maximum,
                }
            )
    if schedule != expected:
        raise ValueError("invalid_quality_schedule")


def preflight(package, *, root=ROOT):
    """Read and verify evidence only. No transport, authorization creation or output writes."""
    package = package.resolve(strict=True)
    bundle = load(package / "package.json")
    readiness = load(package / "readiness.json")
    verify_hashes(root, readiness["files_sha256"])
    for hashes in (
        bundle["files_sha256"],
        bundle["implementation_sha256"],
    ):
        verify_hashes(root, hashes)
    # The requested package, rather than another package's evidence, must be bound.
    for path, hashes in (
        (package / "package.json", readiness["files_sha256"]),
        (package / "schedule.json", bundle["files_sha256"]),
        (package / "tasks.json", bundle["files_sha256"]),
    ):
        name = path.relative_to(root.resolve()).as_posix()
        if hashes.get(name) != digest(path.read_bytes()):
            raise ValueError("unbound_quality_package")
    frozen = Path(bundle["frozen_directory"]).resolve(strict=True)
    frozen_name = (frozen / "freeze.json").relative_to(root.resolve()).as_posix()
    freeze_sha = digest((frozen / "freeze.json").read_bytes())
    if (
        bundle["files_sha256"].get(frozen_name) != freeze_sha
        or readiness["freeze_sha256"] != freeze_sha
    ):
        raise ValueError("quality_freeze_mismatch")
    manifest = load(frozen / "freeze.json")
    if manifest["implementation_sha256"] != implementation():
        raise ValueError("experiment_implementation_changed")
    if manifest["verification"] is not None:
        raise ValueError("quality_verification_not_allowed")
    verify_hashes(frozen, manifest["files"])
    state, sources = repository_state(Path(manifest["repository"]["root"]))
    if state != manifest["repository"] or sources != load(frozen / "source-manifest.json"):
        raise ValueError("frozen_repository_changed")
    tasks, schedule = load(package / "tasks.json"), load(package / "schedule.json")
    validate_schedule(tasks, schedule, manifest)
    base = frozen.parent
    outputs = [contained(base, item["output"]) for item in schedule]
    return {
        "status": "offline_verified",
        "package_sha256": digest((package / "package.json").read_bytes()),
        "readiness_sha256": digest((package / "readiness.json").read_bytes()),
        "schedule_sha256": digest((package / "schedule.json").read_bytes()),
        "freeze_sha256": freeze_sha,
        "orchestrator_sha256": digest(Path(__file__).read_bytes()),
        "frozen_directory": str(frozen),
        "attempts": len(schedule),
        "maximum_http_requests": sum(item["max_http_requests"] for item in schedule),
        "source_files_verified": len(sources),
        "existing_attempts": [
            item["attempt"] for item, path in zip(schedule, outputs, strict=True) if path.exists()
        ],
        "execution_started": (base / "schedule-execution").exists(),
        "new_model_requests": 0,
    }


def execute(package, authorization, *, root=ROOT):
    checked = preflight(package, root=root)
    frozen = Path(checked["frozen_directory"])
    base = frozen.parent
    manifest = load(frozen / "freeze.json")
    authority_bytes = authorization.read_bytes()
    if json.loads(authority_bytes) != {
        "freeze_sha256": checked["freeze_sha256"],
        "endpoint": manifest["endpoint"],
        "allow_dynamic_eligible_source_content": True,
        "allow_named_verification": False,
    }:
        raise ValueError("exact_experiment_authorization_required")
    if checked["existing_attempts"] or checked["execution_started"]:
        raise FileExistsError("quality_schedule_already_started_no_automatic_retry")
    schedule = load(package / "schedule.json")
    execution = contained(base, "schedule-execution")
    # Exclusive persistent claim: simultaneous launches and interrupted runs cannot retry.
    execution.mkdir()
    write_json(
        execution / "execution.json",
        {**checked, "authorization_sha256": digest(authority_bytes), "status": "started"},
    )
    # Use the exact checked authorization bytes for every attempt.
    with (execution / "authorization.json").open("xb") as stream:
        stream.write(authority_bytes)
        stream.flush()
        os.fsync(stream.fileno())
    summary = {"status": "running", "attempts": [], "unmeasured": []}
    started = set()
    try:
        with (execution / "events.jsonl").open("x", encoding="utf-8", newline="\n") as stream:

            def record(event):
                stream.write(json.dumps(event, sort_keys=True) + "\n")
                stream.flush()
                os.fsync(stream.fileno())

            for item in schedule:
                current = preflight(package, root=root)
                for key in (
                    "package_sha256",
                    "readiness_sha256",
                    "schedule_sha256",
                    "freeze_sha256",
                    "orchestrator_sha256",
                ):
                    if current[key] != checked[key]:
                        raise ValueError("quality_package_changed_during_execution")
                record({"event": "attempt_started", **item})
                started.add(item["attempt"])
                result = run(
                    frozen,
                    item["task_id"],
                    contained(base, item["output"]),
                    execution / "authorization.json",
                    mode=item["mode"],
                )
                evidence = {
                    **item,
                    "termination": result["termination"],
                    "result_sha256": digest((base / item["output"] / "result.json").read_bytes()),
                }
                summary["attempts"].append(evidence)
                record({"event": "attempt_finished", **evidence})
                if result["termination"] in STOP_REASONS:
                    summary["status"] = "stopped_transport"
                    break
            else:
                summary["status"] = "executed_awaiting_quality_evaluation"
    except BaseException as error:
        summary["status"] = (
            "interrupted" if isinstance(error, KeyboardInterrupt) else "stopped_error"
        )
        # Keep arbitrary exception text (which can contain source/transport data) out of reports.
        summary["error_type"] = type(error).__name__
        raise
    finally:
        summary["unmeasured"] = [item for item in schedule if item["attempt"] not in started]
        finished = {item["attempt"] for item in summary["attempts"]}
        summary["incomplete_attempts"] = sorted(started - finished)
        write_json(execution / "summary.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "run"):
        command = commands.add_parser(name)
        command.add_argument("--package", type=Path, default=DEFAULT_PACKAGE)
        if name == "run":
            command.add_argument("--authorization", type=Path, required=True)
    args = parser.parse_args()
    result = (
        preflight(args.package)
        if args.command == "check"
        else execute(args.package, args.authorization)
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return (
        0 if result["status"] in {"offline_verified", "executed_awaiting_quality_evaluation"} else 1
    )


if __name__ == "__main__":
    raise SystemExit(main())
