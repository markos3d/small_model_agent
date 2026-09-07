# ADR-0054: Experimental controlled execution before empirical acceptance

The four-baseline empirical gate remains unmet, and the availability probes show that
structural answer validity does not establish model quality. On 2026-09-07 the user
requested continued implementation and delegated routine design decisions. We therefore
allow development of controlled execution while keeping source application disabled by
default. This supersedes the earlier prohibition on implementing Phase 8; it does not
declare Phase 5 complete or enable autonomous coding.

A model produces one bounded proposal over operator-selected existing Git files.
SMC constructs exact preimages, digests and a reviewable diff, and stores a separate
runtime session. Applying requires both `execution.enabled: true` and an explicit
`smc patches apply` invocation. Named test argv come exclusively from operator
configuration. A durable journal precedes writes, cooperating invocations use an OS
lock, and guarded rollback preserves later user edits. Recovery journals cannot expire
until restoration or explicit finalization releases them. No Git commits are automatic.

This provides a testable implementation without interpreting local tests as model-quality
evidence. Whole-file replacements are initially limited to eight small tracked UTF-8
files. Verification commands are trusted local programs, not sandboxed model tools;
unexpected tracked or untracked changes are reported and are never silently discarded.
Creation, deletion, rename and binary edits, an autonomous repair loop, and automatic
acceptance of model proposals remain outside this initial execution boundary.
