"""Freeze reviewable A-D requests, then run an explicitly authorized technical pilot.

Operational artifacts are separate from canonical traces and human scoring evidence.
Review the frozen requests before using run; this script cannot detect every secret.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path

from smc.adapters.configuration.yaml_loader import YamlConfigLoader
from smc.adapters.git.repository_metadata import GitRepositoryMetadata
from smc.adapters.runners.openai_compatible_contextual_baseline_runner import (
    _build_request_body as contextual_body,
)
from smc.adapters.runners.openai_compatible_user_prompt_only_runner import (
    _build_request_body as prompt_body,
)
from smc.adapters.runners.openai_compatible_user_prompt_only_runner import send_with_urllib
from smc.application.prepare_benchmark_task import DeterministicBenchmarkTaskPreparer
from smc.application.prepare_contextual_baseline_run_specification import (
    DeterministicContextualBaselineRunSpecificationPreparer,
)
from smc.application.prepare_user_prompt_only_baseline_input import (
    DeterministicUserPromptOnlyBaselineInputPreparer,
)
from smc.application.prepare_user_prompt_only_run_specification import (
    DeterministicUserPromptOnlyRunSpecificationPreparer,
)
from smc.bootstrap import (
    build_benchmark_preflight,
    build_benchmark_suite_json_loader,
    build_contextual_baseline_input_preparer,
    build_contextual_benchmark_run,
    build_user_prompt_only_benchmark_run,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity as Baseline
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION as GENERATION,
)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_new(path: Path, data: bytes) -> None:
    with path.open("xb") as stream:
        stream.write(data)


def write_json(path: Path, value: object) -> None:
    write_new(path, (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode())


def options(baseline: Baseline, bundle: Path, tokenizer: Path) -> dict:
    if baseline is Baseline.MANUALLY_SELECTED_FILES:
        return {"manifest_path": bundle / "manual.json"}
    if baseline is Baseline.SMC_CONTEXT_PACKET:
        return {"plan_path": bundle / "smc-plan.json", "tokenizer_path": tokenizer}
    return {}


def preflight(project: Path, bundle: Path, tokenizer: Path):
    loaded = build_benchmark_suite_json_loader().load(bundle / "suite.json")
    report = build_benchmark_preflight(
        project,
        manifest_path=bundle / "manual.json",
        plan_path=bundle / "smc-plan.json",
        tokenizer_path=tokenizer,
    ).execute(loaded)
    if not report.ready:
        raise ValueError(f"preflight blocked: {report.reason}")
    return loaded, report


def freeze(project: Path, bundle: Path, tokenizer: Path) -> None:
    loaded, report = preflight(project, bundle, tokenizer)
    config_path = project / ".smc/config.yaml"
    config = YamlConfigLoader().load(config_path)
    requests = bundle / "requests"
    requests.mkdir()
    inventory = []
    for baseline in Baseline:
        provider = (
            None
            if baseline is Baseline.USER_PROMPT_ONLY
            else build_contextual_baseline_input_preparer(
                config, baseline, **options(baseline, bundle, tokenizer)
            )
        )
        for task in loaded.decoding_result.suite.tasks:
            preparation = DeterministicBenchmarkTaskPreparer().prepare(
                loaded, task.task_id, baseline
            )
            if provider is None:
                specification = DeterministicUserPromptOnlyRunSpecificationPreparer().prepare(
                    DeterministicUserPromptOnlyBaselineInputPreparer().prepare(preparation),
                    GENERATION,
                )
                body = prompt_body(config.benchmark.runner.served_model_id, specification)
            else:
                specification = DeterministicContextualBaselineRunSpecificationPreparer().prepare(
                    provider.prepare(preparation), GENERATION
                )
                body = contextual_body(config.benchmark.runner.served_model_id, specification)
            name = f"requests/{baseline.value}-{len(inventory):02d}.json"
            write_new(bundle / name, body)
            inventory.append(
                {
                    "baseline": baseline.value,
                    "task_id": task.task_id,
                    "file": name,
                    "sha256": digest(body),
                }
            )
    write_json(bundle / "preflight.json", asdict(report))
    write_json(
        bundle / "freeze.json",
        {
            "purpose": "assistant-prepared technical pilot; not human-curated evidence",
            "project": str(project),
            "endpoint": config.benchmark.runner.model_dump(mode="json"),
            "configuration_sha256": digest(config_path.read_bytes()),
            "tokenizer_sha256": digest(tokenizer.read_bytes()),
            "documents": {
                name: digest((bundle / name).read_bytes())
                for name in ("suite.json", "manual.json", "smc-plan.json")
            },
            "generation": GENERATION.model_dump(mode="json"),
            "requests": inventory,
        },
    )


class ReviewedTransport:
    """Refuse changed, reordered or extra requests before making a network call."""

    def __init__(
        self,
        expected: list[bytes],
        url: str,
        timeout: int,
        output: Path,
        send=send_with_urllib,
        verify=lambda: None,
    ) -> None:
        self.expected = tuple(expected)
        self.url = url
        self.timeout = timeout
        self.output = output
        self.send = send
        self.verify = verify
        self.position = 0

    def __call__(self, url: str, body: bytes, timeout: int):
        self.verify()
        if (
            url != self.url
            or timeout != self.timeout
            or self.position >= len(self.expected)
            or body != self.expected[self.position]
        ):
            raise ValueError("request differs from reviewed freeze")
        position = self.position
        self.position += 1
        write_json(self.output / f"{position:02d}.started.json", {"sha256": digest(body)})
        started = time.monotonic()
        print(f"Model attempt {position + 1}/{len(self.expected)} started", flush=True)
        try:
            response = self.send(url, body, timeout)
        except Exception as error:
            write_json(
                self.output / f"{position:02d}.transport.json",
                {"error_type": type(error).__name__, "elapsed_seconds": time.monotonic() - started},
            )
            raise
        write_new(self.output / f"{position:02d}.response.json", response.body)
        write_json(
            self.output / f"{position:02d}.transport.json",
            {"http_status": response.status_code, "elapsed_seconds": time.monotonic() - started},
        )
        print(f"Model attempt {position + 1} returned HTTP {response.status_code}", flush=True)
        return response


def verify_freeze(project: Path, bundle: Path, tokenizer: Path, frozen: dict) -> None:
    if str(project) != frozen["project"]:
        raise ValueError("project differs from freeze")
    if digest((project / ".smc/config.yaml").read_bytes()) != frozen["configuration_sha256"]:
        raise ValueError("configuration differs from freeze")
    if digest(tokenizer.read_bytes()) != frozen["tokenizer_sha256"]:
        raise ValueError("tokenizer differs from freeze")
    for name, expected in frozen["documents"].items():
        if digest((bundle / name).read_bytes()) != expected:
            raise ValueError("input document differs from freeze")
    for entry in frozen["requests"]:
        if digest((bundle / entry["file"]).read_bytes()) != entry["sha256"]:
            raise ValueError("reviewed request differs from freeze")
    revision = GitRepositoryMetadata().describe(project).commit_sha
    suite = json.loads((bundle / "suite.json").read_bytes())
    if GitRepositoryMetadata.working_tree_is_clean(project) is not True or any(
        task["repository_version"] != revision for task in suite["tasks"]
    ):
        raise ValueError("target checkout differs from freeze")


def require_absent_run(database: Path, baseline: Baseline, run_id: str) -> None:
    connection = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        table = baseline.value + "_trace_sets"
        if connection.execute(f"SELECT 1 FROM {table} WHERE run_id = ?", (run_id,)).fetchone():
            raise ValueError("baseline/run ID already exists; choose a new run ID")
    finally:
        connection.close()


def run(project: Path, bundle: Path, tokenizer: Path, baseline: Baseline, run_id: str) -> None:
    if not run_id or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-_" for c in run_id):
        raise ValueError("use a lowercase alphanumeric run ID with hyphens or underscores")
    frozen = json.loads((bundle / "freeze.json").read_bytes())
    verify_freeze(project, bundle, tokenizer, frozen)
    config = YamlConfigLoader().load(project / ".smc/config.yaml")
    require_absent_run(config.storage.benchmark_traces_path, baseline, run_id)
    loaded, report = preflight(project, bundle, tokenizer)
    original = json.loads((bundle / "preflight.json").read_bytes())
    if json.loads(json.dumps(asdict(report))) != original:
        raise ValueError("prepared inputs differ from freeze")
    output = bundle / f"{run_id}-{baseline.value}"
    output.mkdir()
    expected = [
        (bundle / entry["file"]).read_bytes()
        for entry in frozen["requests"]
        if entry["baseline"] == baseline.value
    ]
    endpoint = frozen["endpoint"]
    transport = ReviewedTransport(
        expected,
        endpoint["base_url"] + "/v1/chat/completions",
        endpoint["request_timeout_ms"],
        output,
        verify=lambda: verify_freeze(project, bundle, tokenizer, frozen),
    )
    if baseline is Baseline.USER_PROMPT_ONLY:
        result = build_user_prompt_only_benchmark_run(project, transport=transport).execute(
            run_id, loaded, GENERATION
        )
    else:
        result = build_contextual_benchmark_run(
            project, baseline, transport=transport, **options(baseline, bundle, tokenizer)
        ).execute(run_id, loaded, baseline, GENERATION)
    write_json(
        output / "result.json",
        {"result_type": type(result).__name__, "model_attempts": transport.position},
    )
    print(type(result).__name__, flush=True)
    for name, arguments in (
        ("metrics", ["report-metrics", "--baseline", baseline.value, "--format", "json"]),
        (
            "sheet",
            ["scoring-sheet"]
            if baseline is Baseline.USER_PROMPT_ONLY
            else ["scoring-sheet-contextual", "--baseline", baseline.value],
        ),
    ):
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "smc",
                "benchmark",
                *arguments,
                str(project),
                "--run-id",
                run_id,
            ],
            capture_output=True,
            check=False,
        )
        if completed.returncode:
            write_json(output / f"{name}.error.json", {"exit_code": completed.returncode})
            raise ValueError(f"{name} export failed")
        json.loads(completed.stdout)
        write_new(output / f"{name}.json", completed.stdout)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "run"))
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--tokenizer", required=True, type=Path)
    parser.add_argument("--baseline", type=Baseline, choices=list(Baseline))
    parser.add_argument("--run-id")
    args = parser.parse_args()
    project, bundle, tokenizer = (
        p.resolve(strict=True) for p in (args.project, args.bundle, args.tokenizer)
    )
    if args.action == "freeze":
        freeze(project, bundle, tokenizer)
    elif args.baseline is None or args.run_id is None:
        parser.error("run requires --baseline and --run-id")
    else:
        run(project, bundle, tokenizer, args.baseline, args.run_id)


if __name__ == "__main__":
    main()
