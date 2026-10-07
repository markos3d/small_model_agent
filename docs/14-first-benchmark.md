# First real-work benchmark

The repository can run all four baselines and report their stored measurements. A real
experiment still needs a target repository, human-selected tasks and files, the configured
model server, and the pinned context tokenizer. Local fixtures validate the software;
they do not establish that SMC improves model quality.

## Prepare documents locally

Start with 2–3 tasks to verify the workflow, then use the documented 20–30 real-work tasks
for the experiment. Use one repository checkout and its full 40-character Git revision
for every task in a suite. B–D runners check the current checkout; they do not switch
revisions. Commit the root `AGENTS.md` and source changes before choosing that revision.

Write an editable `suite.draft.json` with this shape. Replace the illustrative revision,
paths, prompt, and expected evidence with the actual task. Expected evidence is evaluation
ground truth, not an automatic manual-selection or SMC-plan generator.

```json
{
  "format_identity": {"name": "canonical_benchmark_suite", "version": 1},
  "suite_id": "real-work-001",
  "tasks": [{
    "format_identity": {"name": "canonical_benchmark_task", "version": 1},
    "task_id": "customer-filtering",
    "category": "cross_stack_feature",
    "prompt": "Add server-side filtering to the customer table.",
    "repository_version": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "expected_evidence": {
      "required_artifact_paths": ["src/app/customer/customer.component.ts"],
      "forbidden_artifact_paths": ["src/app/customer/customer.mock.ts"],
      "required_knowledge_ids": [],
      "required_pattern_ids": []
    }
  }]
}
```

For baseline C, write `manual.draft.json`. The human curator chooses these files independently
of the expected-evidence list. File order is preserved. Include every suite task exactly once,
in task-ID order, with its identical revision.

```json
{
  "format_identity": {"name": "canonical_manual_file_selection_manifest", "version": 1},
  "suite_id": "real-work-001",
  "tasks": [{
    "task_id": "customer-filtering",
    "repository_version": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "selected_file_paths": ["src/app/customer/customer.component.ts"]
  }]
}
```

For baseline D, write `smc-plan.draft.json`. Supply the target project's actual stack
versions and task intents; the values below illustrate the format. Keep the same budgets
across comparable runs. Every task needs nonempty intents and stack-version evidence.

```json
{
  "format_identity": {"name": "canonical_smc_context_baseline_plan", "version": 1},
  "suite_id": "real-work-001",
  "tasks": [{
    "task_id": "customer-filtering",
    "repository_version": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "task_intents": ["filtering"],
    "project_stack_versions": [{"stack": "angular", "version": "20.0"}],
    "known_feature_modules": ["customer"],
    "maximum_included_candidates": 10,
    "maximum_tokens": 10000,
    "model_output_reserve_tokens": 3000
  }]
}
```

From the SMC source checkout, create canonical runtime documents:

```bash
uv run python scripts/canonicalize_benchmark.py suite /experiment/suite.draft.json /experiment/suite.json
uv run python scripts/canonicalize_benchmark.py manual /experiment/manual.draft.json /experiment/manual.json
uv run python scripts/canonicalize_benchmark.py smc-plan /experiment/smc-plan.draft.json /experiment/smc-plan.json
```

This utility validates the existing domain schemas, rejects duplicate JSON keys, preserves
manual file order and prompt text, and writes compact UTF-8 JSON with exactly one final LF.
It refuses to overwrite any destination. It does not select tasks, invent expected evidence,
reconcile separate documents, inspect a checkout, or prove empirical readiness. Runtime
preparation performs the existing suite/manifest/plan and checkout reconciliation.

## Configure and run

Initialize and analyze the target repository:

```bash
uv run smc init /repo
uv run smc analyze /repo
uv run smc doctor /repo
```

The existing `.smc/config.yaml` uses `benchmark.runner.base_url`,
`benchmark.runner.served_model_id`, and `benchmark.runner.request_timeout_ms`.
Configure the actual endpoint before running. The current runner contract pins
`unsloth/Qwen3.8-27B-NVFP4` at revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`; a served model name alone does not prove
that the server loaded those weights. This guide describes the repository's contract,
not a verified model installation.

The Phase 4 JSON estimator separately requires a local `tokenizer.json` with SHA-256
`5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42`.
Its identity remains `qwen35_27b_context_json_tokenizer` version 1. It is a context
estimate, separate from the model server's API token usage. The implementation rejects
other tokenizer artifacts; replacing the estimator requires an explicit versioned change.

Provision this exact artifact explicitly into a new file in an existing directory:

```bash
uv run python scripts/provision_benchmark_tokenizer.py /models/tokenizer.json
```

The script downloads from an immutable public Qwen revision, checks the existing digest
and a 32 MiB limit, and refuses to overwrite any destination. It needs outbound HTTPS
and a filesystem supporting hard links. Benchmark execution itself never downloads it.
See the [artifact provenance and actual pilot results](20-benchmark-preflight-and-pilot.md).

Before model calls, run the shared offline preflight. It checks every task with the
production input preparers and compares repeated message hashes; failures return code 15.
See [preflight and the pilot](20-benchmark-preflight-and-pilot.md) for diagnostic limits
and the complete human-scoring handoff.

```bash
uv run smc benchmark preflight /repo --suite /experiment/suite.json --manifest /experiment/manual.json --plan /experiment/smc-plan.json --tokenizer /models/tokenizer.json --format json
```

Once the server and documents are ready, run the same suite under all four baselines:

```bash
uv run smc benchmark run /repo --suite /experiment/suite.json --run-id experiment-001
uv run smc benchmark run-contextual /repo --suite /experiment/suite.json --run-id experiment-001 --baseline agents_md
uv run smc benchmark run-contextual /repo --suite /experiment/suite.json --run-id experiment-001 --baseline manually_selected_files --manifest /experiment/manual.json
uv run smc benchmark run-contextual /repo --suite /experiment/suite.json --run-id experiment-001 --baseline smc_context_packet --plan /experiment/smc-plan.json --tokenizer /models/tokenizer.json
```

Run identity includes the baseline namespace, so the same run ID is valid across A–D.
Use a new run ID for repetitions. Trace storage is immutable. A stored suite can include
failed model attempts; inspect the measurements before treating it as a successful run.

## Inspect and compare measurements

```bash
uv run smc benchmark report-metrics /repo --baseline smc_context_packet --run-id experiment-001 --format json
uv run smc benchmark compare-metrics /repo --reference-baseline manually_selected_files --reference-run-id experiment-001 --candidate-baseline smc_context_packet --candidate-run-id experiment-001 --format json
```

Both commands also support human-readable output by omitting `--format json`. Neither
contacts a model, modifies a trace, requires completed human scores, or exposes prompts,
source contents, generated answers, operational paths, or scorer credentials.

Reports retain the complete suite's SHA-256, the pinned checkpoint, task order, and:

- Success/failure counts, elapsed milliseconds, API prompt/generated/total tokens,
  termination evidence, and reported runtime version/fingerprint.
- Additional system-input UTF-8 bytes. This counts the exact input, including manual
  delimiters or JSON syntax; it is not a measure of irrelevant context.
- SMC's context-token estimate and estimator identity, separately from API token usage.
  B and C have no comparable context-only token estimate. A has exactly zero added context.
- Five existing retrieval ratios, with exact integer numerators and denominators.
  A supplies no repository artifacts. C observes the explicitly supplied file paths.
  D observes only rendered repository evidence, knowledge IDs, and approved pattern IDs.
  AGENTS.md is unstructured instruction input: its retrieval metrics are unavailable,
  rather than inferred from path mentions. Pattern source paths and warning paths are
  not silently counted as selected repository artifacts.

Totals always include measurement coverage. No observations produce `null`, not zero.
Partial observations produce an observed subtotal with missing-task counts; comparison
does not subtract those partial totals. Retrieval aggregation sums task numerators and
denominators. A zero denominator remains undefined, including `0/0`.

Comparison requires identical complete suites, revisions, expected evidence, and checkpoint.
It reports candidate-minus-reference differences, preserving unreduced exact ratio
arithmetic. Equal complete reported runtime evidence is required for time and API-token
differences; equal estimator identities are required for context-estimate differences.
Reported runtime equality does not prove equal hardware or tokenizer artifacts, and time
differences are descriptive observations, not causal performance conclusions.

Missing/corrupt traces, invalid run IDs, incomparable suites, and identical source
coordinates fail with exit code 15. Configuration failures retain code 2, unexpected
failures retain code 1. Existing human-score commands and exit codes are unchanged.

## Finish the empirical evaluation

Use the existing scoring-sheet, authenticated submission, and human-score comparison
commands to record actual human judgments. `benchmark report` remains the existing
user-prompt-only human-score report; automated measurements use `report-metrics`.

The new reports do not automatically satisfy Phase 5. The experiment still needs human
correction-time measurements, an explicit measure of irrelevant context, repeated context
stability checks, and evaluation of all five success criteria in
[the benchmark specification](10-benchmark-and-observability.md#7-mvp-success-threshold).
Forbidden-path ratios report the suite's explicit ground truth; they do not independently
prove that every possible mock or Storybook artifact was labeled. No coding-execution
permission or pass/fail verdict is created by either command.
