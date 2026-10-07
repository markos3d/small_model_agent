"""Freeze a separate budget-finalization candidate offline, preserving historical evidence."""

from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path

from experimental_tool_loop import digest, prepare, repository_state, write_json
from run_tool_quality_experiment import preflight, verify_hashes

from smc.application.experimental_tool_runner import BUDGET_PREFIX, GUIDANCE, IDENTITY

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / "docs/benchmarks/solar-tool-loop/quality-six"
DOCS = ROOT / "docs/benchmarks/solar-tool-loop/quality-six-budget-20261006"
OUTPUT = ROOT / ".smc/experiments/solar-tool-quality-budget-20261006-v1"


def load(path):
    return json.loads(path.read_bytes())


def hashes(paths):
    return {p.relative_to(ROOT).as_posix(): digest(p.read_bytes()) for p in sorted(paths)}


def validate_candidate(frozen, old_frozen, tasks, *, base_url=None):
    """Require the budget notice to be the only change to initial tools payloads."""
    current, previous = load(frozen / "freeze.json"), load(old_frozen / "freeze.json")
    expected_endpoint = dict(previous["endpoint"])
    if base_url is not None:
        expected_endpoint["base_url"] = base_url
    if current["endpoint"] != expected_endpoint:
        raise ValueError("candidate_configuration_changed: endpoint")
    for key in ("repository", "tool_limits", "verification", "tasks"):
        if current[key] != previous[key]:
            raise ValueError(f"candidate_configuration_changed: {key}")
    if current["format_identity"] != IDENTITY:
        raise ValueError("candidate_identity_mismatch")
    source = load(frozen / "source-manifest.json")
    evidence = []
    for task in tasks:
        task_id = task["task_id"]
        name = f"control-{task_id}.json"
        if (frozen / name).read_bytes() != (old_frozen / name).read_bytes():
            raise ValueError("control_bytes_changed")
        control = load(frozen / name)
        name = f"tools-{task_id}.json"
        tools, old_tools = load(frozen / name), load(old_frozen / name)
        notice, *messages = tools["messages"]
        if (
            notice["role"] != "system"
            or not notice["content"].startswith(BUDGET_PREFIX)
            or {**tools, "messages": messages} != old_tools
            or messages[:-2] != control["messages"][:-2]
            or messages[-2] != {"role": "system", "content": GUIDANCE}
            or messages[-1] != control["messages"][-1]
            or messages[-1]["content"] != task["prompt"]
        ):
            raise ValueError("unexpected_candidate_payload_change")
        paths = []
        for item in json.loads(control["messages"][0]["content"])["repository_evidence"]:
            if digest(item["content"].encode()) != source.get(item["path"]):
                raise ValueError("initial_source_content_mismatch")
            paths.append(item["path"])
        evidence.append(
            {
                "task_id": task_id,
                "control_byte_identical": True,
                "initial_paths": paths,
                "tools_change_only_budget_notice": True,
            }
        )
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checks-log", type=Path, required=True)
    parser.add_argument("--base-url", required=True)
    args = parser.parse_args()
    if OUTPUT.exists() or (DOCS / "package.json").exists():
        raise FileExistsError("new_candidate_directory_required")
    for name in ("README.md", "protocol.md", "trace-validation.json"):
        if not (DOCS / name).is_file():
            raise ValueError(f"candidate_evidence_required: {name}")
    checks_log = args.checks_log.resolve(strict=True)
    previous_hashes = hashes(
        p
        for base in (ROOT / ".smc/experiments", ROOT / "docs/benchmarks")
        for p in base.rglob("*")
        if p.is_file() and DOCS not in p.parents
    )
    old_package = load(OLD / "package.json")
    old_readiness = load(OLD / "readiness.json")
    verify_hashes(ROOT, old_package["files_sha256"])
    verify_hashes(ROOT, old_readiness["files_sha256"])
    old_frozen = Path(old_package["frozen_directory"])
    old_manifest = load(old_frozen / "freeze.json")
    project = Path(old_manifest["repository"]["root"])
    state, sources = repository_state(project)
    if state != old_manifest["repository"] or sources != load(old_frozen / "source-manifest.json"):
        raise ValueError("historical_repository_changed")
    try:
        preflight(OLD)
    except ValueError as error:
        old_rejection = str(error)
        if not old_rejection.startswith("frozen_file_changed: src/smc/application/"):
            raise
    else:
        raise ValueError("old_freeze_should_reject_candidate")
    OUTPUT.mkdir(parents=True)
    controls = OUTPUT / "controls"
    controls.mkdir()
    # Reuse original controls and retrieval without reading answer keys into requests.
    for path in sorted((old_frozen.parent / "controls").iterdir()):
        if path.is_file():
            if path.name == "freeze.json":
                control_manifest = load(path)
                control_manifest["endpoint"]["base_url"] = args.base_url
                write_json(controls / path.name, control_manifest)
            else:
                (controls / path.name).write_bytes(path.read_bytes())
    frozen = OUTPUT / "frozen"
    manifest = prepare(project, controls, frozen, reuse_read_context=False)
    tasks = load(OLD / "tasks.json")
    pairs = validate_candidate(frozen, old_frozen, tasks, base_url=args.base_url)
    for name in (
        "tasks.json",
        "schedule.json",
        "review-map.json",
        "expected-facts.json",
        "evaluator-sources.json",
        "initial-evidence-coverage.json",
    ):
        with (DOCS / name).open("xb") as stream:
            stream.write((OLD / name).read_bytes())
    clarifications = OLD.parent / "quality-six-live-20260921/reference-clarifications.md"
    with (DOCS / clarifications.name).open("xb") as stream:
        stream.write(clarifications.read_bytes())
    for name, expected in load(DOCS / "evaluator-sources.json").items():
        if digest((project / name).read_bytes()) != expected["raw_bytes_sha256"]:
            raise ValueError("evaluator_source_changed")
    write_json(DOCS / "freeze.json", manifest)
    write_json(
        OUTPUT / "authorization-request.json",
        {
            "freeze_sha256": digest((frozen / "freeze.json").read_bytes()),
            "endpoint": manifest["endpoint"],
            "allow_dynamic_eligible_source_content": True,
            "allow_named_verification": False,
        },
    )
    archive_files = hashes(
        [
            p
            for base in (ROOT / "src", ROOT / "scripts", ROOT / "tests")
            for p in base.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts
        ]
        + [ROOT / "pyproject.toml", ROOT / "uv.lock"]
    )
    archive = DOCS / "candidate-code.zip"
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as bundle:
        for name in archive_files:
            bundle.write(ROOT / name, name)
    with zipfile.ZipFile(archive) as bundle:
        if any(digest(bundle.read(name)) != sha for name, sha in archive_files.items()):
            raise ValueError("archive_hash_mismatch")
    write_json(
        DOCS / "candidate-code-manifest.json",
        {
            "archive_sha256": digest(archive.read_bytes()),
            "files_sha256": archive_files,
        },
    )
    verify_hashes(ROOT, previous_hashes)
    if repository_state(project) != (state, sources):
        raise ValueError("repository_changed_during_preparation")
    write_json(OUTPUT / "previous-artifact-hashes.json", previous_hashes)
    write_json(
        DOCS / "validation.json",
        {
            "status": "offline_only_awaiting_explicit_live_approval",
            "new_model_requests": 0,
            "quality_improvement_demonstrated": False,
            "previous_artifacts_unchanged": len(previous_hashes),
            "old_preflight_rejection": old_rejection,
            "source_files_verified": len(sources),
            "pairs": pairs,
            "archive_files_verified": len(archive_files),
            "all_tasks_previously_measured": True,
            "endpoint_migration": {
                "previous": old_manifest["endpoint"],
                "current": manifest["endpoint"],
                "request_payloads_changed_by_migration": False,
            },
        },
    )
    package_files = hashes(p for base in (DOCS, OUTPUT) for p in base.rglob("*") if p.is_file())
    write_json(
        DOCS / "package.json",
        {
            "status": "offline_not_run_awaiting_explicit_approval",
            "frozen_directory": str(frozen),
            "files_sha256": package_files,
            "implementation_sha256": hashes(
                p for base in (ROOT / "src/smc", ROOT / "scripts") for p in base.rglob("*.py")
            ),
            "dependencies_sha256": hashes([ROOT / "pyproject.toml", ROOT / "uv.lock"]),
        },
    )
    write_json(
        DOCS / "readiness.json",
        {
            "status": "ready_for_explicit_live_approval",
            "new_model_requests": 0,
            "live_authorization_present": False,
            "freeze_sha256": digest((frozen / "freeze.json").read_bytes()),
            "files_sha256": hashes(
                [
                    DOCS / "package.json",
                    checks_log,
                    ROOT / "pyproject.toml",
                    ROOT / "uv.lock",
                ]
            ),
        },
    )
    checked = preflight(DOCS)
    write_json(DOCS / "preflight.json", checked)
    print(json.dumps(checked, indent=2))


if __name__ == "__main__":
    main()
