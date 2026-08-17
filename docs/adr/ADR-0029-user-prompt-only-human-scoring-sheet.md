# ADR-0029 — User-Prompt-Only Human Scoring Sheet

## Status

Accepted for the Phase 5 version 1 human scoring sheet projected from one
stored `user_prompt_only` trace set. Human-score ingestion, scorer identity,
authentication, timestamps, lifecycle, retention, aggregation, and report
generation remain unresolved.

## Context

ADR-0019 identifies one stored task trace by `(run_id, task_id)` and one
complete stored trace set by `run_id`. ADR-0020 fixes the authoritative stored
trace-set document, including the benchmark suite, task prompts and expected
evidence, boundary-crossing invocation results, and runtime observations.
ADR-0021 through ADR-0025 implement immutable lookup of that evidence from the
benchmark trace database. ADR-0028 exposes production suite execution at the
CLI but deliberately defers human scoring and reports.

The benchmark vocabulary already names six human-evaluation dimensions and a
closed integer scale from 0 through 4: task understanding, selected files,
selected patterns, rule compliance, plan feasibility, and risk awareness. It
does not yet define the artifact a reviewer receives, which stored evidence is
safe and useful to expose, how editable scores retain trace identity, or how a
stored run reaches that artifact.

The human boundary must not become another retrieval scorer. The automated
`exact_benchmark_retrieval_scorer` compares explicit retrieval observations
with expected evidence and produces exact numerator/denominator records. A
human instead judges the model result against the task and its ground truth;
the two evidence chains have different authorities and must remain separate.

Alternatives considered and rejected:

- **Extending the canonical stored trace-set JSON with score fields** is
  rejected. Stored trace evidence is immutable, byte equality is its accepted
  equality judgment, and human judgments occur after execution.
- **CSV** is rejected. Multiline prompts and outputs plus structured expected
  evidence require escaping that obscures review and cannot retain the nested
  evidence without a second encoding.
- **Markdown with informal score blanks** is rejected. It is readable but does
  not give score values or trace bindings an exact machine-checkable shape.
- **Projecting runtime observations or the stored source path** is rejected.
  None of the six rubric dimensions requires host paths, latency, token usage,
  runtime version, or termination detail, and displaying them can bias a
  quality judgment.
- **Computing retrieval metrics or pre-filling human scores from expected
  evidence** is rejected. It would merge independent contracts and turn a
  human judgment into an automated derivation.
- **Writing a destination file inside the command** is rejected. Overwrite,
  atomicity, destination identity, and retention policy are unrelated to the
  scoring contract; exact document bytes on standard output can be redirected
  by the caller without granting the application filesystem-write authority.

## Decision

### Evidence projection

One sheet projects exactly one complete canonical stored
`UserPromptOnlyTraceSet`. The root projects:

1. the document `format_identity`
2. the stored `run_id`
3. the source suite's stable `suite_id`
4. the fixed `user_prompt_only` baseline identity
5. the exact model-weights identity as `repository_id` and the immutable
   40-hex Hugging Face Git `revision`
6. one `task_scoring_items` entry per stored trace, in canonical trace order

Each task item projects:

- `trace_identity`, with both `run_id` and `task_id`, making the editable
  score binding exactly the ADR-0019 trace key
- `task`, containing the task category, exact prompt, repository version, and
  complete expected evidence (`required_artifact_paths`,
  `forbidden_artifact_paths`, `required_knowledge_ids`, and
  `required_pattern_ids`)
- `invocation_result`, containing the closed outcome and either the exact
  successful `output_text` or the sanitized closed failure `reason`
- `scores`, containing the six rubric fields in their documented order

The projected checkpoint is exactly `unsloth/Qwen3.8-27B-NVFP4` at revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`. The repository name alone,
configured served-model ID, tokenizer digest, branch, tag, or another
checkpoint is never a substitute for this weights identity.

The sheet deliberately omits the trace-set source path; loader, decoder,
preparation, invocation, observation, trace, and storage contract identities;
system-prompt and generation fields already fixed by version 1; endpoint and
served-model configuration; runtime identity and version; elapsed time; token
counts; termination evidence; storage details; and every automated retrieval
observation, score, aggregation, and comparison. It also contains no overall
score, derived total, average, pass/fail judgment, free-form note, correction
time, reviewer identity, signature, timestamp, or status.

### Scores and trace binding

The six score fields are exactly:

1. `task_understanding`
2. `selected_files`
3. `selected_patterns`
4. `rule_compliance`
5. `plan_feasibility`
6. `risk_awareness`

Each value is either JSON `null`, meaning unscored, or a strict JSON integer
from 0 through 4 inclusive. Booleans and floating-point values are not scores.
The producer initializes every field to `null`; a human completes the sheet by
replacing individual `null` values with integers. The enclosing
`trace_identity` binds all six values to exactly one `(run_id, task_id)`.
Task items are complete, unique, and in canonical stored trace order, so a
sheet cannot silently omit, duplicate, invent, or reorder a stored trace.

Version 1 defines production of the editable sheet only. It does not decode,
validate, ingest, authenticate, persist, aggregate, or report a human-edited
sheet. Those operations require later decisions and cannot infer authorship or
completion from non-null fields.

### Exact document

The document identity is
`canonical_user_prompt_only_human_scoring_sheet_json` version 1. A produced
sheet is one JSON object encoded as UTF-8 without BOM, with ASCII escaping,
two-space indentation, the exact field order declared above and below, LF line
endings, and exactly one terminal LF. Object keys are never sorted.

The exact root and nested field shape is:

```json
{
  "format_identity": {"name": "canonical_user_prompt_only_human_scoring_sheet_json", "version": 1},
  "run_id": "run_123",
  "suite_id": "suite_123",
  "baseline_identity": "user_prompt_only",
  "model_checkpoint": {
    "repository_id": "unsloth/Qwen3.8-27B-NVFP4",
    "revision": "7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108"
  },
  "task_scoring_items": [
    {
      "trace_identity": {"run_id": "run_123", "task_id": "task_123"},
      "task": {
        "category": "angular_component_modification",
        "prompt": "The exact benchmark prompt.",
        "repository_version": "abc123",
        "expected_evidence": {
          "required_artifact_paths": ["src/example.ts"],
          "forbidden_artifact_paths": [],
          "required_knowledge_ids": [],
          "required_pattern_ids": []
        }
      },
      "invocation_result": {"outcome": "succeeded", "output_text": "Exact model output."},
      "scores": {
        "task_understanding": null,
        "selected_files": null,
        "selected_patterns": null,
        "rule_compliance": null,
        "plan_feasibility": null,
        "risk_awareness": null
      }
    }
  ]
}
```

For a failed boundary-crossing attempt, `invocation_result` is exactly
`{"outcome":"failed","reason":"<closed reason>"}` at its indented location;
`output_text` is absent. No other conditional shape exists.

### Application and CLI production

One application coordinator consumes an explicit `run_id` and the existing
`UserPromptOnlyTraceSetStorageCoordinator`. It validates the ID with the shared
ADR-0019 run-ID rule before storage access, calls the existing `get` operation
exactly once, passes `not_found`, `storage_unavailable`, and
`invalid_stored_evidence` results through unchanged, and projects a found
trace set without mutation. Its only new closed production failure is
`invalid_run_id`; a noncanonical found trace set is already closed by the
storage coordinator and is not reclassified.

The composition root adds a read-only builder from loaded workspace
configuration. It constructs the existing SQLite store at the resolved
`storage.benchmark_traces_path`, never constructs a runner, and checks that the
database is an existing regular file before opening it. A missing file raises
one sanitized scoring-sheet precondition with code
`missing_benchmark_trace_database` and the existing corrective action to run
`smc init`; the command never creates or migrates a database.

The CLI command is:

```bash
smc benchmark scoring-sheet [PATH] --run-id RUN_ID
```

`PATH` is the repository root and defaults to `.`. `--run-id` is required and
passed verbatim to the application coordinator. Success writes the exact
document text to standard output with no Rich rendering and exits 0. The
command has no `--format`, output-path, score, reviewer, or timestamp option.
The caller may redirect stdout to a file.

Every closed non-document result exits under the new
`BENCHMARK_SCORING_SHEET_FAILURE = 6` code and emits only the closed contract,
outcome, reason, and run ID already present in the result. The missing-database
precondition also exits 6 with its closed code and corrective action.
`ConfigurationError` keeps exit 2; an unexpected exception keeps exit 1 and
the existing `--debug` re-raise behavior. Failures write no partial sheet,
trace document, prompt, model output, stored bytes, endpoint, path, or exception
text to standard output.

### Separation from automated retrieval scoring

The sheet domain and producer do not import, construct, call, wrap, persist, or
alter `BenchmarkRetrievalObservation`, `BenchmarkRetrievalScore`,
`BenchmarkRetrievalScoreSet`, any retrieval aggregation, or their scorer. The
projected expected evidence is reviewer reference copied from the immutable
benchmark task, not an observation and not a score. Human rubric integers have
no numerator, denominator, threshold, or conversion into retrieval metrics.
Any later report that combines the two requires a separate decision.

## Constraints

- ADR-0019 through ADR-0028 remain unchanged; this decision adds a read-only
  projection over their completed stored evidence.
- The stored trace-set document stays authoritative and byte-immutable; a
  scoring sheet is never stored in `user_prompt_only_trace_sets`.
- Every produced item retains its exact `(run_id, task_id)` identity, canonical
  task order, task ground truth, and invocation outcome.
- The checkpoint revision remains exactly
  `7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108` and is projected as the
  model-weights identity.
- The command is read-only and performs no model or network access. Tests use
  existing in-memory or temporary SQLite seams and no real network access.
- Authentication, scorer identity, timestamps, lifecycle, retention, score
  ingestion, completed-sheet persistence, aggregation, correction time, and
  report generation remain deferred.

## Consequences

Positive:

- a reviewer receives the exact task, ground truth, and model result needed for
  the established rubric without host or runtime noise
- every editable score stays explicitly attached to the immutable stored trace
  key, even after the document leaves the process
- stdout production keeps the implementation read-only and allows ordinary
  shell redirection without inventing file lifecycle rules
- automated retrieval evidence and subjective human judgment remain separate
  contracts with no implicit conversion between them

Negative:

- version 1 cannot prove who filled a sheet, when it was filled, or whether all
  fields are complete
- the exact model output and benchmark ground truth make sheets sensitive
  review artifacts whose external access control remains the caller's concern
- consumers cannot yet submit a completed sheet back to SMC or generate a
  combined report
- pretty JSON is larger than compact JSON, accepted in exchange for direct
  human editability
