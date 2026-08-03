from __future__ import annotations

import pytest
from pydantic import ValidationError

from smc.application.classify_task import ClassifyTaskRequest, RuleFirstTaskClassifier
from smc.application.explain_repository_candidate_failure import (
    DeterministicRepositoryCandidateRetrievalFailureExplainer,
    ExplainRepositoryCandidateRetrievalFailureRequest,
)
from smc.application.plan_context_mandatory_rules_section import (
    DeterministicContextMandatoryRulesSectionPlanner,
    PlanContextMandatoryRulesSectionRequest,
)
from smc.application.serialize_context_mandatory_rules_section import (
    DeterministicContextMandatoryRulesSectionSerializer,
    SerializeContextMandatoryRulesSectionRequest,
)
from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_mandatory_rules import (
    CANONICAL_MANDATORY_RULES_SECTION_SERIALIZER_V1,
    MandatoryRulesSectionPlan,
    SerializedMandatoryRulesSection,
)
from smc.domain.context_task import (
    CANONICAL_CONTEXT_TASK_SECTION_SERIALIZER_V1,
    CONTEXT_TASK_SECTION_PLANNER_V1,
    ContextTaskSectionPlan,
    SerializedContextTaskSection,
)
from smc.domain.knowledge import KnowledgeItem
from smc.domain.retrieval_explanation import RetrievalFailureReasonCode


def _task_section() -> SerializedContextTaskSection:
    text = "Add server-side filtering to the customer table."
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


def _knowledge(identifier: str, origin: str) -> KnowledgeItem:
    return KnowledgeItem.model_validate(
        {
            "id": identifier,
            "kind": "rule",
            "priority": "mandatory",
            "status": "active",
            "origin": origin,
            "scope": {"stack": ["angular"]},
            "tags": ["security"],
            "valid_from": "2025-01-01",
            "valid_until": "2027-01-01",
            "content": f"Rule {identifier}.\n",
            "source": f"knowledge/{origin}/{identifier}.md",
        }
    )


def _plan() -> MandatoryRulesSectionPlan:
    inventory = (_knowledge("project", "project"), _knowledge("company", "company"))
    result = DeterministicContextMandatoryRulesSectionPlanner().plan(
        PlanContextMandatoryRulesSectionRequest(
            task_section_result=_task_section(),
            knowledge_inventory=inventory,
        )
    )
    assert isinstance(result, MandatoryRulesSectionPlan)
    return result


def test_serializer_preserves_complete_plan_rules_and_precedence_order() -> None:
    plan = _plan()

    result = DeterministicContextMandatoryRulesSectionSerializer().serialize(
        SerializeContextMandatoryRulesSectionRequest(mandatory_rules_result=plan)
    )

    assert isinstance(result, SerializedMandatoryRulesSection)
    assert result.source_mandatory_rules_plan is plan
    assert result.serializer_identity is CANONICAL_MANDATORY_RULES_SECTION_SERIALIZER_V1
    assert result.section is ContextSectionIdentity.MANDATORY_RULES
    assert tuple(item.source_rule for item in result.items) == plan.mandatory_rules
    assert tuple(item.section_order for item in result.items) == (1, 2)
    assert result.items[0].id == "company"
    assert result.items[0].scope is plan.mandatory_rules[0].scope
    assert result.items[0].content == plan.mandatory_rules[0].content
    assert result.items[0].valid_from == plan.mandatory_rules[0].valid_from


def test_serializer_preserves_existing_failure_by_identity() -> None:
    failure = DeterministicRepositoryCandidateRetrievalFailureExplainer().explain(
        ExplainRepositoryCandidateRetrievalFailureRequest(
            reason=RetrievalFailureReasonCode.TASK_TEXT_INVALID
        )
    )

    result = DeterministicContextMandatoryRulesSectionSerializer().serialize(
        SerializeContextMandatoryRulesSectionRequest(mandatory_rules_result=failure)
    )

    assert result is failure


def test_serialized_section_and_request_are_closed_versioned_and_immutable() -> None:
    plan = _plan()
    section = DeterministicContextMandatoryRulesSectionSerializer().serialize(
        SerializeContextMandatoryRulesSectionRequest(mandatory_rules_result=plan)
    )
    assert isinstance(section, SerializedMandatoryRulesSection)
    request = SerializeContextMandatoryRulesSectionRequest(mandatory_rules_result=plan)
    section_values = {
        "source_mandatory_rules_plan": section.source_mandatory_rules_plan,
        "serializer_identity": section.serializer_identity,
        "section": section.section,
        "items": section.items,
    }

    with pytest.raises(ValidationError, match="supported serializer identity"):
        SerializedMandatoryRulesSection.model_validate(
            {
                **section_values,
                "serializer_identity": {
                    "name": "canonical_mandatory_rules_section",
                    "version": 2,
                },
            }
        )
    with pytest.raises(ValidationError, match="mandatory-rules identity"):
        SerializedMandatoryRulesSection.model_validate({**section_values, "section": "patterns"})
    with pytest.raises(ValidationError, match="preserve every selected rule"):
        SerializedMandatoryRulesSection.model_validate(
            {**section_values, "items": tuple(reversed(section.items))}
        )
    with pytest.raises(ValidationError, match="preserve its source rule unchanged"):
        item = section.items[0]
        item.__class__.model_validate(
            {
                "source_rule": item.source_rule,
                "id": item.id,
                "kind": item.kind,
                "priority": item.priority,
                "status": item.status,
                "origin": item.origin,
                "scope": item.scope,
                "tags": item.tags,
                "valid_from": item.valid_from,
                "valid_until": item.valid_until,
                "content": "Changed.\n",
                "source": item.source,
                "section_order": item.section_order,
            }
        )
    with pytest.raises(ValidationError):
        SerializedMandatoryRulesSection.model_validate({**section_values, "unknown": "rejected"})
    with pytest.raises(ValidationError):
        SerializeContextMandatoryRulesSectionRequest.model_validate(
            {"mandatory_rules_result": plan, "unknown": "rejected"}
        )
    with pytest.raises(ValidationError):
        section.items = ()
    with pytest.raises(ValidationError):
        request.mandatory_rules_result = plan
