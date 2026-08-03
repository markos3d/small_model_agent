"""Closed contract for canonical structured context-section aggregation."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, SkipValidation, model_validator

from smc.domain.context_architecture import SerializedArchitectureConstraintsSection
from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_mandatory_rules import SerializedMandatoryRulesSection
from smc.domain.context_patterns import SerializedApprovedPatternsSection
from smc.domain.context_task import SerializedContextTaskSection
from smc.domain.output_contract import SerializedOutputContractSection
from smc.domain.repository_evidence import (
    SerializedRepositoryEvidenceSection,
    SerializedRepositoryWarningsSection,
)

type SerializedContextSection = (
    SerializedContextTaskSection
    | SerializedMandatoryRulesSection
    | SerializedArchitectureConstraintsSection
    | SerializedApprovedPatternsSection
    | SerializedRepositoryEvidenceSection
    | SerializedRepositoryWarningsSection
    | SerializedOutputContractSection
)


class ContextSectionsAggregationIdentity(BaseModel):
    """Stable name and version of one context-section aggregation contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXT_SECTIONS_AGGREGATION_V1 = ContextSectionsAggregationIdentity(
    name="canonical_context_sections",
    version=1,
)


class AggregatedContextSections(BaseModel):
    """Canonical ordered views of the sections in one preserved source chain."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_approved_patterns_section: SerializedApprovedPatternsSection
    aggregation_identity: ContextSectionsAggregationIdentity
    sections: tuple[SkipValidation[SerializedContextSection], ...] = Field(
        min_length=7,
        max_length=7,
    )

    @model_validator(mode="after")
    def validate_aggregation(self) -> AggregatedContextSections:
        if self.aggregation_identity != CANONICAL_CONTEXT_SECTIONS_AGGREGATION_V1:
            raise ValueError("context sections require the supported aggregation identity")

        expected_sections = serialized_context_sections(self.source_approved_patterns_section)
        if tuple(section.section for section in self.sections) != tuple(ContextSectionIdentity):
            raise ValueError("context sections must use canonical identity order")
        if self.sections != expected_sections:
            raise ValueError("context sections must preserve one shared serialized source chain")
        return self


def serialized_context_sections(
    source: SerializedApprovedPatternsSection,
) -> tuple[SerializedContextSection, ...]:
    """Expose the exact serialized sections reachable from one terminal source."""

    architecture = source.source_approved_patterns_plan.source_architecture_constraints_section
    mandatory_rules = (
        architecture.source_architecture_constraints_plan.source_mandatory_rules_section
    )
    task = mandatory_rules.source_mandatory_rules_plan.source_task_section
    output_contract = task.source_task_section_plan.source_context.output_contract_section
    warnings = output_contract.source_output_contract_plan.source_repository_warnings_section
    repository_evidence = warnings.source_warnings_plan.source_repository_evidence_section
    return (
        task,
        mandatory_rules,
        architecture,
        source,
        repository_evidence,
        warnings,
        output_contract,
    )
