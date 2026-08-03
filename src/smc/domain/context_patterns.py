"""Closed contract for deterministic approved-pattern section planning."""

from __future__ import annotations

import re
from datetime import date
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from smc.domain.context_architecture import SerializedArchitectureConstraintsSection
from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.pattern import Pattern, PatternProvenance, PatternQuality, PatternStatus

_IDENTIFIER_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"
_VERSION_PATTERN = re.compile(r"^[0-9]+(?:\.[0-9]+)*$")
_CONSTRAINT_CLAUSE_PATTERN = re.compile(r"^(>=|>|<=|<|==)([0-9]+(?:\.[0-9]+)*)$")


class ApprovedPatternsSectionPlannerIdentity(BaseModel):
    """Stable name and version of one approved-pattern planner."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


APPROVED_PATTERNS_SECTION_PLANNER_V1 = ApprovedPatternsSectionPlannerIdentity(
    name="explicit_intent_stack_approved_patterns",
    version=1,
)


class ProjectStackVersion(BaseModel):
    """One explicit detected project-stack version supplied to pattern planning."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    stack: str = Field(min_length=1, pattern=_IDENTIFIER_PATTERN, strict=True)
    version: str = Field(min_length=1, strict=True)

    @field_validator("version")
    @classmethod
    def validate_version(cls, value: str) -> str:
        if _VERSION_PATTERN.fullmatch(value) is None:
            raise ValueError("project stack versions must be numeric dotted versions")
        return value


class PatternSelectionOutcome(StrEnum):
    SELECTED = "selected"
    EXCLUDED = "excluded"


class StackCompatibilityOutcome(StrEnum):
    COMPATIBLE = "compatible"
    STACK_NOT_DETECTED = "stack_not_detected"
    VERSION_INCOMPATIBLE = "version_incompatible"
    CONSTRAINT_UNSUPPORTED = "constraint_unsupported"


class PatternExclusionReason(StrEnum):
    NOT_APPROVED = "not_approved"
    INTENT_MISMATCH = "intent_mismatch"
    STACK_NOT_DETECTED = "stack_not_detected"
    STACK_VERSION_INCOMPATIBLE = "stack_version_incompatible"
    STACK_CONSTRAINT_UNSUPPORTED = "stack_constraint_unsupported"


_EXCLUSION_REASON_ORDER = {reason: order for order, reason in enumerate(PatternExclusionReason)}


class PatternStackCompatibilityCheck(BaseModel):
    """Exact evidence for one required pattern-stack constraint."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    stack: str = Field(min_length=1, pattern=_IDENTIFIER_PATTERN, strict=True)
    required_constraint: str = Field(min_length=1, strict=True)
    actual_version: str | None = Field(default=None, min_length=1, strict=True)
    outcome: StackCompatibilityOutcome

    @field_validator("actual_version")
    @classmethod
    def validate_actual_version(cls, value: str | None) -> str | None:
        if value is not None and _VERSION_PATTERN.fullmatch(value) is None:
            raise ValueError("actual stack version must be a numeric dotted version")
        return value

    @model_validator(mode="after")
    def validate_check(self) -> PatternStackCompatibilityCheck:
        expected = pattern_stack_compatibility_check(
            self.stack,
            self.required_constraint,
            self.actual_version,
        )
        if self != expected:
            raise ValueError("stack compatibility outcome must match its exact evidence")
        return self


class PatternSelectionDecision(BaseModel):
    """Canonical inclusion or exclusion evidence for one inventory pattern."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    pattern: Pattern
    outcome: PatternSelectionOutcome
    matched_intents: tuple[str, ...] = ()
    stack_checks: tuple[PatternStackCompatibilityCheck, ...]
    exclusion_reasons: tuple[PatternExclusionReason, ...] = ()

    @model_validator(mode="after")
    def validate_decision(self) -> PatternSelectionDecision:
        if self.matched_intents != tuple(sorted(self.matched_intents)) or not set(
            self.matched_intents
        ).issubset(self.pattern.intents):
            raise ValueError("matched intents must be an ordered subset of pattern intents")
        expected_stack_evidence = tuple(self.pattern.stack.items())
        actual_stack_evidence = tuple(
            (check.stack, check.required_constraint) for check in self.stack_checks
        )
        if actual_stack_evidence != expected_stack_evidence:
            raise ValueError("stack checks must preserve every pattern constraint in order")
        expected_reasons = pattern_exclusion_reasons(
            self.pattern,
            self.matched_intents,
            self.stack_checks,
        )
        if self.exclusion_reasons != expected_reasons:
            raise ValueError("pattern decision must preserve exact exclusion reasons")
        expected_outcome = (
            PatternSelectionOutcome.EXCLUDED
            if expected_reasons
            else PatternSelectionOutcome.SELECTED
        )
        if self.outcome is not expected_outcome:
            raise ValueError("pattern decision outcome must match its exclusion evidence")
        return self


class ApprovedPatternsSectionPlan(BaseModel):
    """Selected approved patterns plus complete explicit inventory decisions."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_architecture_constraints_section: SerializedArchitectureConstraintsSection
    planner_identity: ApprovedPatternsSectionPlannerIdentity
    section: ContextSectionIdentity
    pattern_inventory: tuple[Pattern, ...]
    task_intents: tuple[str, ...] = Field(min_length=1)
    project_stack_versions: tuple[ProjectStackVersion, ...] = Field(min_length=1)
    decisions: tuple[PatternSelectionDecision, ...]
    selected_patterns: tuple[Pattern, ...] = ()

    @field_validator("task_intents")
    @classmethod
    def validate_task_intents(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return normalize_task_intents(values)

    @field_validator("project_stack_versions")
    @classmethod
    def validate_project_stack_versions(
        cls, values: tuple[ProjectStackVersion, ...]
    ) -> tuple[ProjectStackVersion, ...]:
        return normalize_project_stack_versions(values)

    @model_validator(mode="after")
    def validate_plan(self) -> ApprovedPatternsSectionPlan:
        if self.planner_identity != APPROVED_PATTERNS_SECTION_PLANNER_V1:
            raise ValueError("approved-pattern plan requires the supported planner identity")
        if self.section is not ContextSectionIdentity.PATTERNS:
            raise ValueError("approved-pattern plan must use the patterns section identity")
        identifiers = tuple(pattern.id for pattern in self.pattern_inventory)
        if len(set(identifiers)) != len(identifiers):
            raise ValueError("pattern inventory must not contain duplicate identifiers")

        expected_decisions = plan_pattern_selection(
            self.pattern_inventory,
            self.task_intents,
            self.project_stack_versions,
        )
        if self.decisions != expected_decisions:
            raise ValueError("approved-pattern plan must preserve exact canonical decisions")
        expected_selected = tuple(
            decision.pattern
            for decision in expected_decisions
            if decision.outcome is PatternSelectionOutcome.SELECTED
        )
        if self.selected_patterns != expected_selected:
            raise ValueError("approved-pattern plan must preserve exact selected patterns")
        return self


class ApprovedPatternsSectionSerializerIdentity(BaseModel):
    """Stable name and version of one approved-pattern serializer."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_APPROVED_PATTERNS_SECTION_SERIALIZER_V1 = ApprovedPatternsSectionSerializerIdentity(
    name="canonical_approved_patterns_section",
    version=1,
)


class SerializedApprovedPatternItem(BaseModel):
    """Canonical section item for one unchanged selected approved pattern."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_pattern: Pattern
    source_decision: PatternSelectionDecision
    id: str = Field(min_length=1, pattern=_IDENTIFIER_PATTERN)
    name: str = Field(min_length=1)
    status: PatternStatus
    quality: PatternQuality
    intents: tuple[str, ...] = Field(min_length=1)
    stack: dict[str, str] = Field(min_length=1)
    source: PatternProvenance
    allowed_copy: tuple[str, ...] = Field(min_length=1)
    prohibited_copy: tuple[str, ...] = Field(min_length=1)
    constraints: tuple[str, ...] = Field(min_length=1)
    valid_from: date | None = None
    valid_until: date | None = None
    replacement_id: str | None = Field(default=None, min_length=1, pattern=_IDENTIFIER_PATTERN)
    metadata_path: str = Field(min_length=1)
    source_paths: tuple[str, ...] = ()
    section_order: int = Field(gt=0, strict=True)

    @model_validator(mode="after")
    def validate_item(self) -> SerializedApprovedPatternItem:
        expected = serialized_approved_pattern_item(self.source_decision, self.section_order)
        if self != expected or self.source_pattern != self.source_decision.pattern:
            raise ValueError(
                "serialized approved pattern must preserve its source pattern and "
                "decision unchanged"
            )
        return self


class SerializedApprovedPatternsSection(BaseModel):
    """Canonical approved-pattern section preserving its complete selection plan."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_approved_patterns_plan: ApprovedPatternsSectionPlan
    serializer_identity: ApprovedPatternsSectionSerializerIdentity
    section: ContextSectionIdentity
    items: tuple[SerializedApprovedPatternItem, ...] = ()

    @model_validator(mode="after")
    def validate_section(self) -> SerializedApprovedPatternsSection:
        if self.serializer_identity != CANONICAL_APPROVED_PATTERNS_SECTION_SERIALIZER_V1:
            raise ValueError("approved-pattern section requires the supported serializer identity")
        if self.section is not ContextSectionIdentity.PATTERNS:
            raise ValueError("serialized approved patterns must use the patterns identity")

        expected_items = tuple(
            serialized_approved_pattern_item(decision, section_order)
            for section_order, decision in enumerate(
                selected_pattern_decisions(self.source_approved_patterns_plan),
                start=1,
            )
        )
        if self.items != expected_items:
            raise ValueError(
                "serialized approved-pattern items must preserve every selected pattern "
                "and decision in plan order"
            )
        return self


def normalize_task_intents(values: tuple[str, ...]) -> tuple[str, ...]:
    """Validate and canonically order explicit symbolic task intents."""

    normalized = tuple(sorted(values))
    if any(re.fullmatch(_IDENTIFIER_PATTERN, value) is None for value in normalized):
        raise ValueError("task intents must use identifier characters only")
    if len(set(normalized)) != len(normalized):
        raise ValueError("task intents must not contain duplicates")
    return normalized


def normalize_project_stack_versions(
    values: tuple[ProjectStackVersion, ...],
) -> tuple[ProjectStackVersion, ...]:
    """Validate unique stack evidence and place it in canonical stack order."""

    normalized = tuple(sorted(values, key=lambda value: value.stack))
    stacks = tuple(value.stack for value in normalized)
    if len(set(stacks)) != len(stacks):
        raise ValueError("project stack versions must not contain duplicate stacks")
    return normalized


def plan_pattern_selection(
    inventory: tuple[Pattern, ...],
    task_intents: tuple[str, ...],
    project_stack_versions: tuple[ProjectStackVersion, ...],
) -> tuple[PatternSelectionDecision, ...]:
    """Decide every inventory pattern in canonical identity and provenance order."""

    return tuple(
        pattern_selection_decision(pattern, task_intents, project_stack_versions)
        for pattern in sorted(inventory, key=lambda item: (item.id, item.metadata_path))
    )


def selected_pattern_decisions(
    plan: ApprovedPatternsSectionPlan,
) -> tuple[PatternSelectionDecision, ...]:
    """Return the selected decisions in their existing canonical plan order."""

    return tuple(
        decision
        for decision in plan.decisions
        if decision.outcome is PatternSelectionOutcome.SELECTED
    )


def serialized_approved_pattern_item(
    decision: PatternSelectionDecision,
    section_order: int,
) -> SerializedApprovedPatternItem:
    """Project one selected pattern and its decision without inventing evidence."""

    pattern = decision.pattern
    return SerializedApprovedPatternItem.model_construct(
        source_pattern=pattern,
        source_decision=decision,
        id=pattern.id,
        name=pattern.name,
        status=pattern.status,
        quality=pattern.quality,
        intents=pattern.intents,
        stack=pattern.stack,
        source=pattern.source,
        allowed_copy=pattern.allowed_copy,
        prohibited_copy=pattern.prohibited_copy,
        constraints=pattern.constraints,
        valid_from=pattern.valid_from,
        valid_until=pattern.valid_until,
        replacement_id=pattern.replacement_id,
        metadata_path=pattern.metadata_path,
        source_paths=pattern.source_paths,
        section_order=section_order,
    )


def pattern_selection_decision(
    pattern: Pattern,
    task_intents: tuple[str, ...],
    project_stack_versions: tuple[ProjectStackVersion, ...],
) -> PatternSelectionDecision:
    """Evaluate the closed status, exact-intent, and conjunctive-stack policy."""

    normalized_intents = normalize_task_intents(task_intents)
    normalized_versions = normalize_project_stack_versions(project_stack_versions)
    matched_intents = tuple(sorted(set(pattern.intents).intersection(normalized_intents)))
    versions_by_stack = {item.stack: item.version for item in normalized_versions}
    stack_checks = tuple(
        pattern_stack_compatibility_check(stack, constraint, versions_by_stack.get(stack))
        for stack, constraint in pattern.stack.items()
    )

    exclusion_reasons = pattern_exclusion_reasons(pattern, matched_intents, stack_checks)
    outcome = (
        PatternSelectionOutcome.EXCLUDED if exclusion_reasons else PatternSelectionOutcome.SELECTED
    )
    return PatternSelectionDecision.model_construct(
        pattern=pattern,
        outcome=outcome,
        matched_intents=matched_intents,
        stack_checks=stack_checks,
        exclusion_reasons=exclusion_reasons,
    )


def pattern_exclusion_reasons(
    pattern: Pattern,
    matched_intents: tuple[str, ...],
    stack_checks: tuple[PatternStackCompatibilityCheck, ...],
) -> tuple[PatternExclusionReason, ...]:
    """Return every canonical reason that prevents selection."""

    reasons: list[PatternExclusionReason] = []
    if pattern.status is not PatternStatus.APPROVED:
        reasons.append(PatternExclusionReason.NOT_APPROVED)
    if not matched_intents:
        reasons.append(PatternExclusionReason.INTENT_MISMATCH)
    stack_reason_by_outcome = {
        StackCompatibilityOutcome.STACK_NOT_DETECTED: PatternExclusionReason.STACK_NOT_DETECTED,
        StackCompatibilityOutcome.VERSION_INCOMPATIBLE: (
            PatternExclusionReason.STACK_VERSION_INCOMPATIBLE
        ),
        StackCompatibilityOutcome.CONSTRAINT_UNSUPPORTED: (
            PatternExclusionReason.STACK_CONSTRAINT_UNSUPPORTED
        ),
    }
    reasons.extend(
        stack_reason_by_outcome[check.outcome]
        for check in stack_checks
        if check.outcome in stack_reason_by_outcome
    )
    return tuple(sorted(set(reasons), key=lambda reason: _EXCLUSION_REASON_ORDER[reason]))


def pattern_stack_compatibility_check(
    stack: str,
    required_constraint: str,
    actual_version: str | None,
) -> PatternStackCompatibilityCheck:
    """Evaluate one supported numeric constraint without guessing missing evidence."""

    clauses = _parse_constraint(required_constraint)
    if clauses is None:
        outcome = StackCompatibilityOutcome.CONSTRAINT_UNSUPPORTED
    elif actual_version is None:
        outcome = StackCompatibilityOutcome.STACK_NOT_DETECTED
    elif all(
        _compare_versions(actual_version, required_version, operator)
        for operator, required_version in clauses
    ):
        outcome = StackCompatibilityOutcome.COMPATIBLE
    else:
        outcome = StackCompatibilityOutcome.VERSION_INCOMPATIBLE
    return PatternStackCompatibilityCheck.model_construct(
        stack=stack,
        required_constraint=required_constraint,
        actual_version=actual_version,
        outcome=outcome,
    )


def _parse_constraint(constraint: str) -> tuple[tuple[str, str], ...] | None:
    clauses: list[tuple[str, str]] = []
    for raw_clause in constraint.split(","):
        match = _CONSTRAINT_CLAUSE_PATTERN.fullmatch(raw_clause.strip())
        if match is None:
            return None
        clauses.append((match.group(1), match.group(2)))
    return tuple(clauses) if clauses else None


def _compare_versions(actual: str, required: str, operator: str) -> bool:
    actual_parts = tuple(int(part) for part in actual.split("."))
    required_parts = tuple(int(part) for part in required.split("."))
    width = max(len(actual_parts), len(required_parts))
    actual_key = actual_parts + (0,) * (width - len(actual_parts))
    required_key = required_parts + (0,) * (width - len(required_parts))
    comparisons = {
        ">=": actual_key >= required_key,
        ">": actual_key > required_key,
        "<=": actual_key <= required_key,
        "<": actual_key < required_key,
        "==": actual_key == required_key,
    }
    return comparisons[operator]
