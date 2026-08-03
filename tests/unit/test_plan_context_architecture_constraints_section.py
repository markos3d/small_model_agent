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
from smc.application.serialize_context_mandatory_rules_section import (
    DeterministicContextMandatoryRulesSectionSerializer,
    SerializeContextMandatoryRulesSectionRequest,
)
from smc.domain.context_architecture import ArchitectureConstraintsSectionPlan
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


def _task_section(
    text: str = "Add filtering to the customer component.",
) -> SerializedContextTaskSection:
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


def _knowledge(
    identifier: str,
    *,
    kind: str = "architecture_decision",
    priority: str = "recommended",
    status: str = "active",
    origin: str = "project",
    scope: dict[str, list[str]] | None = None,
) -> KnowledgeItem:
    return KnowledgeItem.model_validate(
        {
            "id": identifier,
            "kind": kind,
            "priority": priority,
            "status": status,
            "origin": origin,
            "scope": scope or {"stack": ["angular"]},
            "content": f"Decision {identifier}.\n",
            "source": f"knowledge/{origin}/{identifier}.md",
        }
    )


def _mandatory_section(
    inventory: tuple[KnowledgeItem, ...],
    *,
    task_section: SerializedContextTaskSection | None = None,
) -> SerializedMandatoryRulesSection:
    plan = DeterministicContextMandatoryRulesSectionPlanner().plan(
        PlanContextMandatoryRulesSectionRequest(
            task_section_result=task_section or _task_section(),
            knowledge_inventory=inventory,
        )
    )
    result = DeterministicContextMandatoryRulesSectionSerializer().serialize(
        SerializeContextMandatoryRulesSectionRequest(mandatory_rules_result=plan)
    )
    assert isinstance(result, SerializedMandatoryRulesSection)
    return result


def _plan(source: SerializedMandatoryRulesSection) -> ArchitectureConstraintsSectionPlan:
    result = DeterministicContextArchitectureConstraintsSectionPlanner().plan(
        PlanContextArchitectureConstraintsSectionRequest(mandatory_rules_section_result=source)
    )
    assert isinstance(result, ArchitectureConstraintsSectionPlan)
    return result


def test_planner_selects_active_scoped_decisions_and_explicitly_avoids_rule_duplication() -> None:
    duplicated_mandatory = _knowledge("mandatory-architecture", priority="mandatory")
    customer = _knowledge("customer", scope={"modules": ["customer"]})
    angular = _knowledge("angular")
    wrong_module = _knowledge("orders", scope={"modules": ["orders"]})
    deprecated = _knowledge("deprecated", status="deprecated")
    ordinary_rule = _knowledge("ordinary", kind="rule")
    inventory = (
        wrong_module,
        customer,
        duplicated_mandatory,
        deprecated,
        ordinary_rule,
        angular,
    )
    source = _mandatory_section(inventory)

    result = _plan(source)

    assert source.source_mandatory_rules_plan.mandatory_rules == (duplicated_mandatory,)
    assert result.source_mandatory_rules_section is source
    assert result.architecture_constraints == (angular, customer)
    assert result.excluded_as_mandatory_rule_ids == ("mandatory-architecture",)


def test_unresolved_task_dimensions_do_not_hide_potentially_applicable_decisions() -> None:
    task_section = _task_section("Explain unscoped behavior")
    inventory = (
        _knowledge("orders", scope={"modules": ["orders"]}),
        _knowledge("migration", scope={"artifact_types": ["migration"]}),
        _knowledge("spring", scope={"stack": ["spring"]}),
    )

    result = _plan(_mandatory_section(inventory, task_section=task_section))

    assert result.architecture_constraints == (inventory[1], inventory[0], inventory[2])


def test_existing_failure_passes_through_by_identity() -> None:
    failure = DeterministicRepositoryCandidateRetrievalFailureExplainer().explain(
        ExplainRepositoryCandidateRetrievalFailureRequest(
            reason=RetrievalFailureReasonCode.TASK_TEXT_INVALID
        )
    )

    result = DeterministicContextArchitectureConstraintsSectionPlanner().plan(
        PlanContextArchitectureConstraintsSectionRequest(mandatory_rules_section_result=failure)
    )

    assert result is failure


def test_plan_and_request_are_closed_versioned_and_immutable() -> None:
    source = _mandatory_section((_knowledge("architecture"),))
    plan = _plan(source)
    request = PlanContextArchitectureConstraintsSectionRequest(
        mandatory_rules_section_result=source
    )
    values = {
        "source_mandatory_rules_section": source,
        "planner_identity": plan.planner_identity,
        "section": plan.section,
        "architecture_constraints": plan.architecture_constraints,
        "excluded_as_mandatory_rule_ids": plan.excluded_as_mandatory_rule_ids,
    }

    with pytest.raises(ValidationError, match="supported planner identity"):
        ArchitectureConstraintsSectionPlan.model_validate(
            {
                **values,
                "planner_identity": {
                    "name": "classified_task_architecture_constraints",
                    "version": 2,
                },
            }
        )
    with pytest.raises(ValidationError, match="architecture section identity"):
        ArchitectureConstraintsSectionPlan.model_validate({**values, "section": "patterns"})
    with pytest.raises(ValidationError, match="exact scoped selection"):
        ArchitectureConstraintsSectionPlan.model_validate(
            {**values, "architecture_constraints": ()}
        )
    with pytest.raises(ValidationError, match="exact mandatory-rule overlap"):
        ArchitectureConstraintsSectionPlan.model_validate(
            {**values, "excluded_as_mandatory_rule_ids": ("invented",)}
        )
    with pytest.raises(ValidationError):
        ArchitectureConstraintsSectionPlan.model_validate({**values, "unknown": "rejected"})
    with pytest.raises(ValidationError):
        PlanContextArchitectureConstraintsSectionRequest.model_validate(
            {"mandatory_rules_section_result": source, "unknown": "rejected"}
        )
    with pytest.raises(ValidationError):
        plan.architecture_constraints = ()
    with pytest.raises(ValidationError):
        request.mandatory_rules_section_result = source
