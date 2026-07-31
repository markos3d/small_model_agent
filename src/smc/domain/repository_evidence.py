from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from smc.domain.context_budget import (
    ContextSectionBudget,
    ContextSectionBudgetAllocation,
    ContextSectionIdentity,
)
from smc.domain.context_input import (
    EstimatedRepositoryContextInput,
    RepositoryContextInputBudgetSelection,
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
    RepositoryContextTokenEstimatorIdentity,
)
from smc.domain.retrieval_candidate import (
    RepositoryArtifactProvenance,
    RetrievalCandidateIdentity,
)
from smc.domain.retrieval_explanation import (
    RepositoryCandidateExplanationOutput,
    RepositoryCandidateRetrievalFailure,
    RetrievalExplanationReasonCode,
)
from smc.domain.retrieval_filter import CandidateFilterReason

type RepositoryEvidenceContextInputResult = (
    RepositoryContextInputBudgetSelection
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class RepositoryEvidenceSectionBudgetHandoff(BaseModel):
    """Section capacity handed to one unchanged repository context-input result."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_section_budget_allocation: ContextSectionBudgetAllocation
    repository_evidence_budget: ContextSectionBudget
    maximum_tokens: int = Field(gt=0, strict=True)
    maximum_context_tokens: int = Field(gt=0, strict=True)
    repository_evidence_capacity_tokens: int = Field(gt=0, strict=True)
    repository_context_input_result: RepositoryEvidenceContextInputResult

    @model_validator(mode="after")
    def validate_handoff(self) -> RepositoryEvidenceSectionBudgetHandoff:
        allocation = self.source_section_budget_allocation
        expected_budget = next(
            budget
            for budget in allocation.section_budgets
            if budget.section is ContextSectionIdentity.REPOSITORY_EVIDENCE
        )
        if self.repository_evidence_budget != expected_budget:
            raise ValueError(
                "repository-evidence handoff must preserve its canonical section budget"
            )
        if self.maximum_tokens != allocation.maximum_tokens:
            raise ValueError("handoff maximum tokens must preserve the full model window")
        if self.maximum_context_tokens != allocation.maximum_context_tokens:
            raise ValueError(
                "handoff maximum context tokens must preserve the derived context maximum"
            )
        if self.repository_evidence_capacity_tokens != expected_budget.allocated_tokens:
            raise ValueError(
                "repository-evidence capacity must equal the canonical section allocation"
            )

        result = self.repository_context_input_result
        if (
            isinstance(result, RepositoryContextInputBudgetSelection)
            and result.maximum_context_tokens != self.repository_evidence_capacity_tokens
        ):
            raise ValueError(
                "repository context-input selection maximum must equal repository-evidence capacity"
            )
        return self


class RepositoryEvidenceRepresentationKind(StrEnum):
    """Closed representation kinds supported by deterministic planning."""

    FULL_FILE = "full_file"


class RepositoryEvidenceRepresentationPlannerIdentity(BaseModel):
    """Stable name and version of one repository-evidence planning contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


ADMITTED_FULL_FILE_REPRESENTATION_PLANNER_V1 = RepositoryEvidenceRepresentationPlannerIdentity(
    name="admitted_full_file",
    version=1,
)


class PlannedRepositoryEvidenceRepresentation(BaseModel):
    """Full-file metadata for one unchanged admitted repository input."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_admitted_input: EstimatedRepositoryContextInput
    representation_kind: RepositoryEvidenceRepresentationKind
    candidate_identity: RetrievalCandidateIdentity
    provenance: RepositoryArtifactProvenance
    lexical_rank: int = Field(gt=0, strict=True)
    inclusion_reason: RetrievalExplanationReasonCode
    content: str
    input_order: int = Field(gt=0, strict=True)
    representation_order: int = Field(gt=0, strict=True)
    estimated_tokens: int = Field(ge=0, strict=True)

    @model_validator(mode="after")
    def validate_representation(self) -> PlannedRepositoryEvidenceRepresentation:
        expected = planned_full_file_repository_evidence_representation(
            self.source_admitted_input,
            self.representation_order,
        )
        if self != expected:
            raise ValueError("full-file representation must preserve its admitted input unchanged")
        return self


class RepositoryEvidenceRepresentationPlan(BaseModel):
    """Exact full-file plan over the admitted prefix in one complete handoff."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_handoff: RepositoryEvidenceSectionBudgetHandoff
    planner_identity: RepositoryEvidenceRepresentationPlannerIdentity
    maximum_tokens: int = Field(gt=0, strict=True)
    maximum_context_tokens: int = Field(gt=0, strict=True)
    repository_evidence_capacity_tokens: int = Field(gt=0, strict=True)
    planned_representations: tuple[PlannedRepositoryEvidenceRepresentation, ...] = ()
    planned_representation_tokens: int = Field(ge=0, strict=True)
    remaining_repository_evidence_tokens: int = Field(ge=0, strict=True)

    @model_validator(mode="after")
    def validate_plan(self) -> RepositoryEvidenceRepresentationPlan:
        if self.planner_identity != ADMITTED_FULL_FILE_REPRESENTATION_PLANNER_V1:
            raise ValueError("representation plan requires the supported planner identity")

        handoff = self.source_handoff
        if self.maximum_tokens != handoff.maximum_tokens:
            raise ValueError("representation plan must preserve the full model window")
        if self.maximum_context_tokens != handoff.maximum_context_tokens:
            raise ValueError("representation plan must preserve the total context maximum")
        if self.repository_evidence_capacity_tokens != handoff.repository_evidence_capacity_tokens:
            raise ValueError("representation plan must preserve repository-evidence capacity")

        selection = handoff.repository_context_input_result
        if not isinstance(selection, RepositoryContextInputBudgetSelection):
            raise ValueError("representation planning requires a successful budget selection")
        expected_representations = tuple(
            planned_full_file_repository_evidence_representation(item, order)
            for order, item in enumerate(selection.admitted_inputs, start=1)
        )
        if self.planned_representations != expected_representations:
            raise ValueError("representations must preserve every admitted input in lexical order")

        expected_total = sum(item.estimated_tokens for item in expected_representations)
        if self.planned_representation_tokens != expected_total:
            raise ValueError(
                "planned representation tokens must equal the exact representation estimate sum"
            )
        if expected_total != selection.admitted_estimated_tokens:
            raise ValueError(
                "planned representation tokens must preserve admitted token accounting"
            )
        if (
            self.remaining_repository_evidence_tokens
            != self.repository_evidence_capacity_tokens - expected_total
        ):
            raise ValueError(
                "remaining repository-evidence tokens must equal capacity minus planned tokens"
            )
        if self.remaining_repository_evidence_tokens != selection.remaining_tokens:
            raise ValueError(
                "representation plan must preserve remaining repository-selection capacity"
            )
        return self


class RepositoryEvidenceExcerptKind(StrEnum):
    """Closed excerpt kinds supported by deterministic excerpting."""

    FULL_FILE_LINE_RANGE = "full_file_line_range"


class RepositoryEvidenceExcerptingIdentity(BaseModel):
    """Stable name and version of one repository-evidence excerpting contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


ADMITTED_FULL_FILE_LINE_EXCERPTER_V1 = RepositoryEvidenceExcerptingIdentity(
    name="admitted_full_file_lines",
    version=1,
)


class RepositoryEvidenceLineRange(BaseModel):
    """Exact one-based line evidence for one unchanged full-file excerpt."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_line_count: int = Field(ge=0, strict=True)
    start_line: int | None = Field(default=None, gt=0, strict=True)
    end_line: int | None = Field(default=None, gt=0, strict=True)
    excerpt_line_count: int = Field(ge=0, strict=True)

    @model_validator(mode="after")
    def validate_line_range(self) -> RepositoryEvidenceLineRange:
        if self.source_line_count == 0:
            if (
                self.start_line is not None
                or self.end_line is not None
                or self.excerpt_line_count != 0
            ):
                raise ValueError("empty source line evidence requires no line boundaries")
            return self
        if (
            self.start_line != 1
            or self.end_line != self.source_line_count
            or self.excerpt_line_count != self.source_line_count
        ):
            raise ValueError("full-file line evidence must include every source line exactly once")
        return self


class RepositoryEvidenceExcerpt(BaseModel):
    """One exact full-file line excerpt projected from a planned representation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_representation: PlannedRepositoryEvidenceRepresentation
    excerpt_kind: RepositoryEvidenceExcerptKind
    candidate_identity: RetrievalCandidateIdentity
    provenance: RepositoryArtifactProvenance
    lexical_rank: int = Field(gt=0, strict=True)
    inclusion_reason: RetrievalExplanationReasonCode
    content: str
    input_order: int = Field(gt=0, strict=True)
    representation_order: int = Field(gt=0, strict=True)
    excerpt_order: int = Field(gt=0, strict=True)
    line_range: RepositoryEvidenceLineRange
    estimator_identity: RepositoryContextTokenEstimatorIdentity
    estimated_tokens: int = Field(ge=0, strict=True)

    @model_validator(mode="after")
    def validate_excerpt(self) -> RepositoryEvidenceExcerpt:
        expected = repository_evidence_full_file_excerpt(
            self.source_representation,
            self.estimator_identity,
            self.excerpt_order,
        )
        if self != expected:
            raise ValueError(
                "repository-evidence excerpt must preserve its representation and evidence"
            )
        return self


class RepositoryEvidenceExcerptPlan(BaseModel):
    """Exact line excerpts and accounting over one complete representation plan."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_representation_plan: RepositoryEvidenceRepresentationPlan
    excerpting_identity: RepositoryEvidenceExcerptingIdentity
    estimator_identity: RepositoryContextTokenEstimatorIdentity
    maximum_tokens: int = Field(gt=0, strict=True)
    maximum_context_tokens: int = Field(gt=0, strict=True)
    repository_evidence_capacity_tokens: int = Field(gt=0, strict=True)
    planned_representation_tokens: int = Field(ge=0, strict=True)
    excerpts: tuple[RepositoryEvidenceExcerpt, ...] = ()
    excerpt_tokens: int = Field(ge=0, strict=True)
    remaining_repository_evidence_tokens: int = Field(ge=0, strict=True)

    @model_validator(mode="after")
    def validate_excerpt_plan(self) -> RepositoryEvidenceExcerptPlan:
        if self.excerpting_identity != ADMITTED_FULL_FILE_LINE_EXCERPTER_V1:
            raise ValueError("excerpt plan requires the supported excerpting identity")

        source = self.source_representation_plan
        selection = source.source_handoff.repository_context_input_result
        if not isinstance(selection, RepositoryContextInputBudgetSelection):
            raise ValueError("excerpting requires a successful representation plan")
        if self.estimator_identity != selection.estimator_identity:
            raise ValueError("excerpt plan must preserve the source estimator identity")
        if self.maximum_tokens != source.maximum_tokens:
            raise ValueError("excerpt plan must preserve the full model window")
        if self.maximum_context_tokens != source.maximum_context_tokens:
            raise ValueError("excerpt plan must preserve the total context maximum")
        if self.repository_evidence_capacity_tokens != source.repository_evidence_capacity_tokens:
            raise ValueError("excerpt plan must preserve repository-evidence capacity")
        if self.planned_representation_tokens != source.planned_representation_tokens:
            raise ValueError("excerpt plan must preserve the planned representation total")

        expected_excerpts = tuple(
            repository_evidence_full_file_excerpt(
                representation,
                selection.estimator_identity,
                excerpt_order,
            )
            for excerpt_order, representation in enumerate(
                source.planned_representations,
                start=1,
            )
        )
        if self.excerpts != expected_excerpts:
            raise ValueError("excerpts must preserve every planned representation in lexical order")

        expected_excerpt_total = sum(item.estimated_tokens for item in expected_excerpts)
        if self.excerpt_tokens != expected_excerpt_total:
            raise ValueError("excerpt tokens must equal the exact excerpt estimate sum")
        if expected_excerpt_total != source.planned_representation_tokens:
            raise ValueError("excerpt tokens must account for every planned representation token")
        if (
            self.remaining_repository_evidence_tokens
            != self.repository_evidence_capacity_tokens - expected_excerpt_total
        ):
            raise ValueError(
                "remaining repository-evidence tokens must equal capacity minus excerpt tokens"
            )
        if self.remaining_repository_evidence_tokens != source.remaining_repository_evidence_tokens:
            raise ValueError("excerpt plan must preserve remaining representation capacity")
        return self


class RepositoryEvidenceSerializerIdentity(BaseModel):
    """Stable name and version of one repository-evidence serialization contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_REPOSITORY_EVIDENCE_SECTION_SERIALIZER_V1 = RepositoryEvidenceSerializerIdentity(
    name="canonical_repository_evidence_section",
    version=1,
)


class SerializedRepositoryEvidenceItem(BaseModel):
    """Canonical section evidence for one unchanged repository excerpt."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_excerpt: RepositoryEvidenceExcerpt
    candidate_identity: RetrievalCandidateIdentity
    path: str = Field(min_length=1, strict=True)
    inclusion_reason: RetrievalExplanationReasonCode
    lexical_rank: int = Field(gt=0, strict=True)
    input_order: int = Field(gt=0, strict=True)
    representation_order: int = Field(gt=0, strict=True)
    excerpt_order: int = Field(gt=0, strict=True)
    section_order: int = Field(gt=0, strict=True)
    line_range: RepositoryEvidenceLineRange
    content: str
    estimator_identity: RepositoryContextTokenEstimatorIdentity
    estimated_tokens: int = Field(ge=0, strict=True)

    @model_validator(mode="after")
    def validate_item(self) -> SerializedRepositoryEvidenceItem:
        expected = serialized_repository_evidence_item(
            self.source_excerpt,
            self.section_order,
        )
        if self != expected:
            raise ValueError("serialized repository evidence must preserve its excerpt unchanged")
        return self


class SerializedRepositoryEvidenceSection(BaseModel):
    """Canonical ordered repository-evidence section over one complete excerpt plan."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_excerpt_plan: RepositoryEvidenceExcerptPlan
    serializer_identity: RepositoryEvidenceSerializerIdentity
    section: ContextSectionIdentity
    estimator_identity: RepositoryContextTokenEstimatorIdentity
    maximum_tokens: int = Field(gt=0, strict=True)
    maximum_context_tokens: int = Field(gt=0, strict=True)
    repository_evidence_capacity_tokens: int = Field(gt=0, strict=True)
    planned_representation_tokens: int = Field(ge=0, strict=True)
    excerpt_tokens: int = Field(ge=0, strict=True)
    items: tuple[SerializedRepositoryEvidenceItem, ...] = ()
    serialized_tokens: int = Field(ge=0, strict=True)
    remaining_repository_evidence_tokens: int = Field(ge=0, strict=True)

    @model_validator(mode="after")
    def validate_section(self) -> SerializedRepositoryEvidenceSection:
        if self.serializer_identity != CANONICAL_REPOSITORY_EVIDENCE_SECTION_SERIALIZER_V1:
            raise ValueError(
                "repository-evidence section requires the supported serializer identity"
            )
        if self.section is not ContextSectionIdentity.REPOSITORY_EVIDENCE:
            raise ValueError("serialized section must use the repository-evidence identity")

        source = self.source_excerpt_plan
        if self.estimator_identity != source.estimator_identity:
            raise ValueError("serialized section must preserve the estimator identity")
        if self.maximum_tokens != source.maximum_tokens:
            raise ValueError("serialized section must preserve the full model window")
        if self.maximum_context_tokens != source.maximum_context_tokens:
            raise ValueError("serialized section must preserve the total context maximum")
        if self.repository_evidence_capacity_tokens != source.repository_evidence_capacity_tokens:
            raise ValueError("serialized section must preserve repository-evidence capacity")
        if self.planned_representation_tokens != source.planned_representation_tokens:
            raise ValueError("serialized section must preserve the planned representation total")
        if self.excerpt_tokens != source.excerpt_tokens:
            raise ValueError("serialized section must preserve the excerpt total")

        expected_items = tuple(
            serialized_repository_evidence_item(excerpt, section_order)
            for section_order, excerpt in enumerate(source.excerpts, start=1)
        )
        if self.items != expected_items:
            raise ValueError("serialized items must preserve every excerpt in canonical order")

        expected_total = sum(item.estimated_tokens for item in expected_items)
        if self.serialized_tokens != expected_total:
            raise ValueError("serialized tokens must equal the exact section item estimate sum")
        if expected_total != source.excerpt_tokens:
            raise ValueError("serialized tokens must account for every excerpt token")
        if (
            self.remaining_repository_evidence_tokens
            != self.repository_evidence_capacity_tokens - expected_total
        ):
            raise ValueError(
                "remaining repository-evidence tokens must equal capacity minus serialized tokens"
            )
        if self.remaining_repository_evidence_tokens != source.remaining_repository_evidence_tokens:
            raise ValueError("serialized section must preserve remaining excerpt capacity")
        return self


class RepositoryWarningsPlannerIdentity(BaseModel):
    """Stable name and version of one repository-warning planning contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


HARD_FILTER_REPOSITORY_WARNINGS_PLANNER_V1 = RepositoryWarningsPlannerIdentity(
    name="hard_filter_repository_warnings",
    version=1,
)


class PlannedRepositoryWarning(BaseModel):
    """One unsafe or unsuitable example projected from an unchanged exclusion."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_exclusion: RepositoryCandidateExplanationOutput
    candidate_identity: RetrievalCandidateIdentity
    provenance: RepositoryArtifactProvenance
    path: str = Field(min_length=1, strict=True)
    exclusion_reasons: tuple[CandidateFilterReason, ...] = Field(min_length=1)
    evidence_order: int = Field(gt=0, strict=True)
    warning_order: int = Field(gt=0, strict=True)

    @model_validator(mode="after")
    def validate_warning(self) -> PlannedRepositoryWarning:
        expected = planned_repository_warning(
            self.source_exclusion,
            self.evidence_order,
        )
        if self != expected or self.warning_order != self.evidence_order:
            raise ValueError("repository warning must preserve its hard-filter exclusion unchanged")
        return self


class RepositoryWarningsSectionPlan(BaseModel):
    """Canonical warnings-section plan over one complete serialized evidence section."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_repository_evidence_section: SerializedRepositoryEvidenceSection
    planner_identity: RepositoryWarningsPlannerIdentity
    section: ContextSectionIdentity
    warnings: tuple[PlannedRepositoryWarning, ...] = ()

    @model_validator(mode="after")
    def validate_plan(self) -> RepositoryWarningsSectionPlan:
        if self.planner_identity != HARD_FILTER_REPOSITORY_WARNINGS_PLANNER_V1:
            raise ValueError("warnings plan requires the supported planner identity")
        if self.section is not ContextSectionIdentity.WARNINGS:
            raise ValueError("warnings plan must use the warnings section identity")

        expected_warnings = tuple(
            planned_repository_warning(exclusion, evidence_order)
            for evidence_order, exclusion in enumerate(
                repository_evidence_hard_filter_exclusions(self.source_repository_evidence_section),
                start=1,
            )
        )
        if self.warnings != expected_warnings:
            raise ValueError(
                "warnings must preserve every hard-filter exclusion in existing evidence order"
            )
        return self


class RepositoryWarningsSerializerIdentity(BaseModel):
    """Stable name and version of one repository-warnings serialization contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_REPOSITORY_WARNINGS_SECTION_SERIALIZER_V1 = RepositoryWarningsSerializerIdentity(
    name="canonical_repository_warnings_section",
    version=1,
)


class SerializedRepositoryWarningItem(BaseModel):
    """Canonical warnings-section evidence for one unchanged planned warning."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_warning: PlannedRepositoryWarning
    candidate_identity: RetrievalCandidateIdentity
    provenance: RepositoryArtifactProvenance
    path: str = Field(min_length=1, strict=True)
    exclusion_reasons: tuple[CandidateFilterReason, ...] = Field(min_length=1)
    evidence_order: int = Field(gt=0, strict=True)
    warning_order: int = Field(gt=0, strict=True)
    section_order: int = Field(gt=0, strict=True)

    @model_validator(mode="after")
    def validate_item(self) -> SerializedRepositoryWarningItem:
        expected = serialized_repository_warning_item(
            self.source_warning,
            self.section_order,
        )
        if self != expected or self.section_order != self.source_warning.warning_order:
            raise ValueError(
                "serialized repository warning must preserve its planned warning unchanged"
            )
        return self


class SerializedRepositoryWarningsSection(BaseModel):
    """Canonical structured warnings section over one complete warnings plan."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_warnings_plan: RepositoryWarningsSectionPlan
    serializer_identity: RepositoryWarningsSerializerIdentity
    section: ContextSectionIdentity
    items: tuple[SerializedRepositoryWarningItem, ...] = ()

    @model_validator(mode="after")
    def validate_section(self) -> SerializedRepositoryWarningsSection:
        if self.serializer_identity != CANONICAL_REPOSITORY_WARNINGS_SECTION_SERIALIZER_V1:
            raise ValueError("warnings section requires the supported serializer identity")
        if self.section is not ContextSectionIdentity.WARNINGS:
            raise ValueError("serialized warnings section must use the warnings identity")

        expected_items = tuple(
            serialized_repository_warning_item(warning, section_order)
            for section_order, warning in enumerate(
                self.source_warnings_plan.warnings,
                start=1,
            )
        )
        if self.items != expected_items:
            raise ValueError(
                "serialized warning items must preserve every planned warning in warning order"
            )
        return self


def repository_evidence_section_budget(
    allocation: ContextSectionBudgetAllocation,
) -> ContextSectionBudget:
    """Return the canonical repository-evidence allocation."""

    return next(
        budget
        for budget in allocation.section_budgets
        if budget.section is ContextSectionIdentity.REPOSITORY_EVIDENCE
    )


def planned_full_file_repository_evidence_representation(
    admitted_input: EstimatedRepositoryContextInput,
    representation_order: int,
) -> PlannedRepositoryEvidenceRepresentation:
    """Project one admitted input into unchanged full-file representation metadata."""

    return PlannedRepositoryEvidenceRepresentation.model_construct(
        source_admitted_input=admitted_input,
        representation_kind=RepositoryEvidenceRepresentationKind.FULL_FILE,
        candidate_identity=admitted_input.candidate_identity,
        provenance=admitted_input.provenance,
        lexical_rank=admitted_input.lexical_rank,
        inclusion_reason=admitted_input.inclusion_reason,
        content=admitted_input.content,
        input_order=admitted_input.input_order,
        representation_order=representation_order,
        estimated_tokens=admitted_input.estimated_tokens,
    )


def repository_evidence_line_count(content: str) -> int:
    """Count LF-delimited physical lines without inventing a trailing empty line."""

    if not content:
        return 0
    return content.count("\n") + (0 if content.endswith("\n") else 1)


def repository_evidence_full_file_excerpt(
    representation: PlannedRepositoryEvidenceRepresentation,
    estimator_identity: RepositoryContextTokenEstimatorIdentity,
    excerpt_order: int,
) -> RepositoryEvidenceExcerpt:
    """Project one full-file representation into exact unchanged line evidence."""

    line_count = repository_evidence_line_count(representation.content)
    line_range = RepositoryEvidenceLineRange.model_construct(
        source_line_count=line_count,
        start_line=1 if line_count else None,
        end_line=line_count or None,
        excerpt_line_count=line_count,
    )
    return RepositoryEvidenceExcerpt.model_construct(
        source_representation=representation,
        excerpt_kind=RepositoryEvidenceExcerptKind.FULL_FILE_LINE_RANGE,
        candidate_identity=representation.candidate_identity,
        provenance=representation.provenance,
        lexical_rank=representation.lexical_rank,
        inclusion_reason=representation.inclusion_reason,
        content=representation.content,
        input_order=representation.input_order,
        representation_order=representation.representation_order,
        excerpt_order=excerpt_order,
        line_range=line_range,
        estimator_identity=estimator_identity,
        estimated_tokens=representation.estimated_tokens,
    )


def serialized_repository_evidence_item(
    excerpt: RepositoryEvidenceExcerpt,
    section_order: int,
) -> SerializedRepositoryEvidenceItem:
    """Project one excerpt into its canonical unchanged section representation."""

    return SerializedRepositoryEvidenceItem.model_construct(
        source_excerpt=excerpt,
        candidate_identity=excerpt.candidate_identity,
        path=excerpt.provenance.path,
        inclusion_reason=excerpt.inclusion_reason,
        lexical_rank=excerpt.lexical_rank,
        input_order=excerpt.input_order,
        representation_order=excerpt.representation_order,
        excerpt_order=excerpt.excerpt_order,
        section_order=section_order,
        line_range=excerpt.line_range,
        content=excerpt.content,
        estimator_identity=excerpt.estimator_identity,
        estimated_tokens=excerpt.estimated_tokens,
    )


def repository_evidence_hard_filter_exclusions(
    section: SerializedRepositoryEvidenceSection,
) -> tuple[RepositoryCandidateExplanationOutput, ...]:
    """Return unchanged hard-filter exclusions carried by the serialized section."""

    handoff = section.source_excerpt_plan.source_representation_plan.source_handoff
    result = handoff.repository_context_input_result
    if not isinstance(result, RepositoryContextInputBudgetSelection):
        raise ValueError("serialized repository evidence requires a successful budget selection")
    return result.excluded_candidates


def planned_repository_warning(
    exclusion: RepositoryCandidateExplanationOutput,
    evidence_order: int,
) -> PlannedRepositoryWarning:
    """Project one existing hard-filter exclusion into canonical warning metadata."""

    filter_decision = exclusion.decision.score_decision.filter_decision
    candidate = filter_decision.candidate
    return PlannedRepositoryWarning.model_construct(
        source_exclusion=exclusion,
        candidate_identity=candidate.identity,
        provenance=candidate.provenance,
        path=candidate.provenance.path,
        exclusion_reasons=filter_decision.reasons,
        evidence_order=evidence_order,
        warning_order=evidence_order,
    )


def serialized_repository_warning_item(
    warning: PlannedRepositoryWarning,
    section_order: int,
) -> SerializedRepositoryWarningItem:
    """Project one planned warning into canonical unchanged section evidence."""

    return SerializedRepositoryWarningItem.model_construct(
        source_warning=warning,
        candidate_identity=warning.candidate_identity,
        provenance=warning.provenance,
        path=warning.path,
        exclusion_reasons=warning.exclusion_reasons,
        evidence_order=warning.evidence_order,
        warning_order=warning.warning_order,
        section_order=section_order,
    )
