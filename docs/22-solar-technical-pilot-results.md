# Solar technical pilot — 2026-09-07/08

The technical pilot completed **24 model attempts in eight stored A–D suite runs**.
Twenty returned non-empty answers with HTTP 200 and `finish_reason=stop`; four timed out.
All six B answers contain textual calls to unavailable tools instead of completing the
requested investigation. Successful transport is therefore not evidence of task success.
No human scores were assigned. Phase 5 empirical acceptance remains open.

## Frozen experiment

- Suite: `solar-technical-pilot-20260907-v2`, three assistant-prepared tasks.
- Suite SHA-256: `3d377c920bd4c357a9c11496c381174e379f39724544f173134230fc19601259`.
- Target HEAD: `6574cd7c7bc06782aca6427982f6bccce65df740` in the approved Solar checkout.
- Run IDs: `solar-tech-v2-r1-20260907` and `solar-tech-v2-r2-20260907`.
- Sequential order: A, B, C, D; then D, C, B, A. This reversal does not fully
  counterbalance order or server-cache effects.
- Endpoint: `http://192.168.30.64:8080`; served ID `unsloth/Qwen3.8-27B-NVFP4`.
- Greedy temperature 0, thinking enabled, 32,768 maximum output tokens, non-streaming,
  180,000 ms request timeout; D window 131,072 with 32,768 reserved for output.
- `/version` and `/v1/models` before/after reported vLLM 0.23.0 and a 131,072 window.
  Successful responses carried fingerprint `vllm-0.23.0-15be9ce2`.

The original attachment explicitly authorized the selected source and applicable
instructions to this endpoint. Exact request bodies were saved and inspected before
generation. No credential files, secret values, reviewer notes or expected-evidence
ground truth were included in model messages. The canonical D warning section names
excluded files; it does not contain their source content.

The three pilot prompts were retained. Before generation, C's frontend selection was
expanded with `alarms.component.ts`, `alarms.component.html` and `alarms-page.model.ts`:
these connect `AlarmsThresholdsVm`, the parent binding and the component inputs. Source
inspection confirmed the existing availability guards, independent threshold inheritance
and success/failure reload behavior. Both tasks and C selections are assistant-prepared;
using the C wire format does not turn them into human-curated evidence under ADR-0043.
The older `solar-pilot-20260907` artifacts remain intact.

The declared checkpoint revision in canonical traces remains
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`. Neither the API name nor its fingerprint
proves those weights are loaded. The unchanged Qwen3.5 tokenizer digest remains
`5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42`;
it is context-accounting evidence, not proof of the serving tokenizer's identity.

## Measured outcomes

| Baseline | Answers / attempts | Timeout tasks, in both repetitions | Other observed limitation |
| --- | --- | --- | --- |
| A — prompt only | 4 / 6 | availability | Returned plans lack source evidence and mark many symbols/semantics as assumptions |
| B — root AGENTS.md | 6 / 6 | none | All 6 answers emit `<tool_call>` text for Grep/Glob/Bash; no tools ran |
| C — assistant file selection | 4 / 6 | threshold write feedback | Relevant backend explanations returned; frontend response missing at 180 s |
| D — canonical context | 6 / 6 | none | Required-path recall only 4/8; missing caller/component evidence and duplicate source content |

Every one of the ten available task/baseline answer pairs was byte-identical across the
two repetitions. The four timeouts have no saved answer to compare. This small greedy
sample establishes observed repeatability, not statistical significance or robustness.
There were no observed length-limited responses in the completed pilot calls. Usage and
canonical elapsed time remain unavailable for timed-out attempts, not zero; separate
operational transport records show approximately 180 seconds for each timeout.

Exact server prompt counts from `/tokenize`, confirmed by successful responses:

| Task | A | B | C | D |
| --- | ---: | ---: | ---: | ---: |
| availability-window-audit | 123 | 8,494 | 14,590 | 51,433 |
| threshold-inheritance-audit | 127 | 8,498 | 7,505 | 30,145 |
| threshold-write-failure-state | 135 | 8,506 | 24,914 | 44,899 |

All twelve fit the server window with the full output reserve. For timed-out cells, these
are pre-generation tokenization observations, not invented completion usage. D's legacy
context-only counts are 51,310 / 30,018 / 44,764; they exclude the user message and chat
envelope and must not be substituted for API prompt counts.

Per repetition, C selects 16 task/path incidences with candidate required-path recall
8/8 and precision 8/16. D selects 28 distinct task/path incidences with recall 4/8 and
precision 4/28. Supporting files outside the minimal required lists can be useful, so
these ratios are not human irrelevant-context measurements. B has no retrieval metrics.
Knowledge and pattern ground-truth denominators are zero; they prove no coverage.

## Code-backed findings and assistant assessment

The following is an assistant analysis, not a scored human review:

1. **B attempts to use unavailable tools.** This is visible directly in all six final
   texts. The canonical runner deliberately has no tool loop and accepts non-empty
   text. The review export now flags `tool_call_markup_present` without rewriting
   canonical success evidence or executing those calls. Their short 3.7–7.7 s runtimes
   cannot be treated as useful speed gains. A future tool-free instruction variant
   requires a separately labeled experiment; B was not changed after seeing answers.
2. **D omits necessary call-chain evidence.** Availability contains the repository SQL
   but not `DashboardService.windowAvailability`; inheritance includes the resolver but
   not `AlarmThresholdService`; frontend feedback includes the store but omits events
   and the threshold component. Corresponding answers explicitly leave caller/view
   verification open. C's backend answers can cite the actual service chain and display
   value construction because those files are supplied.
3. **D repeats two frontend files.** Its ten evidence entries contain eight distinct
   paths: `empty-state.component.ts` and `route-events-list.component.ts` each appear
   twice. Metrics correctly use distinct paths, but prompt bytes include both copies.
   This is a retrieval/representation improvement candidate, not a change made to the
   canonical D during this experiment.
4. **Large D packets do not ensure complete evidence.** The availability packet supplies
   51,433 prompt tokens while C supplies 14,590 and includes the missing service. All D
   mandatory-rule, architecture and approved-pattern sections are empty in this setup.
   D's warning counts are 87 / 80 / 140. Warnings about excluded mocks are not mock-code
   inclusion; zero inclusion against the two pilot forbidden paths is not a complete
   leakage audit.
5. **Answers still need correction.** D's frontend answer initially calls a handler
   `loadThreshold$`, whereas source declares `loadThresholds$`. It later uses the correct
   name. C's inheritance answer proposes an optional provenance extension beyond the
   requested regression review; its usefulness is a human scope judgment. A's frontend
   answer names hypothetical stores and marks them uncertain. These observations do not
   justify assigning rubric scores or asserting the rest of an answer is correct.

Canonical D uses the Phase 4 lexical/full-file context pipeline. The newer live planner
uses different retrieval and instruction integration. These results do not evaluate
the live planner's hybrid retrieval, nor justify replacing D with it under the same label.

## Timeout diagnosis and mitigation

The saved-evidence check reproducibly finds four missing responses with `TimeoutError`,
on the same two task/baseline coordinates in both repetitions. Reducing the input would
change the workload, so the differential retained the complete exact request bytes.
Hypotheses were insufficient client timeout, input-specific stall and transient server
load. A separate `solar-timeout-diagnostic-20260908` experiment changed only timeout
from 180,000 to 360,000 ms and replayed one request from each failing coordinate:

| Diagnostic request | HTTP / finish | Transport seconds | Prompt / completion tokens |
| --- | --- | ---: | ---: |
| A availability | 200 / stop | 187.468 | 123 / 21,455 |
| C threshold feedback | 200 / stop | 207.688 | 24,914 / 22,357 |

This supports insufficient timeout for these long thinking-enabled generations. It
does not prove server load was constant or establish a universal upper bound. A future
full experiment should freeze a 360,000 ms timeout consistently across all baselines;
even that does not guarantee every 32,768-token response completes. The current project
configuration and old traces remain unchanged. These **two additional diagnostic calls**
are not substituted into the four missing pilot cells and are not a complete suite run.
Total generation calls in this work: **26**. Tokenization made twelve separate calls.

## Reusable tooling and local evidence

`scripts/benchmark_pilot.py freeze` uses production preparers and request serializers to
save byte-exact requests, a repeated preflight and hashes of suite/selection/plan,
configuration and tokenizer. It does not call the model. The operator reviews those
requests before running the already-authorized experiment. `run` checks the frozen
inputs, checkout continuity, request order, destination and timeout before sending,
refuses existing baseline/run coordinates, captures raw responses or sanitized transport
failure records, and exports canonical metrics and blank scoring sheets. There is no
retry or response-driven input adjustment. Run one operator process at a time; the
duplicate-coordinate check is not a global database reservation across competing bundles.

```powershell
$bundle = 'C:/workspace/small_model_agent/.smc/experiments/NEW-EXPERIMENT'
$tokenizer = 'C:/workspace/small_model_agent/.smc/tokenizer-audit/provisioned-qwen35.json'
# First create this directory with canonical suite.json, manual.json and smc-plan.json.
uv run python scripts/benchmark_pilot.py freeze --project C:/workspace/qwen-worktree --bundle $bundle --tokenizer $tokenizer
# Inspect requests/*.json and record the intended schedule before generation.
uv run python scripts/benchmark_pilot.py run --project C:/workspace/qwen-worktree --bundle $bundle --tokenizer $tokenizer --baseline user_prompt_only --run-id NEW-LOWERCASE-ID
```

Repeat `run` for `agents_md`, `manually_selected_files` and `smc_context_packet` using
the fixed schedule. The example run ID must be replaced with a new lowercase ID.
Changing configuration or inputs requires a new freeze directory. A partially written
directory is retained for diagnosis; choose another name instead of deleting evidence.

Local artifacts, intentionally outside tracked source:

- `.smc/experiments/solar-technical-pilot-20260907-v2/`: exact input documents,
  `freeze.json`, `execution-plan.json`, requests, preflight, endpoint probes,
  `server-token-audit.json`, `metrics-summary.json` and `context-audit.json`.
- Its eight run/baseline directories: immutable production-run exports, three transport
  records per run, available raw responses, `metrics.json` and `sheet.json`.
- Its `human-review/index.html`: offline expandable task/answer view with concrete
  questions. `answers.json` preserves exact final text and automated flags;
  `human-notes.json` leaves reviewer, correction time and context judgments null.
- `.smc/experiments/solar-timeout-diagnostic-20260908/`: two explicitly separate
  timeout probes with exact requests and responses.

Regenerate review into a **new** directory with:

```powershell
uv run python scripts/export_pilot_review.py .smc/experiments/solar-technical-pilot-20260907-v2 .smc/review-NEW
```

The exporter escapes model HTML, verifies sheet/metrics run and task identities, refuses
existing outputs and never assigns human scores. It flags literal tool markup and
length-limited/missing answers as observations. It is not a semantic grader. The page
shows baseline identity and does not blind the review. Human notes remain local working
material; authenticated score submission still uses the existing canonical workflow.

## Expansion and remaining evidence

[The 24-task expansion](benchmarks/solar-expansion/README.md) contains 21 new candidates
and three retained pilot tasks across all eleven categories. Sixty unique source paths
were verified against Git, and each candidate has symbol anchors, file hashes, a
code-confirmed fact and a separate business/quality assumption. Draft suite, C selections
and D plan validate canonically. All **192 offline preparation checks** passed (24 × 4 × 2),
with `ready=true`, `stable=true`. No expansion generations or human scores were collected.

Before claims of value: establish serving-weight provenance, review business relevance
and ground truth, run the broader frozen experiment, collect human rubric scores and
active correction time, and define/measure irrelevant context. Keep the three pilot
tasks marked as already exposed rather than claiming an untouched holdout. Full empirical
success cannot be inferred from preflight, API success, repeated text or local tests.

Target business source and HEAD were unchanged; only generated `.smc` state is untracked.
Automatic patch application remains disabled. Redis remains deferred. No commit or PR
was created, and CONTEXT/ADRs were not changed because no architecture boundary changed.

## Final verification

`uv run python scripts/check.py` passed on 2026-09-08: lint, 688 formatted files,
strict mypy over 331 source files, both import contracts, and **1,629 passed / 14 skipped**
in 88.34 seconds of pytest time. Skips require unavailable Windows symlink privileges.
Nineteen new tests cover the pilot guard and human-review export. `git diff --check`
passed. A separate continuity check verified 24 attempts, 20 exact exported answers,
four timeout failures, six tool-markup flags and all 144 human rubric cells still null.
