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
from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_mandatory_rules import MandatoryRulesSectionPlan
from smc.domain.context_task import (
    CANONICAL_CONTEXT_TASK_SECTION_SERIALIZER_V1,
    CONTEXT_TASK_SECTION_PLANNER_V1,
    ContextTaskSectionPlan,
    SerializedContextTaskSection,
)
from smc.domain.knowledge import KnowledgeItem
from smc.domain.retrieval_explanation import RetrievalFailureReasonCode


def _classification(text: str = "Add server-side filtering to the customer table."):
    return RuleFirstTaskClassifier().classify(
        ClassifyTaskRequest(text=text, known_feature_modules=("customer",))
    )


def _task_section(text: str = "Add server-side filtering to the customer table."):
    classification = _classification(text)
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


def _knowledge(
    identifier: str,
    *,
    origin: str = "project",
    priority: str = "mandatory",
    status: str = "active",
    scope: dict[str, list[str]] | None = None,
) -> KnowledgeItem:
    return KnowledgeItem.model_validate(
        {
            "id": identifier,
            "kind": "rule",
            "priority": priority,
            "status": status,
            "origin": origin,
            "scope": scope or {"stack": ["angular"]},
            "content": f"Rule {identifier}.\n",
            "source": f"knowledge/{origin}/{identifier}.md",
        }
    )


def _plan(inventory: tuple[KnowledgeItem, ...]) -> MandatoryRulesSectionPlan:
    result = DeterministicContextMandatoryRulesSectionPlanner().plan(
        PlanContextMandatoryRulesSectionRequest(
            task_section_result=_task_section(),
            knowledge_inventory=inventory,
        )
    )
    assert isinstance(result, MandatoryRulesSectionPlan)
    return result


def test_planner_selects_active_mandatory_rules_by_conjunctive_scope_and_precedence() -> None:
    company = _knowledge("company", origin="company", scope={"stack": ["postgresql"]})
    project = _knowledge(
        "project",
        scope={"modules": ["customer"], "artifact_types": ["angular_component"]},
    )
    wrong_module = _knowledge("orders", scope={"modules": ["orders"]})
    deprecated = _knowledge("deprecated", status="deprecated")
    recommended = _knowledge("recommended", priority="recommended")
    inventory = (recommended, project, wrong_module, company, deprecated)

    result = _plan(inventory)

    assert result.source_task_section.classification.stack.value == "mixed"
    assert result.knowledge_inventory == inventory
    assert result.mandatory_rules == (company, project)


def test_unresolved_dimensions_preserve_potentially_applicable_mandatory_rules() -> None:
    task_section = _task_section("Explain unscoped behavior")
    inventory = (
        _knowledge("angular", scope={"stack": ["angular"]}),
        _knowledge("orders", scope={"modules": ["orders"]}),
        _knowledge("migration", scope={"artifact_types": ["migration"]}),
    )

    result = DeterministicContextMandatoryRulesSectionPlanner().plan(
        PlanContextMandatoryRulesSectionRequest(
            task_section_result=task_section,
            knowledge_inventory=inventory,
        )
    )

    assert isinstance(result, MandatoryRulesSectionPlan)
    assert result.mandatory_rules == (inventory[0], inventory[2], inventory[1])


def test_existing_failure_passes_through_by_identity() -> None:
    failure = DeterministicRepositoryCandidateRetrievalFailureExplainer().explain(
        ExplainRepositoryCandidateRetrievalFailureRequest(
            reason=RetrievalFailureReasonCode.TASK_TEXT_INVALID
        )
    )

    result = DeterministicContextMandatoryRulesSectionPlanner().plan(
        PlanContextMandatoryRulesSectionRequest(
            task_section_result=failure,
            knowledge_inventory=(),
        )
    )

    assert result is failure


def test_plan_and_request_are_closed_versioned_and_immutable() -> None:
    rule = _knowledge("project")
    plan = _plan((rule,))
    request = PlanContextMandatoryRulesSectionRequest(
        task_section_result=_task_section(),
        knowledge_inventory=(rule,),
    )

    with pytest.raises(ValidationError, match="supported planner identity"):
        MandatoryRulesSectionPlan(
            source_task_section=plan.source_task_section,
            knowledge_inventory=plan.knowledge_inventory,
            planner_identity={"name": "classified_task_mandatory_rules", "version": 2},
            section=plan.section,
            mandatory_rules=plan.mandatory_rules,
        )
    with pytest.raises(ValidationError, match="mandatory-rules section identity"):
        MandatoryRulesSectionPlan(
            source_task_section=plan.source_task_section,
            knowledge_inventory=plan.knowledge_inventory,
            planner_identity=plan.planner_identity,
            section="patterns",
            mandatory_rules=plan.mandatory_rules,
        )
    with pytest.raises(ValidationError, match="exact scoped selection"):
        MandatoryRulesSectionPlan(
            source_task_section=plan.source_task_section,
            knowledge_inventory=plan.knowledge_inventory,
            planner_identity=plan.planner_identity,
            section=plan.section,
            mandatory_rules=(),
        )
    with pytest.raises(ValidationError, match="duplicate identifiers"):
        PlanContextMandatoryRulesSectionRequest(
            task_section_result=_task_section(),
            knowledge_inventory=(rule, rule),
        )
    with pytest.raises(ValidationError):
        PlanContextMandatoryRulesSectionRequest.model_validate(
            {**request.model_dump(), "unknown": "rejected"}
        )
    with pytest.raises(ValidationError):
        plan.mandatory_rules = ()
    with pytest.raises(ValidationError):
        request.knowledge_inventory = ()
