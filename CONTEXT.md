# Small Model Context Runtime

This context describes the evidence and decisions used to build bounded,
repository-informed context for smaller coding models.

## Language

**Markdown budget response**:
The post-accounting determination that preserves an already within-budget result
or rejects an exceeds-budget result while retaining its exact evidence.
_Avoid_: Over-budget recovery, Markdown accounting

**Markdown budget exceeded failure**:
The terminal fail-closed response that retains one exact successful
exceeds-budget Markdown accounting result.
_Avoid_: Estimation failure, retry request, mutated accounting

**Independent JSON context representation**:
The machine-readable context projection rendered directly from the exact
aggregated context sections under its own versioned contract and evidence.
_Avoid_: Markdown serialization, Markdown fallback, shared format accounting

**Independent JSON full-packet accounting**:
The JSON-specific estimate and budget-fit evidence for one complete exact
independent JSON context representation.
_Avoid_: Markdown accounting, section-estimate sum, shared format accounting
