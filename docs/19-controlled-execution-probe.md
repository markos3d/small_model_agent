# Controlled execution live probe — 2026-09-07

The experimental workflow was exercised against `unsloth/Qwen3.8-27B-NVFP4` at the
existing configured endpoint using a new, isolated synthetic Git repository. The task
was to replace subtraction with addition in a two-line Python function. This is a smoke
probe of runtime integration, not a canonical benchmark or evidence of real-work quality.

The first response used `explanation` and a file mapping rather than the required
`rationale` and file array. Local validation rejected it before source application.
Including the exact schema in the counted prompt resolved the shape ambiguity.

A subsequent response had the required shape but contained bare `n` characters where
source line breaks belonged. The configured Python check failed with a syntax error,
and automatic rollback restored the exact original file. The retained session is
`0d5d3d706a5b44fe803131fdb39c07b1` in that synthetic probe's runtime store.

A captured differential used identical task messages and generation settings:

| Response mode | Result |
| --- | --- |
| Full JSON schema with string-length constraints | Corrupted newline escapes; invalid Python |
| JSON object | Valid Python with decoded newline escapes |
| Prompt-only format | Valid Python with decoded newline escapes |
| JSON schema with string-length constraints removed | Valid Python |

The raw response already contained the corrupted string, before local JSON decoding.
These observations isolate an incompatibility with the endpoint's handling of
string-length constraints; they do not establish the internal decoder implementation's
root cause. The patch-specific adapter now removes only those constraints from the
transport schema. Required fields, object closure and array constraints remain in the
server schema; the full original Pydantic schema still validates the returned proposal.
Regression coverage checks preservation of newlines, tabs, quotes and backslashes,
unchanged local length bounds, and rejection of the original wrong response shape.

The final production-path probe completed generation, explicit application, configured
arithmetic tests and exact-byte rollback, with unchanged Git HEAD. Its runtime session
is `fe014f4b93e5429e8a6bfbe9ca6ac17e`. Local evidence files, excluded from version control:

- `.smc/reports/controlled-execution-live-03146b326c6942d4adf282e751e93c9a.json`: rejected shape.
- `.smc/reports/controlled-execution-live-2344792762f14f22ade8fdc7b80bf246.json`: test failure and rollback.
- `.smc/reports/patch-schema-differential.json`: identical-prompt response-mode comparison.
- `.smc/reports/patch-schema-string-lengths.json`: isolated string-length constraint comparison.
- `.smc/reports/controlled-execution-live-ca00936cb4874b87aa51caf744d647b7.json`: successful complete workflow.

That final generation used 418 prompt tokens and 281 completion tokens. The session was
also read successfully through the production `smc review` command. The final complete
quality check passed lint, formatting, strict typing, both import contracts and 1,585
tests; 14 symlink tests were skipped for missing Windows privileges.

The probes changed only their synthetic repositories. Application remains disabled by
default, and the four-baseline empirical gate remains unmet. See the
[execution guide](18-controlled-execution.md) for operational boundaries and recovery.
