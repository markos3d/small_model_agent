from __future__ import annotations

import pytest
from pydantic import ValidationError

from smc.application.classify_task import ClassifyTaskRequest, RuleFirstTaskClassifier
from smc.application.explain_repository_candidate_failure import (
    DeterministicRepositoryCandidateRetrievalFailureExplainer,
    ExplainRepositoryCandidateRetrievalFailureRequest,
)
from smc.application.plan_context_architecture_constraints_section import (
    DeterministicContextArchitectureConstraintsSectionPlanner,
    PlanContextArchitectureConstraintsSectionRequest,
)
from smc.application.plan_context_mandatory_rules_section import (
    DeterministicContextMandatoryRulesSectionPlanner,
    PlanContextMandatoryRulesSectionRequest,
)
from smc.application.serialize_context_architecture_constraints_section import (
    DeterministicContextArchitectureConstraintsSectionSerializer,
    SerializeContextArchitectureConstraintsSectionRequest,
)
from smc.application.serialize_context_mandatory_rules_section import (
    DeterministicContextMandatoryRulesSectionSerializer,
    SerializeContextMandatoryRulesSectionRequest,
)
from smc.domain.context_architecture import (
    CANONICAL_ARCHITECTURE_CONSTRAINTS_SECTION_SERIALIZER_V1,
    ArchitectureConstraintsSectionPlan,
    SerializedArchitectureConstraintsSection,
)
from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_mandatory_rules import SerializedMandatoryRulesSection
from smc.domain.context_task import (
    CANONICAL_CONTEXT_TASK_SECTION_SERIALIZER_V1,
    CONTEXT_TASK_SECTION_PLANNER_V1,
    ContextTaskSectionPlan,
    SerializedContextTaskSection,
)
from smc.domain.knowledge import KnowledgeItem
from smc.domain.retrieval_explanation import RetrievalFailureReasonCode


def _task_section() -> SerializedContextTaskSection:
    text = "Add filtering to the customer component."
    classification = RuleFirstTaskClassifier().classify(
        ClassifyTaskRequest(text=text, known_feature_modules=("customer",))
    )
    plan = ContextTaskSectionPlan.model_construct(
        source_context=None,
        planner_identity=CONTEXT_TASK_SECTION_PLANNER_V1,
        section=ContextSectionIdentity.TASK,
        task_text=text,
        classification=classification,
    )
    return SerializedContextTaskSection.model_construct(
        source_task_section_plan=plan,
        serializer_identity=CANONICAL_CONTEXT_TASK_SECTION_SERIALIZER_V1,
        section=ContextSectionIdentity.TASK,
        task_text=text,
        classification=classification,
    )


def _knowledge(identifier: str, *, priority: str = "recommended") -> KnowledgeItem:
    return KnowledgeItem.model_validate(
        {
            "id": identifier,
            "kind": "architecture_decision",
            "priority": priority,
            "status": "active",
            "origin": "project",
            "scope": {"stack": ["angular"], "modules": ["customer"]},
            "tags": ["boundary"],
            "valid_from": "2025-01-01",
            "valid_until": "2027-01-01",
            "content": f"Decision {identifier}.\n",
            "source": f"knowledge/project/{identifier}.md",
        }
    )


def _plan() -> ArchitectureConstraintsSectionPlan:
    inventory = (_knowledge("selected"), _knowledge("mandatory", priority="mandatory"))
    mandatory_plan = DeterministicContextMandatoryRulesSectionPlanner().plan(
        PlanContextMandatoryRulesSectionRequest(
            task_section_result=_task_section(),
            knowledge_inventory=inventory,
        )
    )
    mandatory_section = DeterministicContextMandatoryRulesSectionSerializer().serialize(
        SerializeContextMandatoryRulesSectionRequest(mandatory_rules_result=mandatory_plan)
    )
    assert isinstance(mandatory_section, SerializedMandatoryRulesSection)
    result = DeterministicContextArchitectureConstraintsSectionPlanner().plan(
        PlanContextArchitectureConstraintsSectionRequest(
            mandatory_rules_section_result=mandatory_section
        )
    )
    assert isinstance(result, ArchitectureConstraintsSectionPlan)
    return result


def test_serializer_preserves_complete_plan_decisions_exclusions_and_order() -> None:
    plan = _plan()

    result = DeterministicContextArchitectureConstraintsSectionSerializer().serialize(
        SerializeContextArchitectureConstraintsSectionRequest(architecture_constraints_result=plan)
    )

    assert isinstance(result, SerializedArchitectureConstraintsSection)
    assert result.source_architecture_constraints_plan is plan
    assert result.serializer_identity is CANONICAL_ARCHITECTURE_CONSTRAINTS_SECTION_SERIALIZER_V1
    assert result.section is ContextSectionIdentity.ARCHITECTURE
    assert tuple(item.source_constraint for item in result.items) == plan.architecture_constraints
    assert tuple(item.section_order for item in result.items) == (1,)
    assert result.excluded_as_mandatory_rule_ids == ("mandatory",)
    assert result.items[0].scope is plan.architecture_constraints[0].scope
    assert result.items[0].content == plan.architecture_constraints[0].content
    assert result.items[0].valid_from == plan.architecture_constraints[0].valid_from


def test_serializer_preserves_existing_failure_by_identity() -> None:
    failure = DeterministicRepositoryCandidateRetrievalFailureExplainer().explain(
        ExplainRepositoryCandidateRetrievalFailureRequest(
            reason=RetrievalFailureReasonCode.TASK_TEXT_INVALID
        )
    )

    result = DeterministicContextArchitectureConstraintsSectionSerializer().serialize(
        SerializeContextArchitectureConstraintsSectionRequest(
            architecture_constraints_result=failure
        )
    )

    assert result is failure


def test_serialized_section_and_request_are_closed_versioned_and_immutable() -> None:
    plan = _plan()
    section = DeterministicContextArchitectureConstraintsSectionSerializer().serialize(
        SerializeContextArchitectureConstraintsSectionRequest(architecture_constraints_result=plan)
    )
    assert isinstance(section, SerializedArchitectureConstraintsSection)
    request = SerializeContextArchitectureConstraintsSectionRequest(
        architecture_constraints_result=plan
    )
    values = {
        "source_architecture_constraints_plan": section.source_architecture_constraints_plan,
        "serializer_identity": section.serializer_identity,
        "section": section.section,
        "items": section.items,
        "excluded_as_mandatory_rule_ids": section.excluded_as_mandatory_rule_ids,
    }

    with pytest.raises(ValidationError, match="supported serializer identity"):
        SerializedArchitectureConstraintsSection.model_validate(
            {
                **values,
                "serializer_identity": {
                    "name": "canonical_architecture_constraints_section",
                    "version": 2,
                },
            }
        )
    with pytest.raises(ValidationError, match="architecture identity"):
        SerializedArchitectureConstraintsSection.model_validate({**values, "section": "patterns"})
    with pytest.raises(ValidationError, match="preserve every selected decision"):
        SerializedArchitectureConstraintsSection.model_validate({**values, "items": ()})
    with pytest.raises(ValidationError, match="preserve mandatory-rule exclusions"):
        SerializedArchitectureConstraintsSection.model_validate(
            {**values, "excluded_as_mandatory_rule_ids": ()}
        )
    with pytest.raises(ValidationError, match="preserve its source decision unchanged"):
        item = section.items[0]
        item.__class__.model_validate(
            {
                **item.model_dump(),
                "source_constraint": item.source_constraint,
                "content": "Changed.\n",
            }
        )
    with pytest.raises(ValidationError):
        SerializedArchitectureConstraintsSection.model_validate({**values, "unknown": "rejected"})
    with pytest.raises(ValidationError):
        SerializeContextArchitectureConstraintsSectionRequest.model_validate(
            {"architecture_constraints_result": plan, "unknown": "rejected"}
        )
    with pytest.raises(ValidationError):
        section.items = ()
    with pytest.raises(ValidationError):
        request.architecture_constraints_result = plan
