# Phase 5 expansion results — 2026-10-08

The user asked to proceed with remaining Phase 5 evaluation. The existing 24-task
Solar expansion has been prepared for one A–D pass (96 generations, no retries).
Tasks and manual C selections remain assistant-prepared, not human-curated.

## Completed run

All **96 attempts** completed without retries. The driver finished in **9,455.11
seconds** (2 hours 37 minutes 35 seconds), persisted all four canonical trace sets,
exported metrics and blank scoring sheets, and produced the offline human-review page.
The completed run ID is `solar-phase5-20261008-r1`.

| Baseline | Nonempty saved answers | Failed attempts | Observed API tokens | Usage coverage |
| --- | ---: | ---: | ---: | ---: |
| A — task only | 24 | 0 | 337,247 | 24/24 |
| B — AGENTS.md | 17 | 7 | 218,404 | 24/24 |
| C — explicit assistant file selections | 22 | 2 | 741,507 | 23/24 |
| D — canonical SMC context | 22 | 2 | 1,164,535 | 24/24 |

Answer presence is not quality or completion. C hit the generation length limit on five
attempts: four retained nonempty answers and one returned no content. In total, ten
attempts failed with `missing_output`. C's `power-curve-live-tail` attempt failed with
`ConnectionResetError` after 161.30 seconds; its missing usage remains unavailable.
No missing or truncated attempt was retried or replaced.

The post-run audit verifies every started marker against its frozen request hash, all
85 saved answers against exact raw server content, and all **576 null human-score
cells**. All 95 raw HTTP responses report `vllm-0.29.0-tp2-fd783108`; server version,
model ID and maximum window were unchanged across probes. Full metadata objects differ
in dynamic fields, so byte equality is not claimed. Canonical runtime version evidence
is unavailable, and the existing comparison command correctly withholds time/token
differences (`runtime_not_comparable`, or `incomplete_measurements` for C). The table
above shows descriptive observed totals, not an accepted causal comparison.

## Retrieval finding and remaining acceptance

C included **36/36** predeclared required paths among 82 selections; D included
**20/36** among 219 selections. D therefore missed 16 required path occurrences despite
supplying more context. Minimal required-path precision is 36/82 for C and 20/219 for D;
these ratios do not classify useful supporting files as irrelevant. The suite's empty
forbidden lists are unassessed, so zero reported forbidden inclusions does not prove
zero mock leakage. Knowledge/pattern ground truth is also unassessed.

This supports investigating D's missed required files before another model experiment.
Canonical D is the frozen Phase 4 lexical context path, not the live hybrid planner;
any retrieval change needs a separate variant and must preserve these results.
Human correctness scores, active correction time, context relevance labels, task/selection
acceptance and independent loaded-weight provenance remain open. Phase 5 is not passed.

Local review: `.smc/experiments/solar-phase5-20261008/human-review/index.html`.
Machine-readable verification: `post-run-audit.json`; individual answers and failure
flags: `human-review/answers.json`. No new model calls were made during this audit.

## Completed locally

- Isolated checkout: `.smc/workspaces/solar-phase5-20261008`, detached at
  `6574cd7c7bc06782aca6427982f6bccce65df740`.
- Separate configuration, artifact index and benchmark database. The original Solar
  checkout and configuration are unchanged.
- Exact suite, manual selections and context plan copied from the September expansion.
  All four baselines use the same model and generation configuration; timeout is fixed
  at 360 seconds. D retains the existing 131,072/32,768 context plan budgets.
- Production offline preflight: **192 checks passed**, `ready=true`, `stable=true`.
- **96 byte-exact requests** frozen using `scripts/benchmark_pilot.py`.
- Credential-pattern screening found no matches; this is not proof of secret absence.
- Read-only metadata probes of `http://192.168.30.62:8080` reported vLLM **0.29.0**,
  `unsloth/Qwen3.8-27B-NVFP4`, and a **262,144** token server window. Loaded weight
  revision has not been independently verified. These observations differ from the old
  pilot and must not be treated as identical serving conditions.

The local bundle is `.smc/experiments/solar-phase5-20261008`. Its freeze SHA-256 is
`2a67e74716f30cfb347541ebd6d61224a0be7e9c81be922e17ea0830420d08b6`.
`readiness.json` records preparation evidence; `authorization-and-scope.json` records
the user's instruction to proceed and the proposed scope, not an explicit payload
transfer approval.

## Approved live execution

Automatic approval review rejected the tokenizer call because it would transmit private
repository-derived context to the endpoint without sufficiently explicit authorization.
The user subsequently explicitly approved transmission: “to je sve bezbedan hardver,
inhouse resenja, slobodno sve posalji”. Approval is recorded in
`explicit-transfer-approval.json` for **96 tokenizer calls and 96 generation calls** to
that exact endpoint. All 96 tokenizer calls completed and all requests fit the server
window with the 32,768-token output reserve. The A–D generation pass has completed;
`execution.log`, `completion.json` and each baseline's artifacts preserve its history.

The approved local driver was started with:

```powershell
uv run --no-sync python .smc/run_phase5_20261008.py prepare
uv run --no-sync python .smc/run_phase5_20261008.py run
```

The first command verifies server chat-window fit. The second uses the existing
frozen-request runner, exports canonical traces, metrics and blank scoring sheets, then
creates the offline human-review page. Baseline order is fixed A, B, C, D for this first
pass; order effects remain a limitation. No retry or repetition is included. Inspect
existing started markers and run IDs before recovery; never replay occupied attempts.

Phase 5 acceptance still requires actual human task/selection review, rubric scores,
correction time and irrelevant-context measurements. Automated execution and this
preparation do not establish those judgments or close the empirical gate.
