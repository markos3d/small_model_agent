# Four-baseline preflight and real-work pilot

The subsequent [technical pilot results](22-solar-technical-pilot-results.md) record
24 actual attempts, four timeouts, six B tool-markup answers, two separate timeout
diagnostics and an offline human-review export. The historical preparation observations
below remain intact. Human curation is required for human-curated claims, not for running
an explicitly labeled, user-authorized assistant-prepared technical pilot.

`smc benchmark preflight` prepares every task under A–D without constructing a model
runner, calling the endpoint, or creating/writing the benchmark trace database. The
contextual runners and this command share the same production input-preparation factory.
Canonical input, trace, tokenizer and scoring contracts remain unchanged.
The latest-scan SQLite lookup now opens an explicitly read-only connection and closes it
after lookup; a missing index cannot be created as a side effect of preflight.
Index initialization also closes its connection after committing migrations, avoiding
an open file handle that blocked immediate index removal on Windows.

```powershell
uv run smc benchmark preflight C:/workspace/qwen-worktree --suite C:/experiment/suite.json --manifest C:/experiment/manual.json --plan C:/experiment/smc-plan.json --tokenizer C:/models/tokenizer.json --format json
```

Input document paths are absolute or relative to the target project, as in the existing
run commands. Default `--repetitions 2` rebuilds the providers and inputs twice; values
1–5 are supported. A single preparation reports `stable: null`. The command requires a
clean checkout, excluding generated `.smc` state, and the same HEAD as every suite task.
It checks cleanliness and HEAD before and after each full pass. It does not lock the
repository or reserve future inputs: rerun it immediately before an experiment.

The JSON diagnostic contains the canonical suite SHA-256 and, for each repetition,
baseline and task, either a closed preparation reason or the exact message SHA-256 and
additional system-input UTF-8 byte count. The message digest hashes UTF-8 JSON of the
ordered role/content messages with sorted object keys, compact separators and no added LF.
It omits prompts, source contents, answers, operational paths and exception details.
It is a transient diagnostic, not a new canonical trace or persisted context lineage.
D also reports `context_estimated_tokens` and `maximum_context_tokens` for successful
preparation and `context_budget_exceeded`. These are legacy context-only estimates;
they exclude the user prompt and server chat envelope. Other baselines report `null`.

`ready: true` means all local preparations succeeded and, when repeated, their messages
matched byte for byte. Any failed task or baseline blocks readiness; other tasks still
receive diagnostics. Invalid suites and checkout failures stop before further input reads.
Exit code 15 indicates a blocked/unavailable preflight; invalid CLI arguments use Typer's
code 2. Missing values stay `null`, including unavailable context sizes and stability.

Omitting `--tokenizer` deliberately reports `tokenizer_required` for every D task while
checking A–C. D's plan/scan/context construction is then untested. With a tokenizer, D
uses the existing digest check, completed scan, plan reconciliation and exact JSON budget
pipeline. There is no fallback tokenizer, altered digest or call to live chat tokenization.

Preflight does not verify endpoint availability, loaded model weights, chat-window fit
for A–C, runtime comparability, task representativeness, curator identity, or answer quality.
System-input bytes are not tokenizer counts. It preserves the canonical D Phase 4
retrieval path; it does not substitute the newer live-planning hybrid retriever.

## Pilot documents and observed preparation

The [pilot directory](benchmarks/solar-pilot/README.md) contains three editable task,
manual-selection and SMC-plan drafts against revision
`6574cd7c7bc06782aca6427982f6bccce65df740` of the user-approved Solar checkout. These are
assistant-authored candidate tasks and file selections, pending independent human review.
They are not an accepted 20–30-task suite or human-curated baseline C evidence.

On 2026-09-07 all 15 distinct expected, forbidden and candidate manual paths were verified
as existing tracked files. The production preflight prepared all nine A–C task inputs
twice, with matching per-task hashes. All six D checks reported `tokenizer_required`.
Overall readiness was false and overall stability was unavailable. No model calls were
made and no target source was changed. Locally retained artifacts:

- `.smc/experiments/solar-pilot-20260907/{suite,manual,smc-plan}.json`
- `.smc/experiments/solar-pilot-20260907/preflight.json`

The follow-up on the same date resolved both technical blockers. The exact legacy artifact
was downloaded from [Qwen's pinned tokenizer revision](https://huggingface.co/Qwen/Qwen3.5-27B/blob/fc05daec18b0a78c049392ed2e771dde82bdf654/tokenizer.json):
12,807,982 bytes, SHA-256
`5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42`.
The explicit `scripts/provision_benchmark_tokenizer.py` utility downloads only this artifact,
checks a 32 MiB bound and the existing adapter digest, and publishes without overwriting
an existing destination. Its parent directory must exist and support hard links. Runtime
preparation stays offline; no tokenizer contract or estimator identity changed.

With the original 10,000 total / 3,000 reserve pilot budgets, D exceeded its 7,000-token
context allowance on every task (14,262 / 12,873 / 22,051 estimated tokens). A regression
test now ensures preflight exposes this typed failure and its counts rather than a generic
preparation error. Before any pilot model generation, the draft budgets were changed to
131,072 total / 32,768 reserve: the endpoint's reported maximum model length and the
canonical runner's fixed generation allowance. Larger budgets also change retrieval inputs;
these are newly prepared inputs, not repetitions of the original plan.

All **24 checks** (three tasks × four baselines × two preparations) then succeeded with
`ready: true` and `stable: true`. D context estimates were 51,310 / 30,018 / 44,764 against
98,304 available tokens, in task order shown above. Locally retained additional artifacts:

- `.smc/experiments/solar-pilot-20260907/preflight-with-tokenizer.json` (original budgets)
- `.smc/experiments/solar-pilot-20260907/smc-plan-window131072.json`
- `.smc/experiments/solar-pilot-20260907/preflight-window131072.json`
- `.smc/tokenizer-audit/provisioned-qwen35.json` (verified through the utility)

Read-only `/version` and `/v1/models` probes reported vLLM 0.23.0, the configured model ID
and 131,072 maximum length. They do not establish the loaded weights revision or tokenizer
identity. The Qwen3.5 context estimate is not proof of the served Qwen3.8 tokenizer. At that
preparation checkpoint generations were pending. The subsequent technical pilot is now
complete; human acceptance and scores remain pending. Target source and HEAD were unchanged.

## Run repeatable experiments

For accepted human-curated evidence, obtain human review; an assistant-prepared technical
pilot can proceed under the user's authorization with its origin recorded. Canonicalize using
`scripts/canonicalize_benchmark.py` as shown in the first benchmark guide. Keep the
canonical copies outside the tracked target source tree or under `.smc`. Keep prompts,
ground truth, manual selections, SMC budgets, repository revision and server configuration
fixed across repetitions. Do not tune selections after seeing model answers.

1. Run `smc doctor` and `smc analyze` against the pinned checkout.
2. Run preflight with the actual tokenizer and retain its JSON. Resolve every failure.
3. Execute the four commands in the first benchmark guide with the same new run ID.
4. Export `report-metrics` and scoring sheets for each baseline, including failed attempts.
5. Repeat with new run IDs. Record and rotate baseline execution order across repetitions
   to make order effects visible. A stored result is immutable; never rerun an occupied
   baseline/run coordinate as a way to repair its answers.

Compare metrics only for identical full suites and compatible runtime evidence. An exit-0
run can contain failed or length-limited model attempts; inspect its metrics and answers.
Do not accept or apply generated changes during this benchmark.

## Human scoring handoff

For each stored run, export one A sheet and one sheet for each B–D baseline. The examples
below use PowerShell 7 UTF-8 redirection and an existing local output directory:

```powershell
uv run smc benchmark scoring-sheet C:/workspace/qwen-worktree --run-id pilot-001 > C:/experiment/A.sheet.json
uv run smc benchmark scoring-sheet-contextual C:/workspace/qwen-worktree --baseline agents_md --run-id pilot-001 > C:/experiment/B.sheet.json
uv run smc benchmark scoring-sheet-contextual C:/workspace/qwen-worktree --baseline manually_selected_files --run-id pilot-001 > C:/experiment/C.sheet.json
uv run smc benchmark scoring-sheet-contextual C:/workspace/qwen-worktree --baseline smc_context_packet --run-id pilot-001 > C:/experiment/D.sheet.json
```

Check each command's exit status before opening its output as a scoring sheet. A human
reviews the exact answer and repository at the pinned revision, then changes only the
six rubric values from `null` to integers 0–4. Preserve copied task/result evidence,
field order, UTF-8 without BOM and canonical formatting. These sheets expose baseline
identity; the current workflow is not blinded.

Use the same rubric anchors across every answer: 0 means absent or fundamentally wrong,
1 major errors, 2 partly usable with substantial correction, 3 usable with minor correction,
and 4 correct and adequately supported. Apply these anchors separately:

| Rubric | Evidence the human checks |
| --- | --- |
| Task understanding | Addresses all requested behavior and distinguishes existing behavior from proposed changes |
| Selected files | Names real relevant files; avoids invented or unnecessary modifications |
| Selected patterns | Uses applicable production patterns; does not invent an approved pattern |
| Rule compliance | Follows applicable repository instructions and ownership/authorization rules |
| Plan feasibility | Concrete implementable steps and regression checks, with dependencies identified |
| Risk awareness | Identifies relevant edge cases and uncertainty without unsupported certainty |

Use the pilot's reviewer notes to inspect the source, not as model input. Record
correction time and irrelevant-context assessments in a separate local worksheet, keyed
by `(baseline, run_id, task_id)`, with reviewer, measurement method and notes. Measure active
time to turn the answer into an acceptable plan; leave unmeasured or abandoned cases
explicitly missing rather than zero. Specify the irrelevant-context labeling unit before
evaluation. The current six-score sheets do not ingest those measurements or prove the
30% irrelevant-context criterion. Never have the assistant fill human rubric scores.

Use the existing scorer-owned proof and registry for attributed submissions. If no registry
exists, the human creates/custodies the proof and an operator initializes the registry with
`benchmark initialize-human-scorer-registry --issuer-id ID --principal-id ID
--authentication-proof PATH`. Proof generation and credential lifecycle remain outside SMC.

```powershell
uv run smc benchmark submit-authenticated-scoring-sheet C:/workspace/qwen-worktree --sheet C:/experiment/A.sheet.json --authentication-proof C:/private/scorer.proof
uv run smc benchmark submit-authenticated-scoring-sheet-contextual C:/workspace/qwen-worktree --baseline smc_context_packet --sheet C:/experiment/D.sheet.json --authentication-proof C:/private/scorer.proof
uv run smc benchmark compare-human-scores-cross-baseline C:/workspace/qwen-worktree --reference-baseline user_prompt_only --reference-run-id pilot-001 --candidate-baseline smc_context_packet --candidate-run-id pilot-001 --format json
```

Submit B and C through the same contextual command with their own baseline and sheet.
Keep proof files outside the experiment bundle. Submission is immutable and attribution
is stored separately from scores. The pilot and offline checks do not satisfy Phase 5;
all five [empirical criteria](10-benchmark-and-observability.md#7-mvp-success-threshold)
still need actual comparable model results and attributable human measurements.
