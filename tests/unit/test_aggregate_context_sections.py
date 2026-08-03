from __future__ import annotations

import pytest
from pydantic import ValidationError

from smc.application.aggregate_context_sections import (
    AggregateContextSectionsRequest,
    DeterministicContextSectionsAggregator,
)
from smc.application.explain_repository_candidate_failure import (
    DeterministicRepositoryCandidateRetrievalFailureExplainer,
    ExplainRepositoryCandidateRetrievalFailureRequest,
)
from smc.domain.context import SerializedContext
from smc.domain.context_architecture import (
    ArchitectureConstraintsSectionPlan,
    SerializedArchitectureConstraintsSection,
)
from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_mandatory_rules import (
    MandatoryRulesSectionPlan,
    SerializedMandatoryRulesSection,
)
from smc.domain.context_patterns import (
    APPROVED_PATTERNS_SECTION_PLANNER_V1,
    CANONICAL_APPROVED_PATTERNS_SECTION_SERIALIZER_V1,
    ApprovedPatternsSectionPlan,
    SerializedApprovedPatternsSection,
)
from smc.domain.context_sections import (
    CANONICAL_CONTEXT_SECTIONS_AGGREGATION_V1,
    AggregatedContextSections,
)
from smc.domain.context_task import ContextTaskSectionPlan, SerializedContextTaskSection
from smc.domain.output_contract import OutputContractSectionPlan, SerializedOutputContractSection
from smc.domain.repository_evidence import (
    RepositoryWarningsSectionPlan,
    SerializedRepositoryEvidenceSection,
    SerializedRepositoryWarningsSection,
)
from smc.domain.retrieval_explanation import RetrievalFailureReasonCode


def _approved_patterns_section(
    evidence_tokens: int = 1,
) -> SerializedApprovedPatternsSection:
    evidence = SerializedRepositoryEvidenceSection.model_construct(
        section=ContextSectionIdentity.REPOSITORY_EVIDENCE,
        serialized_tokens=evidence_tokens,
    )
    warnings_plan = RepositoryWarningsSectionPlan.model_construct(
        source_repository_evidence_section=evidence
    )
    warnings = SerializedRepositoryWarningsSection.model_construct(
        source_warnings_plan=warnings_plan,
        section=ContextSectionIdentity.WARNINGS,
    )
    output_contract_plan = OutputContractSectionPlan.model_construct(
        source_repository_warnings_section=warnings
    )
    output_contract = SerializedOutputContractSection.model_construct(
        source_output_contract_plan=output_contract_plan,
        section=ContextSectionIdentity.OUTPUT_CONTRACT,
    )
    context = SerializedContext.model_construct(output_contract_section=output_contract)
    task_plan = ContextTaskSectionPlan.model_construct(source_context=context)
    task = SerializedContextTaskSection.model_construct(
        source_task_section_plan=task_plan,
        section=ContextSectionIdentity.TASK,
    )
    mandatory_rules_plan = MandatoryRulesSectionPlan.model_construct(source_task_section=task)
    mandatory_rules = SerializedMandatoryRulesSection.model_construct(
        source_mandatory_rules_plan=mandatory_rules_plan,
        section=ContextSectionIdentity.MANDATORY_RULES,
    )
    architecture_plan = ArchitectureConstraintsSectionPlan.model_construct(
        source_mandatory_rules_section=mandatory_rules
    )
    architecture = SerializedArchitectureConstraintsSection.model_construct(
        source_architecture_constraints_plan=architecture_plan,
        section=ContextSectionIdentity.ARCHITECTURE,
    )
    approved_patterns_plan = ApprovedPatternsSectionPlan.model_construct(
        source_architecture_constraints_section=architecture,
        planner_identity=APPROVED_PATTERNS_SECTION_PLANNER_V1,
        section=ContextSectionIdentity.PATTERNS,
        pattern_inventory=(),
        task_intents=("add_filtering",),
        project_stack_versions=(),
        decisions=(),
        selected_patterns=(),
    )
    return SerializedApprovedPatternsSection.model_construct(
        source_approved_patterns_plan=approved_patterns_plan,
        serializer_identity=CANONICAL_APPROVED_PATTERNS_SECTION_SERIALIZER_V1,
        section=ContextSectionIdentity.PATTERNS,
        items=(),
    )


def test_aggregator_exposes_exact_existing_sections_in_canonical_order() -> None:
    source = _approved_patterns_section()

    result = DeterministicContextSectionsAggregator().aggregate(
        AggregateContextSectionsRequest(approved_patterns_section_result=source)
    )

    assert isinstance(result, AggregatedContextSections)
    assert result.source_approved_patterns_section is source
    assert result.aggregation_identity is CANONICAL_CONTEXT_SECTIONS_AGGREGATION_V1
    assert tuple(section.section for section in result.sections) == tuple(ContextSectionIdentity)

    architecture = source.source_approved_patterns_plan.source_architecture_constraints_section
    mandatory_rules = (
        architecture.source_architecture_constraints_plan.source_mandatory_rules_section
    )
    task = mandatory_rules.source_mandatory_rules_plan.source_task_section
    output_contract = task.source_task_section_plan.source_context.output_contract_section
    warnings = output_contract.source_output_contract_plan.source_repository_warnings_section
    evidence = warnings.source_warnings_plan.source_repository_evidence_section
    expected = (task, mandatory_rules, architecture, source, evidence, warnings, output_contract)
    assert all(
        actual is existing for actual, existing in zip(result.sections, expected, strict=True)
    )


def test_aggregator_preserves_existing_failure_by_identity() -> None:
    failure = DeterministicRepositoryCandidateRetrievalFailureExplainer().explain(
        ExplainRepositoryCandidateRetrievalFailureRequest(
            reason=RetrievalFailureReasonCode.TASK_TEXT_INVALID
        )
    )

    result = DeterministicContextSectionsAggregator().aggregate(
        AggregateContextSectionsRequest(approved_patterns_section_result=failure)
    )

    assert result is failure


def test_aggregation_rejects_noncanonical_or_discontinuous_sections() -> None:
    source = _approved_patterns_section()
    result = DeterministicContextSectionsAggregator().aggregate(
        AggregateContextSectionsRequest(approved_patterns_section_result=source)
    )
    assert isinstance(result, AggregatedContextSections)
    values = {
        "source_approved_patterns_section": source,
        "aggregation_identity": result.aggregation_identity,
        "sections": result.sections,
    }

    reordered = (result.sections[1], result.sections[0], *result.sections[2:])
    with pytest.raises(ValidationError, match="canonical identity order"):
        AggregatedContextSections.model_validate({**values, "sections": reordered})

    other_source = _approved_patterns_section(evidence_tokens=2)
    other_result = DeterministicContextSectionsAggregator().aggregate(
        AggregateContextSectionsRequest(approved_patterns_section_result=other_source)
    )
    assert isinstance(other_result, AggregatedContextSections)
    discontinuous = (*result.sections[:4], *other_result.sections[4:])
    with pytest.raises(ValidationError, match="shared serialized source chain"):
        AggregatedContextSections.model_validate({**values, "sections": discontinuous})


def test_aggregation_and_request_are_closed_versioned_and_immutable() -> None:
    source = _approved_patterns_section()
    request = AggregateContextSectionsRequest(approved_patterns_section_result=source)
    result = DeterministicContextSectionsAggregator().aggregate(request)
    assert isinstance(result, AggregatedContextSections)
    values = {
        "source_approved_patterns_section": source,
        "aggregation_identity": result.aggregation_identity,
        "sections": result.sections,
    }

    with pytest.raises(ValidationError, match="supported aggregation identity"):
        AggregatedContextSections.model_validate(
            {
                **values,
                "aggregation_identity": {"name": "canonical_context_sections", "version": 2},
            }
        )
    with pytest.raises(ValidationError):
        AggregatedContextSections.model_validate({**values, "unknown": "rejected"})
    with pytest.raises(ValidationError):
        AggregateContextSectionsRequest.model_validate(
            {"approved_patterns_section_result": source, "unknown": "rejected"}
        )
    with pytest.raises(ValidationError):
        result.sections = ()
    with pytest.raises(ValidationError):
        request.approved_patterns_section_result = source
