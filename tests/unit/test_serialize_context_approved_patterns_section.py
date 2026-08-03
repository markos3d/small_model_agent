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
from smc.application.serialize_context_approved_patterns_section import (
    DeterministicContextApprovedPatternsSectionSerializer,
    SerializeContextApprovedPatternsSectionRequest,
)
from smc.domain.context_architecture import (
    ARCHITECTURE_CONSTRAINTS_SECTION_PLANNER_V1,
    CANONICAL_ARCHITECTURE_CONSTRAINTS_SECTION_SERIALIZER_V1,
    ArchitectureConstraintsSectionPlan,
    SerializedArchitectureConstraintsSection,
)
from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_patterns import (
    CANONICAL_APPROVED_PATTERNS_SECTION_SERIALIZER_V1,
    ApprovedPatternsSectionPlan,
    ProjectStackVersion,
    SerializedApprovedPatternsSection,
)
from smc.domain.pattern import Pattern, PatternStatus
from smc.domain.retrieval_explanation import RetrievalFailureReasonCode


def _architecture_section() -> SerializedArchitectureConstraintsSection:
    plan = ArchitectureConstraintsSectionPlan.model_construct(
        source_mandatory_rules_section=None,
        planner_identity=ARCHITECTURE_CONSTRAINTS_SECTION_PLANNER_V1,
        section=ContextSectionIdentity.ARCHITECTURE,
        architecture_constraints=(),
        excluded_as_mandatory_rule_ids=(),
    )
    return SerializedArchitectureConstraintsSection.model_construct(
        source_architecture_constraints_plan=plan,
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
) -> Pattern:
    return Pattern.model_validate(
        {
            "id": identifier,
            "name": f"Pattern {identifier}",
            "status": status,
            "quality": "production",
            "intents": intents,
            "stack": {"angular": ">=17,<22"},
            "source": {"repository": "customer-portal", "commit": "abc123"},
            "allowed_copy": ["structure"],
            "prohibited_copy": ["identifiers", "mock_data"],
            "constraints": ["use_facade"],
            "valid_from": "2025-01-01",
            "valid_until": "2027-01-01",
            "replacement_id": "future-pattern",
            "metadata_path": f"patterns/angular/{identifier}/pattern.yaml",
            "source_paths": [
                f"patterns/angular/{identifier}/component.html",
                f"patterns/angular/{identifier}/component.ts",
            ],
        }
    )


def _plan() -> ApprovedPatternsSectionPlan:
    later = _pattern("z-pattern")
    excluded = _pattern("candidate", status="candidate")
    earlier = _pattern("a-pattern", intents=("create_table", "add_filtering"))
    result = DeterministicContextApprovedPatternsSectionPlanner().plan(
        PlanContextApprovedPatternsSectionRequest(
            architecture_constraints_section_result=_architecture_section(),
            pattern_inventory=(later, excluded, earlier),
            task_intents=("add_filtering",),
            project_stack_versions=(ProjectStackVersion(stack="angular", version="21"),),
        )
    )
    assert isinstance(result, ApprovedPatternsSectionPlan)
    return result


def test_serializer_preserves_every_pattern_field_decision_and_plan_order() -> None:
    plan = _plan()

    result = DeterministicContextApprovedPatternsSectionSerializer().serialize(
        SerializeContextApprovedPatternsSectionRequest(approved_patterns_result=plan)
    )

    assert isinstance(result, SerializedApprovedPatternsSection)
    assert result.source_approved_patterns_plan is plan
    assert result.serializer_identity is CANONICAL_APPROVED_PATTERNS_SECTION_SERIALIZER_V1
    assert result.section is ContextSectionIdentity.PATTERNS
    assert tuple(item.id for item in result.items) == ("a-pattern", "z-pattern")
    assert tuple(item.section_order for item in result.items) == (1, 2)
    selected_decisions = tuple(
        decision for decision in plan.decisions if not decision.exclusion_reasons
    )
    assert tuple(item.source_decision for item in result.items) == selected_decisions

    for item, decision in zip(result.items, selected_decisions, strict=True):
        assert item.source_pattern is decision.pattern
        assert item.source_decision is decision
        assert item.status is PatternStatus.APPROVED
        for field_name in Pattern.model_fields:
            assert getattr(item, field_name) == getattr(decision.pattern, field_name)


def test_serializer_preserves_existing_failure_by_identity() -> None:
    failure = DeterministicRepositoryCandidateRetrievalFailureExplainer().explain(
        ExplainRepositoryCandidateRetrievalFailureRequest(
            reason=RetrievalFailureReasonCode.TASK_TEXT_INVALID
        )
    )

    result = DeterministicContextApprovedPatternsSectionSerializer().serialize(
        SerializeContextApprovedPatternsSectionRequest(approved_patterns_result=failure)
    )

    assert result is failure


def test_serialized_section_item_and_request_are_closed_versioned_and_immutable() -> None:
    plan = _plan()
    section = DeterministicContextApprovedPatternsSectionSerializer().serialize(
        SerializeContextApprovedPatternsSectionRequest(approved_patterns_result=plan)
    )
    assert isinstance(section, SerializedApprovedPatternsSection)
    request = SerializeContextApprovedPatternsSectionRequest(approved_patterns_result=plan)
    values = {
        "source_approved_patterns_plan": section.source_approved_patterns_plan,
        "serializer_identity": section.serializer_identity,
        "section": section.section,
        "items": section.items,
    }

    with pytest.raises(ValidationError, match="supported serializer identity"):
        SerializedApprovedPatternsSection.model_validate(
            {
                **values,
                "serializer_identity": {
                    "name": "canonical_approved_patterns_section",
                    "version": 2,
                },
            }
        )
    with pytest.raises(ValidationError, match="patterns identity"):
        SerializedApprovedPatternsSection.model_validate({**values, "section": "architecture"})
    with pytest.raises(ValidationError, match="preserve every selected pattern"):
        SerializedApprovedPatternsSection.model_validate({**values, "items": ()})
    with pytest.raises(ValidationError, match="preserve its source pattern and decision"):
        item = section.items[0]
        item.__class__.model_validate(
            {
                **item.model_dump(),
                "source_pattern": item.source_pattern,
                "source_decision": item.source_decision,
                "name": "Invented rationale",
            }
        )
    with pytest.raises(ValidationError):
        SerializedApprovedPatternsSection.model_validate({**values, "unknown": "rejected"})
    with pytest.raises(ValidationError):
        SerializeContextApprovedPatternsSectionRequest.model_validate(
            {"approved_patterns_result": plan, "unknown": "rejected"}
        )
    with pytest.raises(ValidationError):
        section.items = ()
    with pytest.raises(ValidationError):
        request.approved_patterns_result = plan
