# Experimental controlled execution

`smc execute` generates a patch preview over explicitly selected existing Git files.
It saves the proposal and unified diff to `.smc/runtime-sessions.db`; it does not apply
the patch. The feature is experimental and does not mean the empirical benchmark passed.
The development decision is recorded in [ADR-0054](adr/ADR-0054-experimental-controlled-execution.md).

## Generate and review

Initialize SMC in a Git repository with a commit. Commit or otherwise resolve existing
working-tree changes before preparing a patch. Generated `.smc` metadata is excluded
from the cleanliness requirement. An index scan is not required for this explicit-file
workflow; `smc plan` remains the broader indexed investigation workflow.

```powershell
uv run smc execute "Fix the requested behavior" --project C:/path/to/project --allow-path src/example.py
uv run smc review SESSION_ID --project C:/path/to/project
```

Repeat `--allow-path` for each allowed file. The runtime reads complete file contents and
applicable root/ancestor `AGENTS.md` and linked scoped instructions, counts the exact
chat messages using the configured `benchmark.runner` endpoint, and makes one structured
generation call. Defaults are a 32,768-token total window and an 8,192-token output reserve;
use `--maximum-tokens` and `--maximum-output` to change them. Thinking is enabled.
Over-budget inputs, incomplete output and invalid or out-of-scope proposals fail closed.
The runtime does not retry, expand scope or choose test commands from model output.

The complete response schema is included in the counted prompt. On the tested Qwen/vLLM
endpoint, string-length constraints in the server-side schema corrupted JSON newline
escapes inside source strings. The patch adapter therefore sends the structural schema
without those string-length constraints; the original complete schema, including all
length bounds, is validated locally. This is a fixed transport policy, not a retry or
automatic fallback. Planning keeps its existing transport. The observed comparison is
recorded in [the execution probe](19-controlled-execution-probe.md).

For offline integration, provide `--proposal C:/path/to/proposal.json` with this shape:

```json
{
  "rationale": "Correct the arithmetic in the selected function.",
  "files": [
    {"path": "src/example.py", "content": "def add(left, right):\n    return left + right\n"}
  ]
}
```

Each `content` is the complete replacement file. Keep proposal files outside the source
tree or under `.smc` so they do not make the working tree dirty. The host constructs
the preimages and hashes itself. Imported proposals make no model call. Both modes save
generation provenance and return the session ID. `--format json` returns the full artifact.

## Apply, verify and recover

Set the following in the target project's `.smc/config.yaml` when explicitly trying
application. Existing projects and newly generated configurations default to disabled.

```yaml
execution:
  enabled: true
  test_commands:
    unit: [python, -m, pytest, tests/unit]
  test_timeout_seconds: 120
  test_output_bytes: 65536
```

Test commands are trusted operator-owned argument arrays, launched in the project root
without an implicit shell. Prefer an absolute interpreter/executable path for reproducible
environments. Windows `.cmd` and `.bat` entry points are rejected; use an executable.
All configured commands run in order, stopping at the first failure. With no configured
commands the artifact explicitly says `verification: not_run`.

```powershell
uv run smc patches apply SESSION_ID --project C:/path/to/project
uv run smc review SESSION_ID --project C:/path/to/project --format json
uv run smc patches rollback SESSION_ID --project C:/path/to/project
# Or, after accepting the applied changes, release recovery retention:
uv run smc patches finalize SESSION_ID --project C:/path/to/project
```

Apply rechecks repository identity, Git HEAD, working-tree cleanliness, tracked paths and
exact current bytes. The journal enters `applying` before the first write. Each file is
replaced via a flushed temporary file; original UTF-8 BOMs and line endings survive
rollback exactly. Permissions are preserved. The model can change line endings in its
proposal, so review the diff before application.

Verification records command argv, exit codes, bounded combined output and duration.
Timeout or output overflow terminates the owned process tree and fails verification.
Test failure triggers guarded rollback. Changed patch contents, newly dirty paths outside
the patch and Git index changes also fail verification. Verification programs run with
the operator's local privileges: they are not an OS sandbox and can have side effects
outside the project or in ignored files that Git cannot observe. SMC does not delete such
side effects or silently reset the index. `source_modified` remains true when detected
working-tree changes remain after restoring the patch.

Rollback works even after execution is disabled. It first validates every patch file:
each must still contain either its recorded original or replacement bytes. A conflict
leaves `recovery_required` and preserves the later edit. Restore conflicting files to
one of those recorded versions before retrying. A changed HEAD also blocks rollback;
finalization can accept unchanged patch bytes after an operator-created commit.

Prepared sessions expire after 72 hours. `sessions clean` and direct store deletion
retain `applying`, `applied` and `recovery_required` journals, regardless of age. After a
process interruption, inspect the session and invoke rollback. A crash during temporary
file creation can leave a `.smc-patch-*` file; cleanup of that file is manual. Finalization
keeps the source changes, disables rollback for that session and allows ordinary expiry.

## Limits

- One to eight explicitly allowed, existing, tracked regular files; each at most 200,000
  Unicode characters and 800,000 UTF-8 bytes. Model input is capped at 2 MB before tokenization.
- No creation, deletion, rename, binary/NUL content, symlink, junction, hardlink, submodule,
  path traversal or changes under `.git` / `.smc`.
- Multi-file writes use a recovery journal, not an atomic filesystem transaction. The
  lock serializes cooperating SMC processes; external editors are checked immediately
  before replacement but do not participate in that lock.
- No automatic commits, autonomous write tools, model-selected commands or automatic
  repair. Passing verification is not semantic proof and does not satisfy Phase 5.

Git integration tests cover preview/application, exact-byte rollback, partial failure,
interruption recovery, persistence failure, concurrent invocations, expiry protection,
external edits, test limits, verification side effects, and the actual CLI workflow.
