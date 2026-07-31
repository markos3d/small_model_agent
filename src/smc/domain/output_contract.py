"""Closed domain contract for deterministic context-only output planning."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.repository_evidence import SerializedRepositoryWarningsSection


class ContextOnlyOutputContractPlannerIdentity(BaseModel):
    """Stable name and version of one context-only output-contract planner."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CONTEXT_ONLY_OUTPUT_CONTRACT_PLANNER_V1 = ContextOnlyOutputContractPlannerIdentity(
    name="context_only_output_contract",
    version=1,
)


class RequiredResponseElementIdentity(StrEnum):
    """Closed required response elements for context-only output."""

    CONCISE_TASK_INTERPRETATION = "concise_task_interpretation"
    FILES_THAT_SHOULD_CHANGE = "files_that_should_change"
    IMPLEMENTATION_PLAN = "implementation_plan"
    RISKS_AND_UNKNOWNS = "risks_and_unknowns"


class OutputProhibitionIdentity(StrEnum):
    """Closed prohibitions for context-only output."""

    WRITE_CODE = "write_code"
    CALL_TOOLS_NOT_LISTED_BY_RUNTIME = "call_tools_not_listed_by_runtime"


CANONICAL_REQUIRED_RESPONSE_ELEMENTS: tuple[RequiredResponseElementIdentity, ...] = (
    RequiredResponseElementIdentity.CONCISE_TASK_INTERPRETATION,
    RequiredResponseElementIdentity.FILES_THAT_SHOULD_CHANGE,
    RequiredResponseElementIdentity.IMPLEMENTATION_PLAN,
    RequiredResponseElementIdentity.RISKS_AND_UNKNOWNS,
)

CANONICAL_OUTPUT_PROHIBITIONS: tuple[OutputProhibitionIdentity, ...] = (
    OutputProhibitionIdentity.WRITE_CODE,
    OutputProhibitionIdentity.CALL_TOOLS_NOT_LISTED_BY_RUNTIME,
)


class RequiredResponseElementDirective(BaseModel):
    """One canonically ordered required context-only response element."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    identity: RequiredResponseElementIdentity
    directive_order: int = Field(gt=0, strict=True)

    @model_validator(mode="after")
    def validate_directive(self) -> RequiredResponseElementDirective:
        expected_order = CANONICAL_REQUIRED_RESPONSE_ELEMENTS.index(self.identity) + 1
        if self.directive_order != expected_order:
            raise ValueError("required response element must use its canonical directive order")
        return self


class OutputProhibitionDirective(BaseModel):
    """One canonically ordered context-only output prohibition."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    identity: OutputProhibitionIdentity
    directive_order: int = Field(gt=0, strict=True)

    @model_validator(mode="after")
    def validate_directive(self) -> OutputProhibitionDirective:
        expected_order = CANONICAL_OUTPUT_PROHIBITIONS.index(self.identity) + 1
        if self.directive_order != expected_order:
            raise ValueError("output prohibition must use its canonical directive order")
        return self


class OutputContractSectionPlan(BaseModel):
    """Canonical structured output directives over one complete warnings section."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_repository_warnings_section: SerializedRepositoryWarningsSection
    planner_identity: ContextOnlyOutputContractPlannerIdentity
    section: ContextSectionIdentity
    required_response_elements: tuple[RequiredResponseElementDirective, ...]
    prohibitions: tuple[OutputProhibitionDirective, ...]

    @model_validator(mode="after")
    def validate_plan(self) -> OutputContractSectionPlan:
        if self.planner_identity != CONTEXT_ONLY_OUTPUT_CONTRACT_PLANNER_V1:
            raise ValueError("output-contract plan requires the supported planner identity")
        if self.section is not ContextSectionIdentity.OUTPUT_CONTRACT:
            raise ValueError("output-contract plan must use the output-contract section identity")

        expected_requirements = canonical_required_response_element_directives()
        if self.required_response_elements != expected_requirements:
            raise ValueError(
                "output-contract plan must contain every required response element "
                "in canonical order"
            )
        expected_prohibitions = canonical_output_prohibition_directives()
        if self.prohibitions != expected_prohibitions:
            raise ValueError(
                "output-contract plan must contain every prohibition in canonical order"
            )
        return self


class OutputContractSerializerIdentity(BaseModel):
    """Stable name and version of one output-contract serialization contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_OUTPUT_CONTRACT_SECTION_SERIALIZER_V1 = OutputContractSerializerIdentity(
    name="canonical_output_contract_section",
    version=1,
)


class SerializedRequiredResponseElementDirective(BaseModel):
    """One required response element serialized without changing its directive."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_directive: RequiredResponseElementDirective
    identity: RequiredResponseElementIdentity
    directive_order: int = Field(gt=0, strict=True)
    section_order: int = Field(gt=0, strict=True)

    @model_validator(mode="after")
    def validate_item(self) -> SerializedRequiredResponseElementDirective:
        expected = serialized_required_response_element_directive(
            self.source_directive,
            self.section_order,
        )
        if self != expected or self.section_order != self.source_directive.directive_order:
            raise ValueError(
                "serialized required response element must preserve its directive unchanged"
            )
        return self


class SerializedOutputProhibitionDirective(BaseModel):
    """One output prohibition serialized without changing its directive."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_directive: OutputProhibitionDirective
    identity: OutputProhibitionIdentity
    directive_order: int = Field(gt=0, strict=True)
    section_order: int = Field(gt=0, strict=True)

    @model_validator(mode="after")
    def validate_item(self) -> SerializedOutputProhibitionDirective:
        expected = serialized_output_prohibition_directive(
            self.source_directive,
            self.section_order,
        )
        if self != expected or self.section_order != self.source_directive.directive_order:
            raise ValueError("serialized output prohibition must preserve its directive unchanged")
        return self


class SerializedOutputContractSection(BaseModel):
    """Canonical structured output contract over one complete directive plan."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_output_contract_plan: OutputContractSectionPlan
    serializer_identity: OutputContractSerializerIdentity
    section: ContextSectionIdentity
    required_response_elements: tuple[SerializedRequiredResponseElementDirective, ...]
    prohibitions: tuple[SerializedOutputProhibitionDirective, ...]

    @model_validator(mode="after")
    def validate_section(self) -> SerializedOutputContractSection:
        if self.serializer_identity != CANONICAL_OUTPUT_CONTRACT_SECTION_SERIALIZER_V1:
            raise ValueError("output-contract section requires the supported serializer identity")
        if self.section is not ContextSectionIdentity.OUTPUT_CONTRACT:
            raise ValueError("serialized output contract must use the output-contract identity")

        expected_requirements = tuple(
            serialized_required_response_element_directive(directive, section_order)
            for section_order, directive in enumerate(
                self.source_output_contract_plan.required_response_elements,
                start=1,
            )
        )
        if self.required_response_elements != expected_requirements:
            raise ValueError(
                "serialized required response elements must preserve every directive "
                "in canonical order"
            )

        expected_prohibitions = tuple(
            serialized_output_prohibition_directive(directive, section_order)
            for section_order, directive in enumerate(
                self.source_output_contract_plan.prohibitions,
                start=1,
            )
        )
        if self.prohibitions != expected_prohibitions:
            raise ValueError(
                "serialized output prohibitions must preserve every directive in canonical order"
            )
        return self


def canonical_required_response_element_directives() -> tuple[
    RequiredResponseElementDirective, ...
]:
    """Return every required response element in documented order."""

    return tuple(
        RequiredResponseElementDirective.model_construct(
            identity=identity,
            directive_order=order,
        )
        for order, identity in enumerate(CANONICAL_REQUIRED_RESPONSE_ELEMENTS, start=1)
    )


def canonical_output_prohibition_directives() -> tuple[OutputProhibitionDirective, ...]:
    """Return every context-only output prohibition in documented order."""

    return tuple(
        OutputProhibitionDirective.model_construct(
            identity=identity,
            directive_order=order,
        )
        for order, identity in enumerate(CANONICAL_OUTPUT_PROHIBITIONS, start=1)
    )


def serialized_required_response_element_directive(
    directive: RequiredResponseElementDirective,
    section_order: int,
) -> SerializedRequiredResponseElementDirective:
    """Project one required response element into its unchanged serialized form."""

    return SerializedRequiredResponseElementDirective.model_construct(
        source_directive=directive,
        identity=directive.identity,
        directive_order=directive.directive_order,
        section_order=section_order,
    )


def serialized_output_prohibition_directive(
    directive: OutputProhibitionDirective,
    section_order: int,
) -> SerializedOutputProhibitionDirective:
    """Project one output prohibition into its unchanged serialized form."""

    return SerializedOutputProhibitionDirective.model_construct(
        source_directive=directive,
        identity=directive.identity,
        directive_order=directive.directive_order,
        section_order=section_order,
    )
