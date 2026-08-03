from __future__ import annotations

import pytest
from pydantic import ValidationError

from smc.application.explain_repository_candidate_failure import (
    DeterministicRepositoryCandidateRetrievalFailureExplainer,
    ExplainRepositoryCandidateRetrievalFailureRequest,
)
from smc.application.plan_context_approved_patterns_section import (
    DeterministicContextApprovedPatternsSectionPlanner,
    PlanContextApprovedPatternsSectionRequest,
)
from smc.domain.context_architecture import (
    ARCHITECTURE_CONSTRAINTS_SECTION_PLANNER_V1,
    CANONICAL_ARCHITECTURE_CONSTRAINTS_SECTION_SERIALIZER_V1,
    ArchitectureConstraintsSectionPlan,
    SerializedArchitectureConstraintsSection,
)
from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_patterns import (
    ApprovedPatternsSectionPlan,
    PatternExclusionReason,
    PatternSelectionOutcome,
    PatternStackCompatibilityCheck,
    ProjectStackVersion,
    StackCompatibilityOutcome,
)
from smc.domain.pattern import Pattern
from smc.domain.retrieval_explanation import RetrievalFailureReasonCode


def _architecture_section() -> SerializedArchitectureConstraintsSection:
    architecture_plan = ArchitectureConstraintsSectionPlan.model_construct(
        source_mandatory_rules_section=None,
        planner_identity=ARCHITECTURE_CONSTRAINTS_SECTION_PLANNER_V1,
        section=ContextSectionIdentity.ARCHITECTURE,
        architecture_constraints=(),
        excluded_as_mandatory_rule_ids=(),
    )
    return SerializedArchitectureConstraintsSection.model_construct(
        source_architecture_constraints_plan=architecture_plan,
        serializer_identity=CANONICAL_ARCHITECTURE_CONSTRAINTS_SECTION_SERIALIZER_V1,
        section=ContextSectionIdentity.ARCHITECTURE,
        items=(),
        excluded_as_mandatory_rule_ids=(),
    )


def _pattern(
    identifier: str,
    *,
    status: str = "approved",
    intents: tuple[str, ...] = ("add_filtering",),
    stack: dict[str, str] | None = None,
) -> Pattern:
    return Pattern.model_validate(
        {
            "id": identifier,
            "name": f"Pattern {identifier}",
            "status": status,
            "quality": "production",
            "intents": intents,
            "stack": stack or {"angular": ">=17"},
            "source": {"repository": "customer-portal", "commit": "abc123"},
            "allowed_copy": ["structure"],
            "prohibited_copy": ["identifiers", "mock_data"],
            "constraints": ["use_facade"],
            "metadata_path": f"patterns/angular/{identifier}/pattern.yaml",
            "source_paths": [f"patterns/angular/{identifier}/component.ts"],
        }
    )


def _plan(
    patterns: tuple[Pattern, ...],
    *,
    task_intents: tuple[str, ...] = ("add_filtering",),
    project_stack_versions: dict[str, str] | None = None,
) -> ApprovedPatternsSectionPlan:
    stack_versions = project_stack_versions or {"angular": "21"}
    result = DeterministicContextApprovedPatternsSectionPlanner().plan(
        PlanContextApprovedPatternsSectionRequest(
            architecture_constraints_section_result=_architecture_section(),
            pattern_inventory=patterns,
            task_intents=task_intents,
            project_stack_versions=tuple(
                ProjectStackVersion(stack=stack, version=version)
                for stack, version in stack_versions.items()
            ),
        )
    )
    assert isinstance(result, ApprovedPatternsSectionPlan)
    return result


def test_selects_approved_intent_and_stack_compatible_patterns_in_canonical_order() -> None:
    second = _pattern("z-pattern", stack={"angular": ">=21,<22", "java": ">=21"})
    first = _pattern("a-pattern", intents=("create_table", "add_filtering"))

    result = _plan(
        (second, first),
        project_stack_versions={"java": "21.0.2", "angular": "21.1"},
    )

    assert (
        result.source_architecture_constraints_section.section
        is ContextSectionIdentity.ARCHITECTURE
    )
    assert result.pattern_inventory == (second, first)
    assert result.task_intents == ("add_filtering",)
    assert result.project_stack_versions == (
        ProjectStackVersion(stack="angular", version="21.1"),
        ProjectStackVersion(stack="java", version="21.0.2"),
    )
    assert result.selected_patterns == (first, second)
    assert tuple(decision.pattern.id for decision in result.decisions) == (
        "a-pattern",
        "z-pattern",
    )
    assert all(
        decision.outcome is PatternSelectionOutcome.SELECTED for decision in result.decisions
    )
    assert result.decisions[0].matched_intents == ("add_filtering",)
    assert tuple(check.outcome for check in result.decisions[1].stack_checks) == (
        StackCompatibilityOutcome.COMPATIBLE,
        StackCompatibilityOutcome.COMPATIBLE,
    )


def test_exposes_every_exclusion_reason_without_fallback_selection() -> None:
    deprecated = _pattern("deprecated", status="deprecated")
    wrong_intent = _pattern("wrong-intent", intents=("create_table",))
    missing_stack = _pattern("missing-stack", stack={"spring": ">=3.3"})
    old_stack = _pattern("old-stack", stack={"angular": ">=22"})
    unsupported = _pattern("unsupported", stack={"angular": "^21"})

    result = _plan((unsupported, old_stack, missing_stack, wrong_intent, deprecated))

    assert result.selected_patterns == ()
    decisions = {decision.pattern.id: decision for decision in result.decisions}
    assert decisions["deprecated"].exclusion_reasons == (PatternExclusionReason.NOT_APPROVED,)
    assert decisions["wrong-intent"].exclusion_reasons == (PatternExclusionReason.INTENT_MISMATCH,)
    assert decisions["missing-stack"].exclusion_reasons == (
        PatternExclusionReason.STACK_NOT_DETECTED,
    )
    assert decisions["old-stack"].exclusion_reasons == (
        PatternExclusionReason.STACK_VERSION_INCOMPATIBLE,
    )
    assert decisions["unsupported"].exclusion_reasons == (
        PatternExclusionReason.STACK_CONSTRAINT_UNSUPPORTED,
    )
    assert decisions["missing-stack"].stack_checks[0].actual_version is None
    assert (
        decisions["old-stack"].stack_checks[0].outcome
        is StackCompatibilityOutcome.VERSION_INCOMPATIBLE
    )


def test_all_pattern_stack_requirements_are_conjunctive() -> None:
    pattern = _pattern("mixed", stack={"angular": ">=17", "java": ">=21"})

    result = _plan(patterns=(pattern,), project_stack_versions={"angular": "21", "java": "17"})

    assert result.selected_patterns == ()
    assert result.decisions[0].exclusion_reasons == (
        PatternExclusionReason.STACK_VERSION_INCOMPATIBLE,
    )


def test_existing_failure_passes_through_by_identity() -> None:
    failure = DeterministicRepositoryCandidateRetrievalFailureExplainer().explain(
        ExplainRepositoryCandidateRetrievalFailureRequest(
            reason=RetrievalFailureReasonCode.TASK_TEXT_INVALID
        )
    )

    result = DeterministicContextApprovedPatternsSectionPlanner().plan(
        PlanContextApprovedPatternsSectionRequest(
            architecture_constraints_section_result=failure,
            pattern_inventory=(_pattern("pattern"),),
            task_intents=("add_filtering",),
            project_stack_versions=(ProjectStackVersion(stack="angular", version="21"),),
        )
    )

    assert result is failure


def test_plan_and_request_are_closed_versioned_and_immutable() -> None:
    pattern = _pattern("pattern")
    plan = _plan((pattern,))
    values = {
        "source_architecture_constraints_section": plan.source_architecture_constraints_section,
        "planner_identity": plan.planner_identity,
        "section": plan.section,
        "pattern_inventory": plan.pattern_inventory,
        "task_intents": plan.task_intents,
        "project_stack_versions": plan.project_stack_versions,
        "decisions": plan.decisions,
        "selected_patterns": plan.selected_patterns,
    }

    with pytest.raises(ValidationError, match="supported planner identity"):
        ApprovedPatternsSectionPlan.model_validate(
            {**values, "planner_identity": {"name": "approved_patterns", "version": 2}}
        )
    with pytest.raises(ValidationError, match="patterns section identity"):
        ApprovedPatternsSectionPlan.model_validate({**values, "section": "architecture"})
    with pytest.raises(ValidationError, match="exact canonical decisions"):
        ApprovedPatternsSectionPlan.model_validate({**values, "decisions": ()})
    with pytest.raises(ValidationError, match="exact selected patterns"):
        ApprovedPatternsSectionPlan.model_validate({**values, "selected_patterns": ()})
    with pytest.raises(ValidationError):
        ApprovedPatternsSectionPlan.model_validate({**values, "unknown": "rejected"})
    with pytest.raises(ValidationError):
        PlanContextApprovedPatternsSectionRequest.model_validate(
            {
                "architecture_constraints_section_result": _architecture_section(),
                "pattern_inventory": (pattern,),
                "task_intents": ("add_filtering",),
                "project_stack_versions": ({"stack": "angular", "version": "21"},),
                "unknown": "rejected",
            }
        )
    with pytest.raises(ValidationError, match="task intents must not contain duplicates"):
        PlanContextApprovedPatternsSectionRequest(
            architecture_constraints_section_result=_architecture_section(),
            pattern_inventory=(pattern,),
            task_intents=("add_filtering", "add_filtering"),
            project_stack_versions=(ProjectStackVersion(stack="angular", version="21"),),
        )
    with pytest.raises(ValidationError, match="numeric dotted versions"):
        PlanContextApprovedPatternsSectionRequest(
            architecture_constraints_section_result=_architecture_section(),
            pattern_inventory=(pattern,),
            task_intents=("add_filtering",),
            project_stack_versions=({"stack": "angular", "version": "latest"},),
        )
    with pytest.raises(ValidationError, match="outcome must match"):
        PatternStackCompatibilityCheck.model_validate(
            {
                "stack": "angular",
                "required_constraint": ">=17",
                "actual_version": "21",
                "outcome": "version_incompatible",
            }
        )
    with pytest.raises(ValidationError):
        plan.selected_patterns = ()
