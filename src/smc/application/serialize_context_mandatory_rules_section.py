"""Serialize planned mandatory rules into one canonical structured section."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.plan_context_mandatory_rules_section import (
    ContextMandatoryRulesSectionPlanningResult,
)
from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.context_mandatory_rules import (
    CANONICAL_MANDATORY_RULES_SECTION_SERIALIZER_V1,
    MandatoryRulesSectionPlan,
    SerializedMandatoryRulesSection,
    serialized_mandatory_rule_item,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type ContextMandatoryRulesSectionSerializationResult = (
    SerializedMandatoryRulesSection
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class SerializeContextMandatoryRulesSectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    mandatory_rules_result: ContextMandatoryRulesSectionPlanningResult


class DeterministicContextMandatoryRulesSectionSerializer:
    """Project every selected rule one-to-one into a canonical section."""

    def serialize(
        self,
        request: SerializeContextMandatoryRulesSectionRequest,
    ) -> ContextMandatoryRulesSectionSerializationResult:
        source = request.mandatory_rules_result
        if not isinstance(source, MandatoryRulesSectionPlan):
            return source

        items = tuple(
            serialized_mandatory_rule_item(rule, section_order)
            for section_order, rule in enumerate(source.mandatory_rules, start=1)
        )
        return SerializedMandatoryRulesSection(
            source_mandatory_rules_plan=source,
            serializer_identity=CANONICAL_MANDATORY_RULES_SECTION_SERIALIZER_V1,
            section=ContextSectionIdentity.MANDATORY_RULES,
            items=items,
        )
