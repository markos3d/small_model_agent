from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from smc.application.explain_repository_candidate_failure import (
    DeterministicRepositoryCandidateRetrievalFailureExplainer,
    ExplainRepositoryCandidateRetrievalFailureRequest,
)
from smc.application.render_context_markdown import (
    DeterministicContextMarkdownRenderer,
    RenderContextMarkdownRequest,
)
from smc.domain.context import SerializedContext
from smc.domain.context_architecture import (
    ArchitectureConstraintsSectionPlan,
    SerializedArchitectureConstraintItem,
    SerializedArchitectureConstraintsSection,
)
from smc.domain.context_budget import ContextSectionBudgetAllocation, ContextSectionIdentity
from smc.domain.context_input import (
    LoadedRepositoryContextInput,
    LoadedRepositoryContextInputs,
    RepositoryContextInput,
    RepositoryContextInputLoadFailureCode,
    RepositoryContextInputLoadingFailure,
    RepositoryContextInputPlan,
    RepositoryContextTokenEstimationFailure,
    RepositoryContextTokenEstimationFailureCode,
    RepositoryContextTokenEstimatorIdentity,
)
from smc.domain.context_mandatory_rules import (
    MandatoryRulesSectionPlan,
    SerializedMandatoryRuleItem,
    SerializedMandatoryRulesSection,
)
from smc.domain.context_markdown import (
    CANONICAL_CONTEXT_MARKDOWN_RENDERER_V1,
    ContextMarkdownRendererIdentity,
    RenderedContextMarkdown,
)
from smc.domain.context_patterns import (
    ApprovedPatternsSectionPlan,
    SerializedApprovedPatternItem,
    SerializedApprovedPatternsSection,
)
from smc.domain.context_sections import (
    CANONICAL_CONTEXT_SECTIONS_AGGREGATION_V1,
    AggregatedContextSections,
)
from smc.domain.context_task import ContextTaskSectionPlan, SerializedContextTaskSection
from smc.domain.knowledge import (
    KnowledgeKind,
    KnowledgeOrigin,
    KnowledgePriority,
    KnowledgeStatus,
)
from smc.domain.output_contract import (
    OutputContractSectionPlan,
    OutputProhibitionIdentity,
    RequiredResponseElementIdentity,
    SerializedOutputContractSection,
    SerializedOutputProhibitionDirective,
    SerializedRequiredResponseElementDirective,
)
from smc.domain.pattern import PatternProvenance, PatternQuality, PatternStatus
from smc.domain.repository_evidence import (
    RepositoryEvidenceExcerptPlan,
    RepositoryEvidenceLineRange,
    RepositoryEvidenceRepresentationPlan,
    RepositoryEvidenceSectionBudgetHandoff,
    RepositoryWarningsSectionPlan,
    SerializedRepositoryEvidenceItem,
    SerializedRepositoryEvidenceSection,
    SerializedRepositoryWarningItem,
    SerializedRepositoryWarningsSection,
)
from smc.domain.retrieval_candidate import (
    RepositoryArtifactProvenance,
    RetrievalCandidateIdentity,
    RetrievalCandidateSource,
)
from smc.domain.retrieval_explanation import (
    RepositoryCandidateRetrievalFailure,
    RetrievalExplanationReasonCode,
    RetrievalFailureReasonCode,
)
from smc.domain.retrieval_filter import CandidateFilterReason, CandidateFilterReasonCode
from smc.domain.task_classification import (
    TaskArtifactTarget,
    TaskClassification,
    TaskIntent,
    TaskRisk,
    TaskStack,
)


def _aggregate(
    *,
    task_text: str = "Ship **filter**\r\nand ```code```\rnow",
    include_items: bool = True,
    evidence_content: str = "",
    evidence_lines: tuple[int | None, int | None] = (None, None),
    pattern_source_paths: tuple[str, ...] = (),
    maximum_context_tokens: int = 100,
) -> AggregatedContextSections:
    candidate_identity = RetrievalCandidateIdentity(
        source=RetrievalCandidateSource.REPOSITORY_ARTIFACT,
        value="src/app/`customer`.ts",
    )
    provenance = RepositoryArtifactProvenance(
        path="src/app/customer.ts",
        artifact_type="angular_component",
    )

    evidence_items: tuple[SerializedRepositoryEvidenceItem, ...] = ()
    if include_items:
        evidence_items = (
            SerializedRepositoryEvidenceItem.model_construct(
                candidate_identity=candidate_identity,
                path="src/app/customer.ts",
                inclusion_reason=RetrievalExplanationReasonCode.LEXICAL_RANK_PRESERVED,
                section_order=1,
                line_range=RepositoryEvidenceLineRange.model_construct(
                    start_line=evidence_lines[0],
                    end_line=evidence_lines[1],
                ),
                content=evidence_content,
            ),
        )
    allocation = ContextSectionBudgetAllocation.model_construct(
        maximum_context_tokens=maximum_context_tokens
    )
    handoff = RepositoryEvidenceSectionBudgetHandoff.model_construct(
        source_section_budget_allocation=allocation
    )
    representation_plan = RepositoryEvidenceRepresentationPlan.model_construct(
        source_handoff=handoff
    )
    excerpt_plan = RepositoryEvidenceExcerptPlan.model_construct(
        source_representation_plan=representation_plan
    )
    evidence = SerializedRepositoryEvidenceSection.model_construct(
        source_excerpt_plan=excerpt_plan,
        section=ContextSectionIdentity.REPOSITORY_EVIDENCE,
        items=evidence_items,
    )

    warning_items: tuple[SerializedRepositoryWarningItem, ...] = ()
    if include_items:
        warning_items = (
            SerializedRepositoryWarningItem.model_construct(
                candidate_identity=candidate_identity,
                provenance=provenance,
                path="src/app/demo.md",
                exclusion_reasons=(
                    CandidateFilterReason(
                        code=CandidateFilterReasonCode.QUALITY_NOT_ALLOWED,
                        values=("demo", "mock"),
                        detail="Looks like *demo* text.\r\nDo not use # directly.",
                    ),
                ),
                section_order=1,
            ),
        )
    warnings_plan = RepositoryWarningsSectionPlan.model_construct(
        source_repository_evidence_section=evidence
    )
    warnings = SerializedRepositoryWarningsSection.model_construct(
        source_warnings_plan=warnings_plan,
        section=ContextSectionIdentity.WARNINGS,
        items=warning_items,
    )

    required = tuple(
        SerializedRequiredResponseElementDirective.model_construct(
            identity=identity,
            section_order=position,
        )
        for position, identity in enumerate(RequiredResponseElementIdentity, start=1)
    )
    prohibitions = tuple(
        SerializedOutputProhibitionDirective.model_construct(
            identity=identity,
            section_order=position,
        )
        for position, identity in enumerate(OutputProhibitionIdentity, start=1)
    )
    output_plan = OutputContractSectionPlan.model_construct(
        source_repository_warnings_section=warnings
    )
    output_contract = SerializedOutputContractSection.model_construct(
        source_output_contract_plan=output_plan,
        section=ContextSectionIdentity.OUTPUT_CONTRACT,
        required_response_elements=required,
        prohibitions=prohibitions,
    )

    context = SerializedContext.model_construct(output_contract_section=output_contract)
    classification = TaskClassification.model_construct(
        stack=TaskStack.ANGULAR,
        intent=TaskIntent.MODIFY,
        artifact_target=TaskArtifactTarget.COMPONENT,
        feature_module=None,
        risk=TaskRisk.MEDIUM,
    )
    task_plan = ContextTaskSectionPlan.model_construct(source_context=context)
    task = SerializedContextTaskSection.model_construct(
        source_task_section_plan=task_plan,
        section=ContextSectionIdentity.TASK,
        task_text=task_text,
        classification=classification,
    )

    mandatory_items: tuple[SerializedMandatoryRuleItem, ...] = ()
    if include_items:
        mandatory_items = (
            SerializedMandatoryRuleItem.model_construct(
                id="SEC-1",
                kind=KnowledgeKind.RULE,
                priority=KnowledgePriority.MANDATORY,
                status=KnowledgeStatus.ACTIVE,
                origin=KnowledgeOrigin.COMPANY,
                source="knowledge/**rules**.md",
                content="Never # guess\r\nKeep `` literal",
                section_order=1,
            ),
        )
    mandatory_plan = MandatoryRulesSectionPlan.model_construct(source_task_section=task)
    mandatory = SerializedMandatoryRulesSection.model_construct(
        source_mandatory_rules_plan=mandatory_plan,
        section=ContextSectionIdentity.MANDATORY_RULES,
        items=mandatory_items,
    )

    architecture_items: tuple[SerializedArchitectureConstraintItem, ...] = ()
    if include_items:
        architecture_items = (
            SerializedArchitectureConstraintItem.model_construct(
                id="ADR-7",
                kind=KnowledgeKind.ARCHITECTURE_DECISION,
                priority=KnowledgePriority.RECOMMENDED,
                status=KnowledgeStatus.ACTIVE,
                origin=KnowledgeOrigin.PROJECT,
                source="docs/adr/ADR-7.md",
                content="Use a facade.\rNo HTML <tag>.",
                section_order=1,
            ),
        )
    architecture_plan = ArchitectureConstraintsSectionPlan.model_construct(
        source_mandatory_rules_section=mandatory
    )
    architecture = SerializedArchitectureConstraintsSection.model_construct(
        source_architecture_constraints_plan=architecture_plan,
        section=ContextSectionIdentity.ARCHITECTURE,
        items=architecture_items,
    )

    pattern_items: tuple[SerializedApprovedPatternItem, ...] = ()
    if include_items:
        pattern_items = (
            SerializedApprovedPatternItem.model_construct(
                id="table-filter",
                name="Table # filter\r\n`literal`",
                status=PatternStatus.APPROVED,
                quality=PatternQuality.PRODUCTION,
                intents=("add_filtering", "create_table"),
                stack={"angular": ">=17,<22", "typescript": ">=5"},
                source=PatternProvenance(repository="patterns", commit="abc123"),
                allowed_copy=("structure",),
                prohibited_copy=("identifiers", "mock_data"),
                constraints=("use_facade",),
                metadata_path="patterns/angular/table-filter/pattern.yaml",
                source_paths=pattern_source_paths,
                section_order=1,
            ),
        )
    patterns_plan = ApprovedPatternsSectionPlan.model_construct(
        source_architecture_constraints_section=architecture
    )
    patterns = SerializedApprovedPatternsSection.model_construct(
        source_approved_patterns_plan=patterns_plan,
        section=ContextSectionIdentity.PATTERNS,
        items=pattern_items,
    )

    return AggregatedContextSections.model_construct(
        source_approved_patterns_section=patterns,
        aggregation_identity=CANONICAL_CONTEXT_SECTIONS_AGGREGATION_V1,
        sections=(
            task,
            mandatory,
            architecture,
            patterns,
            evidence,
            warnings,
            output_contract,
        ),
    )


def _render(source: AggregatedContextSections) -> RenderedContextMarkdown:
    result = DeterministicContextMarkdownRenderer().render(
        RenderContextMarkdownRequest.model_construct(context_sections_result=source)
    )
    assert isinstance(result, RenderedContextMarkdown)
    return result


def test_renderer_produces_exact_complete_markdown_and_preserves_source() -> None:
    source = _aggregate()

    result = _render(source)

    assert result.source_context_sections is source
    assert result.renderer_identity is CANONICAL_CONTEXT_MARKDOWN_RENDERER_V1
    assert result.media_type == "text/markdown"
    assert (
        result.text
        == """# Task

````text
Ship **filter**
and ```code```
now
````

# Task Classification

- Stack: `angular`
- Intent: `modify`
- Artifact target: `component`
- Feature module: `none`
- Risk: `medium`

# Mandatory Rules

## Rule 1

- ID: `SEC-1`
- Kind: `rule`
- Priority: `mandatory`
- Status: `active`
- Origin: `company`

Source:

```text
knowledge/**rules**.md
```

Content:

```text
Never # guess
Keep `` literal
```

# Architecture Constraints

## Constraint 1

- ID: `ADR-7`
- Kind: `architecture_decision`
- Priority: `recommended`
- Status: `active`
- Origin: `project`

Source:

```text
docs/adr/ADR-7.md
```

Content:

```text
Use a facade.
No HTML <tag>.
```

# Approved Patterns

## Pattern 1

- ID: `table-filter`
- Status: `approved`
- Quality: `production`

Name:

```text
Table # filter
`literal`
```

### Intents

- `add_filtering`
- `create_table`

### Stack

- `angular`: `>=17,<22`
- `typescript`: `>=5`

Provenance repository:

```text
patterns
```

Provenance commit:

```text
abc123
```

### Allowed Copy

- `structure`

### Prohibited Copy

- `identifiers`
- `mock_data`

### Constraints

- `use_facade`

Metadata path:

```text
patterns/angular/table-filter/pattern.yaml
```

### Source Paths

_None._

# Relevant Repository Evidence

## Repository Evidence 1

Candidate source: `repository_artifact`

Candidate value:

```text
src/app/`customer`.ts
```

Path:

```text
src/app/customer.ts
```

Inclusion reason: `lexical_rank_preserved`

Lines: `none`

Content:

```text

```

# Excluded or Dangerous Examples

## Warning 1

Candidate source: `repository_artifact`

Candidate value:

```text
src/app/`customer`.ts
```

Path:

```text
src/app/demo.md
```

### Reason 1

Code: `quality_not_allowed`

### Values

Value 1:

```text
demo
```

Value 2:

```text
mock
```

Detail:

```text
Looks like *demo* text.
Do not use # directly.
```

# Output Contract

## Return

1. Concise task interpretation.
2. Files that should change.
3. Implementation plan.
4. Risks and unknowns.

## Prohibitions

- Do not write code.
- Do not call tools not listed by the runtime.
"""
    )
    assert "\r" not in result.text
    assert result.text.endswith("\n") and not result.text.endswith("\n\n")


def test_renderer_emits_exact_empty_item_sections() -> None:
    result = _render(_aggregate(task_text="One task", include_items=False))

    assert (
        result.text
        == """# Task

```text
One task
```

# Task Classification

- Stack: `angular`
- Intent: `modify`
- Artifact target: `component`
- Feature module: `none`
- Risk: `medium`

# Mandatory Rules

_None._

# Architecture Constraints

_None._

# Approved Patterns

_None._

# Relevant Repository Evidence

_None._

# Excluded or Dangerous Examples

_None._

# Output Contract

## Return

1. Concise task interpretation.
2. Files that should change.
3. Implementation plan.
4. Risks and unknowns.

## Prohibitions

- Do not write code.
- Do not call tools not listed by the runtime.
"""
    )


def test_renderer_projects_numbered_source_paths_and_inclusive_lines() -> None:
    result = _render(
        _aggregate(
            evidence_content="first\nsecond\n",
            evidence_lines=(3, 4),
            pattern_source_paths=(
                "patterns/angular/table-filter/component.html",
                "patterns/angular/table-filter/component.ts",
            ),
        )
    )

    assert (
        """### Source Paths

Source path 1:

```text
patterns/angular/table-filter/component.html
```

Source path 2:

```text
patterns/angular/table-filter/component.ts
```"""
        in result.text
    )
    assert (
        """Lines: `3-4`

Content:

```text
first
second
```"""
        in result.text
    )


def test_request_result_and_identity_are_closed_versioned_and_immutable() -> None:
    source = _aggregate()
    request_source = _upstream_failures()[0]
    request = RenderContextMarkdownRequest(context_sections_result=request_source)
    result = _render(source)
    values: dict[str, Any] = {
        "source_context_sections": source,
        "renderer_identity": result.renderer_identity,
        "media_type": result.media_type,
        "text": result.text,
    }

    with pytest.raises(ValidationError, match="supported renderer identity"):
        RenderedContextMarkdown.model_validate(
            {
                **values,
                "renderer_identity": {"name": "canonical_context_markdown", "version": 2},
            }
        )
    with pytest.raises(ValidationError, match="text/markdown media type"):
        RenderedContextMarkdown.model_validate({**values, "media_type": "text/plain"})
    with pytest.raises(ValidationError, match="exact version 1 source projection"):
        RenderedContextMarkdown.model_validate({**values, "text": result.text + "\n"})
    with pytest.raises(ValidationError):
        RenderedContextMarkdown.model_validate(
            {
                **values,
                "source_context_sections": source.source_approved_patterns_section,
            }
        )
    with pytest.raises(ValidationError):
        ContextMarkdownRendererIdentity.model_validate({"name": "Canonical Markdown", "version": 1})
    with pytest.raises(ValidationError):
        RenderedContextMarkdown.model_validate({**values, "unknown": "rejected"})
    with pytest.raises(ValidationError):
        RenderContextMarkdownRequest.model_validate(
            {"context_sections_result": request_source, "unknown": "rejected"}
        )
    with pytest.raises(ValidationError):
        result.text = "changed"
    with pytest.raises(ValidationError):
        request.context_sections_result = request_source
    with pytest.raises(ValidationError):
        result.renderer_identity.version = 2


def _upstream_failures() -> tuple[
    RepositoryCandidateRetrievalFailure,
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
]:
    retrieval = DeterministicRepositoryCandidateRetrievalFailureExplainer().explain(
        ExplainRepositoryCandidateRetrievalFailureRequest(
            reason=RetrievalFailureReasonCode.TASK_TEXT_INVALID
        )
    )
    planned_input = RepositoryContextInput.model_construct()
    plan = RepositoryContextInputPlan.model_construct(planned_inputs=(planned_input,))
    loading = RepositoryContextInputLoadingFailure.model_construct(
        source_plan=plan,
        failed_input=planned_input,
        failure=RepositoryContextInputLoadFailureCode.MISSING_INPUT,
    )
    loaded_input = LoadedRepositoryContextInput.model_construct()
    loaded_inputs = LoadedRepositoryContextInputs.model_construct(loaded_inputs=(loaded_input,))
    estimation = RepositoryContextTokenEstimationFailure.model_construct(
        source_loaded_inputs=loaded_inputs,
        estimator_identity=RepositoryContextTokenEstimatorIdentity(
            name="test_estimator",
            version=1,
        ),
        failed_input=loaded_input,
        input_order=1,
        failure=RepositoryContextTokenEstimationFailureCode.MISSING_ESTIMATE,
    )
    return retrieval, loading, estimation


@pytest.mark.parametrize("failure", _upstream_failures())
def test_renderer_passes_each_upstream_failure_through_by_identity(failure: object) -> None:
    result = DeterministicContextMarkdownRenderer().render(
        RenderContextMarkdownRequest(context_sections_result=failure)  # type: ignore[arg-type]
    )

    assert result is failure
