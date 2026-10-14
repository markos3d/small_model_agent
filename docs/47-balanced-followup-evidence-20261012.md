# Preserving cited context during follow-up — 2026-10-12

The planner previously kept two initial files, followed by every follow-up hit, then the
remaining initial files. A broad follow-up could remove an already cited backend service
from the 16-file context. In the forecast diagnostic, the final answer consequently treated
the existing resolution guard as unknown.

## Retained implementation

The first two initial anchors remain first. The highest-ranked genuinely new file follows,
then remaining initial files cited by the validated first-round proposal, remaining new
files, and uncited initial files. Citation priority follows original retrieval order;
source IDs are resolved against that round, never treated as paths supplied by the model.
Repeated paths merge actual numbered lines without occupying a new-file slot.

This is the current follow-up policy for lexical and hybrid retrieval. Lexical excerpt
compaction remains the default; parser-backed body selection remains explicitly opt-in.
Token budgeting can still remove sources or cited lines. This is priority, not a guarantee
that every previously cited file fits. Source eligibility, original migration scope,
fingerprint checks, mandatory instructions and strict answer validation remain enforced.

Four added regressions cover a 30-file follow-up flood, real planner preservation of a
low-ranked cited backend, repeated-path enrichment, and admission of a new file when all
16 original files are cited. Existing tests cover scope, budgets and invalid follow-ups.

## Rejected broader candidate

An initial candidate alternated every remaining original file with new files, prioritizing
citations among the originals. Its independent flood test passed, and syntax-mode validity
was 3/4 versus control 2/4. However, a report answer recommended a mismatch guard before
checking its missing backend evidence. A default lexical live-tail answer lost the actual
`computeIfAbsent` line and relied more heavily on hypotheses. Keeping more original files
did not ensure useful implementation bodies. That broader policy is rejected.

Its exact source hash is verified against the captured specification and its code is saved
at `.smc/experiments/cited-context-20261012/rejected-balanced-planning-evidence.py`.
All 12 control/broad-candidate plans, requests, responses and exact session exports remain
in the four `solar-live-balanced-*20261012` bundles. These are historical experiments,
not the retained implementation.

## Final four-task diagnostic

| Task / excerpt mode | Control | Retained cited-context policy | Content observation |
| --- | --- | --- | --- |
| Forecast resolution / syntax | valid | valid | Retains the cited backend and recognizes the existing PT15M/P1D guard; proposes investigation before changes. |
| Active acknowledgement / syntax | valid | valid | Recognizes the existing failure event; company-ID guards remain insufficient for A-to-B-to-A operation ownership. |
| Threshold inheritance / lexical | invalid | invalid | First response remains citation-invalid; no follow-up executes, so the policy cannot affect it. |
| Power-curve live tail / lexical | valid | valid | Preserves the actual `computeIfAbsent` line and half-open window; mapped-null behavior and some signature-based claims remain incomplete. |

Both policies deliver 3/4 structurally valid plans on these four tasks. No overall reliability
increase is claimed. All first messages match; three first raw answers match, with active
acknowledgement differing. These are exposed diagnostics against previously inspected
sources, not blinded/independent holdout results or a replacement 24-task benchmark.
Parser-mode improvements do not justify enabling that mode by default.

All 16 final raw outputs across the control, rejected and retained trials were read.
The separate AI review records retained text hashes, verified source references and
limitations at `.smc/experiments/cited-context-20261012/semantic-review.json`.
No human scores or semantic acceptance threshold were filled or invented.

## Verification and next boundary

The retained code passes lint, formatting, strict typing, both architecture contracts and
**1,942 tests**, with **15 Windows skips**. The initial final-check attempt stopped only on
test formatting; both logs are retained. Final log:
`.smc/cited-context-check-final-20261012.log`.

All **192 canonical preparations remain identical**. Request/response audits verify exact
prompt hashes, actual output budgets and saved text. Every one of the 16 plans round-trips
through its persisted session. Solar source and configuration are unchanged. The original
testing ZIP and blank human sheets remain preserved snapshots.

Structural citation failures before follow-up, incomplete body evidence, and semantic
operation-ownership/contract mistakes remain open quality work. The existing 24-task
13-valid/11-invalid batch remains historical evidence; this four-task diagnostic cannot
update its totals or close Phase 5 human acceptance.
