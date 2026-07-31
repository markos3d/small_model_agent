"""Serialize planned output directives into one canonical structured section."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.plan_output_contract_section import OutputContractSectionPlanningResult
from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.output_contract import (
    CANONICAL_OUTPUT_CONTRACT_SECTION_SERIALIZER_V1,
    OutputContractSectionPlan,
    SerializedOutputContractSection,
    serialized_output_prohibition_directive,
    serialized_required_response_element_directive,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type OutputContractSerializationResult = (
    SerializedOutputContractSection
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class SerializeOutputContractRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    output_contract_result: OutputContractSectionPlanningResult


class DeterministicOutputContractSerializer:
    """Project every output directive one-to-one into a canonical section."""

    def serialize(
        self,
        request: SerializeOutputContractRequest,
    ) -> OutputContractSerializationResult:
        source = request.output_contract_result
        if not isinstance(source, OutputContractSectionPlan):
            return source

        required_response_elements = tuple(
            serialized_required_response_element_directive(directive, section_order)
            for section_order, directive in enumerate(source.required_response_elements, start=1)
        )
        prohibitions = tuple(
            serialized_output_prohibition_directive(directive, section_order)
            for section_order, directive in enumerate(source.prohibitions, start=1)
        )
        return SerializedOutputContractSection(
            source_output_contract_plan=source,
            serializer_identity=CANONICAL_OUTPUT_CONTRACT_SECTION_SERIALIZER_V1,
            section=ContextSectionIdentity.OUTPUT_CONTRACT,
            required_response_elements=required_response_elements,
            prohibitions=prohibitions,
        )
