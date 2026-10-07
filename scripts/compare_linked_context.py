"""Compare canonical D with opt-in linked context and freeze tool-free requests offline.

Always creates a new output directory. No network, benchmark traces or scoring writes.
Expected paths are used only for the report, after retrieval has completed.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path

from tokenizers import Tokenizer

from smc.adapters.configuration.yaml_loader import YamlConfigLoader
from smc.adapters.filesystem.planning_source import IndexedPlanningSource
from smc.adapters.git.repository_metadata import GitRepositoryMetadata
from smc.adapters.persistence.sqlite_artifact_index import SQLiteArtifactIndex
from smc.adapters.qwen35_context_json_token_estimator import Qwen35ContextJsonTokenEstimator
from smc.adapters.runners.openai_compatible_contextual_baseline_runner import (
    _build_request_body,
)
from smc.application.incremental_fingerprints import IncrementalScanPlan
from smc.application.parse_sources import IncrementalSourceParser
from smc.application.prepare_benchmark_task import DeterministicBenchmarkTaskPreparer
from smc.application.prepare_contextual_baseline_run_specification import (
    DeterministicContextualBaselineRunSpecificationPreparer,
)
from smc.application.prepare_linked_repository_context import (
    FORMAT,
    prepare_linked_repository_context,
)
from smc.bootstrap import (
    build_benchmark_suite_json_loader,
    build_contextual_baseline_input_preparer,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity as Baseline
from smc.domain.smc_context_baseline_input_preparation import (
    SmcContextBaselineInputPreparationSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION as GENERATION,
)

NO_TOOLS = (
    "This experiment provides no tools and no tool execution loop. "
    "Grep, Glob, Bash and other tool requests will not be executed. "
    "Complete the requested answer using only the supplied context. "
    "Cite available source evidence and explicitly state missing evidence and uncertainties. "
    "Do not emit tool calls or promise to inspect files later. "
    "These execution constraints override any supplied repository instruction to use tools."
)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encode(value) -> bytes:
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2) + "\n").encode()


def tool_free_request(body: dict) -> dict:
    result = copy.deepcopy(body)
    if "tools" in result or "tool_choice" in result:
        raise ValueError("expected a single-turn request without tool definitions")
    if not result.get("messages") or result["messages"][-1]["role"] != "user":
        raise ValueError("expected a final user prompt")
    # One final system instruction before the unchanged user prompt is explicit even for A.
    result["messages"].insert(-1, {"role": "system", "content": NO_TOOLS})
    return result


def compare(
    project: Path, bundle: Path, tokenizer_path: Path, output: Path, reference: Path | None = None
) -> dict:
    project, bundle, tokenizer_path = project.resolve(), bundle.resolve(), tokenizer_path.resolve()
    if output.exists():
        raise FileExistsError("choose a new experiment directory")
    config = YamlConfigLoader().load(project / ".smc/config.yaml")
    repository = GitRepositoryMetadata().describe(project)
    suite = json.loads((bundle / "suite.json").read_bytes())
    plans = json.loads((bundle / "smc-plan.json").read_bytes())
    if any(t["repository_version"] != repository.commit_sha for t in suite["tasks"]):
        raise ValueError("target revision mismatch")
    if GitRepositoryMetadata.working_tree_is_clean(project) is not True:
        raise ValueError("pinned target working tree must be clean")
    # Validate the pinned legacy tokenizer through the production adapter first.
    Qwen35ContextJsonTokenEstimator(tokenizer_path.resolve())
    tokenizer = Tokenizer.from_file(str(tokenizer_path))

    def count(text):
        return len(tokenizer.encode(text, add_special_tokens=False).ids)

    index = SQLiteArtifactIndex(config.storage.path)
    snapshot = index.load_latest_completed_scan(repository.id)
    if snapshot is None:
        raise ValueError("scan required")
    cached = index.load_latest_completed_parse_results(repository.id)
    # Recombine cached parse facts in memory, including new import relationships.
    # Neither the target scan nor its database is replaced.
    parsed = IncrementalSourceParser().run(
        IncrementalScanPlan(snapshot.fingerprints, (), (), ()), (), cached
    )
    source = IndexedPlanningSource(project, snapshot.fingerprints)
    provider = build_contextual_baseline_input_preparer(
        config,
        Baseline.SMC_CONTEXT_PACKET,
        plan_path=bundle / "smc-plan.json",
        tokenizer_path=tokenizer_path.resolve(),
    )
    loaded = build_benchmark_suite_json_loader().load(bundle / "suite.json")
    pending: dict[str, bytes] = {}
    reports = []
    for task, plan in zip(suite["tasks"], plans["tasks"], strict=True):
        if task["task_id"] != plan["task_id"]:
            raise ValueError("task order mismatch")
        preparation = DeterministicBenchmarkTaskPreparer().prepare(
            loaded, task["task_id"], Baseline.SMC_CONTEXT_PACKET
        )
        before = provider.prepare(preparation)
        if not isinstance(before, SmcContextBaselineInputPreparationSuccess):
            raise ValueError(f"canonical preparation failed: {type(before).__name__}")
        baseline = json.loads(before.baseline_input)
        supporting = {
            k: baseline[k]
            for k in (
                "mandatory_rules",
                "architecture_constraints",
                "approved_patterns",
                "output_contract",
            )
        }
        args = dict(
            maximum_files=plan["maximum_included_candidates"],
            maximum_tokens=plan["maximum_tokens"],
            output_reserve=plan["model_output_reserve_tokens"],
            known_feature_modules=tuple(plan["known_feature_modules"]),
            supporting_sections=supporting,
        )
        after = prepare_linked_repository_context(
            task["prompt"], snapshot.artifacts, parsed.relationships, source, count, **args
        )
        repeated = prepare_linked_repository_context(
            task["prompt"],
            tuple(reversed(snapshot.artifacts)),
            tuple(reversed(parsed.relationships)),
            source,
            count,
            **args,
        )
        if after != repeated:
            raise ValueError("non-deterministic context")
        before_paths = [item["path"] for item in baseline["repository_evidence"]]
        required = set(task["expected_evidence"]["required_artifact_paths"])
        forbidden = set(task["expected_evidence"]["forbidden_artifact_paths"])
        report = {
            "task_id": task["task_id"],
            "required_paths": sorted(required),
            "before": {
                "paths": before_paths,
                "unique_files": len(set(before_paths)),
                "duplicate_entries": len(before_paths) - len(set(before_paths)),
                "context_tokens": count(before.baseline_input),
                "required_hits": sorted(required.intersection(before_paths)),
            },
            "after": {
                "paths": after.paths,
                "unique_files": len(after.paths),
                "duplicate_entries": len(after.paths) - len(set(after.paths)),
                "context_tokens": after.estimated_tokens,
                "evidence_estimated_tokens": after.evidence_estimated_tokens,
                "evidence_capacity_tokens": after.evidence_capacity_tokens,
                "exclusions": after.exclusions,
                "required_hits": sorted(required.intersection(after.paths)),
                "forbidden_hits": sorted(forbidden.intersection(after.paths)),
            },
            "maximum_context_tokens": plan["maximum_tokens"] - plan["model_output_reserve_tokens"],
        }
        reports.append(report)
        spec = DeterministicContextualBaselineRunSpecificationPreparer().prepare(before, GENERATION)
        canonical = _build_request_body(config.benchmark.runner.served_model_id, spec)
        pending[f"canonical-{task['task_id']}.json"] = canonical
        linked = json.loads(canonical)
        linked["messages"][0]["content"] = after.text
        pending[f"linked-{task['task_id']}.json"] = encode(linked)
        pending[f"linked-no-tools-{task['task_id']}.json"] = encode(tool_free_request(linked))
        for name in (f"linked-{task['task_id']}.json", f"linked-no-tools-{task['task_id']}.json"):
            estimate = sum(count(m["content"]) for m in json.loads(pending[name])["messages"])
            if estimate > report["maximum_context_tokens"]:
                raise ValueError("experimental message contents exceed context budget")
        print(
            task["task_id"],
            report["before"]["unique_files"],
            "->",
            len(after.paths),
            "required",
            len(report["before"]["required_hits"]),
            "->",
            len(report["after"]["required_hits"]),
            "tokens",
            report["before"]["context_tokens"],
            "->",
            after.estimated_tokens,
            flush=True,
        )
    source_requests = {}
    if reference:
        freeze = json.loads((reference / "freeze.json").read_bytes())
        for entry in freeze["requests"]:
            data = (reference / entry["file"]).read_bytes()
            if digest(data) != entry["sha256"]:
                raise ValueError("original frozen request changed")
            if (
                entry["baseline"] == Baseline.SMC_CONTEXT_PACKET.value
                and data != pending[f"canonical-{entry['task_id']}.json"]
            ):
                raise ValueError("canonical D no longer reproduces original frozen request")
            source_requests[entry["file"]] = digest(data)
            name = f"original-{entry['baseline']}-no-tools-{entry['task_id']}.json"
            pending[name] = encode(tool_free_request(json.loads(data)))
    if GitRepositoryMetadata().describe(project).commit_sha != repository.commit_sha:
        raise ValueError("target changed during preparation")
    report = {
        "format_identity": "offline_linked_context_comparison_v1",
        "retrieval": FORMAT,
        "model_invoked": False,
        "deterministic": True,
        "repository_revision": repository.commit_sha,
        "scan_id": snapshot.scan.id,
        "indexed_relationships": len(snapshot.relationships),
        "recombined_relationships": len(parsed.relationships),
        "tasks": reports,
    }
    manifest = {
        "format_identity": "experimental_tool_free_freeze_v1",
        "status": "offline_not_run",
        "run_id_prefix": output.name,
        "repository_revision": repository.commit_sha,
        "endpoint": {
            **config.benchmark.runner.model_dump(mode="json"),
            "request_timeout_ms": 360000,
        },
        "generation": GENERATION.model_dump(mode="json"),
        "tokenizer_sha256": digest(tokenizer_path.read_bytes()),
        "token_accounting": "legacy Qwen3.5 content only; serving chat template fit unverified",
        "documents": {
            name: digest((bundle / name).read_bytes()) for name in ("suite.json", "smc-plan.json")
        },
        "snapshot_sha256": digest(snapshot.model_dump_json().encode()),
        "recombined_links_sha256": digest(
            encode([r.model_dump(mode="json") for r in parsed.relationships])
        ),
        "source_requests": source_requests,
        "implementation_sha256": {
            name: digest((Path(__file__).resolve().parents[1] / name).read_bytes())
            for name in (
                "src/smc/application/prepare_linked_repository_context.py",
                "src/smc/application/java_import_relationships.py",
                "src/smc/application/parse_sources.py",
                "scripts/compare_linked_context.py",
            )
        },
        "requests": {name: digest(data) for name, data in pending.items()},
    }
    output.mkdir(parents=True)
    for name, data in {
        **pending,
        "comparison.json": encode(report),
        "freeze.json": encode(manifest),
    }.items():
        with (output / name).open("xb") as stream:
            stream.write(data)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reference", type=Path)
    args = parser.parse_args()
    compare(args.project, args.bundle, args.tokenizer, args.output, args.reference)


if __name__ == "__main__":
    main()
