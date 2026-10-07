"""Prepare the six-task quality experiment offline; never invoke a model."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from compare_linked_context import encode as request_bytes
from experimental_tool_loop import digest, prepare, repository_state, write_json
from tokenizers import Tokenizer

from smc.adapters.configuration.yaml_loader import YamlConfigLoader
from smc.adapters.filesystem.guarded_planning_source import GuardedPlanningSource
from smc.adapters.git.repository_metadata import GitRepositoryMetadata
from smc.adapters.persistence.sqlite_artifact_index import SQLiteArtifactIndex
from smc.application.incremental_fingerprints import IncrementalScanPlan
from smc.application.parse_sources import IncrementalSourceParser
from smc.application.prepare_linked_repository_context import prepare_linked_repository_context

ROOT = Path(__file__).resolve().parents[1]
PROJECT = Path("C:/workspace/qwen-worktree")
DOCS = ROOT / "docs/benchmarks/solar-tool-loop/quality-six"
OLD = ROOT / ".smc/experiments/solar-linked-context-20260909-v1"
OLD_TOOLS = ROOT / ".smc/experiments/solar-tool-loop-20260909-v3"
OUTPUT = ROOT / ".smc/experiments/solar-tool-quality-20260910-v1"
TOKENIZER = ROOT / ".smc/tokenizer-audit/provisioned-qwen35.json"
OLD_TASKS = (
    "threshold-inheritance-audit",
    "availability-window-audit",
    "threshold-write-failure-state",
)


def load(path):
    return json.loads(path.read_bytes())


def validate_pairs(frozen, tasks, source):
    """Check treatment isolation and exact source membership, without HTTP."""
    manifest = load(frozen / "freeze.json")
    evidence = []
    for task in tasks:
        task_id = task["task_id"]
        control_path = frozen / f"control-{task_id}.json"
        tools_path = frozen / f"tools-{task_id}.json"
        control, tools = load(control_path), load(tools_path)
        assert control["messages"][:-2] == tools["messages"][:-2]
        assert control["messages"][-1] == tools["messages"][-1]
        assert control["messages"][-1]["content"] == task["prompt"]
        common = {k: v for k, v in tools.items() if k not in {"messages", "tools", "tool_choice"}}
        assert common == {k: v for k, v in control.items() if k != "messages"}
        assert "tools" not in control and "tool_choice" not in control
        assert len(tools["tools"]) == 5
        context = json.loads(control["messages"][0]["content"])
        paths = []
        for item in context["repository_evidence"]:
            assert item["path"] in source
            assert digest(item["content"].encode()) == source[item["path"]]
            paths.append(item["path"])
        assert len(paths) == len(set(paths))
        for mode in ("control", "tools"):
            path = frozen / f"{mode}-{task_id}.json"
            assert digest(path.read_bytes()) == manifest["files"][path.name]
            assert path.stat().st_size <= 1048576
        config = next(t for t in manifest["tasks"] if t["task_id"] == task_id)
        assert config["configuration"]["reuse_read_context"] is False
        assert config["control_configuration"]["reuse_read_context"] is False
        evidence.append(
            {
                "task_id": task_id,
                "cohort": task["cohort"],
                "initial_paths": paths,
                "control_bytes": control_path.stat().st_size,
                "tools_bytes": tools_path.stat().st_size,
                "same_initial_context_prompt_and_generation": True,
            }
        )
    return evidence


def main():
    if OUTPUT.exists():
        raise FileExistsError("new_experiment_directory_required")
    for name in ("freeze.json", "package.json", "validation.json", "tasks.json"):
        if (DOCS / name).exists():
            raise FileExistsError("existing_document_evidence_must_not_be_replaced")
    previous = {
        str(path.relative_to(ROOT)).replace("\\", "/"): digest(path.read_bytes())
        for base in (ROOT / ".smc/experiments", ROOT / "docs/benchmarks")
        for path in base.rglob("*")
        if path.is_file() and DOCS not in path.parents
    }
    state, sources = repository_state(PROJECT)
    assert state["revision"] == "6574cd7c7bc06782aca6427982f6bccce65df740"
    assert state["eligible_files"] == 865
    assert sources == load(OLD_TOOLS / "source-manifest.json")
    old_freeze = load(OLD / "freeze.json")
    assert digest(TOKENIZER.read_bytes()) == old_freeze["tokenizer_sha256"]
    tokenizer = Tokenizer.from_file(str(TOKENIZER))

    def count(text):
        return len(tokenizer.encode(text, add_special_tokens=False).ids)

    config = YamlConfigLoader().load(PROJECT / ".smc/config.yaml")
    repository = GitRepositoryMetadata().describe(PROJECT)
    index = SQLiteArtifactIndex(config.storage.path)
    snapshot = index.load_latest_completed_scan(repository.id)
    assert snapshot is not None
    cached = index.load_latest_completed_parse_results(repository.id)
    parsed = IncrementalSourceParser().run(
        IncrementalScanPlan(snapshot.fingerprints, (), (), ()), (), cached
    )
    source = GuardedPlanningSource(PROJECT, snapshot.fingerprints)
    template = load(OLD / "linked-no-tools-threshold-inheritance-audit.json")
    supporting = json.loads(template["messages"][0]["content"])["supporting_sections"]
    pending, tasks, retrieval = {}, [], []
    for task_id in OLD_TASKS:
        name = f"linked-no-tools-{task_id}.json"
        data = (OLD / name).read_bytes()
        assert digest(data) == old_freeze["requests"][name]
        pending[name] = data
        tasks.append(
            {
                "task_id": task_id,
                "prompt": json.loads(data)["messages"][-1]["content"],
                "cohort": "development" if task_id == OLD_TASKS[0] else "previous_pilot",
            }
        )
    fresh = load(DOCS / "fresh-tasks.json")
    assert len(fresh) == 3
    for task in fresh:
        # Only prompt is consumed by retrieval. Seed suggestions and answer keys are not inputs.
        prompt = task["prompt"]
        args = {
            "maximum_files": 10,
            "maximum_tokens": 131072,
            "output_reserve": 32768,
            "supporting_sections": supporting,
        }
        result = prepare_linked_repository_context(
            prompt, snapshot.artifacts, parsed.relationships, source, count, **args
        )
        repeated = prepare_linked_repository_context(
            prompt, tuple(reversed(snapshot.artifacts)), parsed.relationships, source, count, **args
        )
        assert result == repeated
        body = copy.deepcopy(template)
        body["messages"][0]["content"] = result.text
        body["messages"][-1]["content"] = prompt
        assert sum(count(m["content"]) for m in body["messages"]) <= 98304
        pending[f"linked-no-tools-{task['task_id']}.json"] = request_bytes(body)
        tasks.append({"task_id": task["task_id"], "prompt": prompt, "cohort": "fresh"})
        retrieval.append(
            {
                "task_id": task["task_id"],
                "paths": result.paths,
                "estimated_content_tokens": result.estimated_tokens,
                "exclusions": result.exclusions,
                "deterministic_under_artifact_reversal": True,
            }
        )
    assert len({task["task_id"] for task in tasks}) == 6
    OUTPUT.mkdir(parents=True)
    controls = OUTPUT / "controls"
    controls.mkdir()
    for name, data in pending.items():
        (controls / name).write_bytes(data)
    write_json(
        controls / "freeze.json",
        {
            "repository_revision": state["revision"],
            "endpoint": old_freeze["endpoint"],
            "requests": {name: digest(data) for name, data in pending.items()},
            "tokenizer_sha256": digest(TOKENIZER.read_bytes()),
            "retrieval": retrieval,
        },
    )
    frozen = OUTPUT / "frozen"
    manifest = prepare(PROJECT, controls, frozen, reuse_read_context=False)
    pair_evidence = validate_pairs(frozen, tasks, sources)
    # Put answer keys in the evaluator package only, never in frozen request files.
    expected = load(DOCS / "existing-task-facts.json") + [
        {k: v for k, v in task.items() if k not in {"prompt", "seed_paths"}} for task in fresh
    ]
    assert {t["task_id"] for t in expected} == {t["task_id"] for t in tasks}
    evaluator_sources = {}
    for task in expected:
        for fact in task["expected_facts"]:
            for reference in fact["sources"]:
                path = reference["path"]
                content = (PROJECT / path).read_bytes()
                assert (
                    1
                    <= reference["start_line"]
                    <= reference["end_line"]
                    <= len(content.decode("utf-8").splitlines())
                )
                evaluator_sources[path] = {
                    "raw_bytes_sha256": digest(content),
                    "model_eligible": path in sources,
                }
    schedule, review = [], []
    # Counterbalance first variant in each pair. Review order is fixed separately.
    for position, task in enumerate(tasks):
        modes = ("control", "tools") if position % 2 == 0 else ("tools", "control")
        for mode in modes:
            attempt = len(schedule) + 1
            schedule.append(
                {
                    "attempt": attempt,
                    "task_id": task["task_id"],
                    "mode": mode,
                    "output": f"runs/{attempt:02d}-{task['task_id']}-{mode}",
                    "max_http_requests": 1 if mode == "control" else 8,
                }
            )
        masked_modes = ("tools", "control") if position in (0, 3, 4) else ("control", "tools")
        for label, mode in zip(("A", "B"), masked_modes, strict=True):
            review.append(
                {"label": f"Q{position + 1}-{label}", "task_id": task["task_id"], "mode": mode}
            )
    write_json(DOCS / "tasks.json", tasks)
    write_json(DOCS / "expected-facts.json", expected)
    write_json(DOCS / "evaluator-sources.json", evaluator_sources)
    write_json(DOCS / "schedule.json", schedule)
    write_json(DOCS / "review-map.json", review)
    write_json(DOCS / "freeze.json", manifest)
    authority = {
        "freeze_sha256": digest((frozen / "freeze.json").read_bytes()),
        "endpoint": manifest["endpoint"],
        "allow_dynamic_eligible_source_content": True,
        "allow_named_verification": False,
    }
    write_json(OUTPUT / "authorization-request.json", authority)
    assert repository_state(PROJECT) == (state, sources)
    assert all(digest((ROOT / name).read_bytes()) == sha for name, sha in previous.items())
    write_json(OUTPUT / "previous-artifact-hashes.json", previous)
    write_json(
        DOCS / "validation.json",
        {
            "model_invoked": False,
            "previous_artifacts_unchanged": len(previous),
            "source_manifest_matches_previous": True,
            "source_manifest_count": len(sources),
            "pairs": pair_evidence,
            "retrieval": retrieval,
            "attempts": len(schedule),
            "maximum_http_requests": sum(t["max_http_requests"] for t in schedule),
            "human_scores_created": False,
        },
    )
    package_files = {
        str(path.relative_to(ROOT)).replace("\\", "/"): digest(path.read_bytes())
        for base in (DOCS, controls, frozen)
        for path in base.rglob("*")
        if path.is_file()
    }
    implementation = {
        str(path.relative_to(ROOT)).replace("\\", "/"): digest(path.read_bytes())
        for base in (ROOT / "src/smc", ROOT / "scripts")
        for path in base.rglob("*.py")
    }
    write_json(
        DOCS / "package.json",
        {
            "status": "offline_not_run_awaiting_explicit_approval",
            "frozen_directory": str(frozen),
            "files_sha256": package_files,
            "implementation_sha256": implementation,
            "tokenizer_sha256": digest(TOKENIZER.read_bytes()),
            "previous_artifact_hashes_sha256": digest(
                (OUTPUT / "previous-artifact-hashes.json").read_bytes()
            ),
        },
    )
    print(json.dumps({"output": str(OUTPUT), "attempts": 12, "model_invoked": False}))


if __name__ == "__main__":
    main()
