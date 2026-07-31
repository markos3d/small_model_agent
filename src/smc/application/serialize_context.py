"""Wrap a complete structured output contract in canonical context serialization."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.serialize_output_contract import OutputContractSerializationResult
from smc.domain.context import CANONICAL_CONTEXT_SERIALIZER_V1, SerializedContext
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.output_contract import SerializedOutputContractSection
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type ContextSerializationResult = (
    SerializedContext
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class SerializeContextRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    output_contract_result: OutputContractSerializationResult


class DeterministicContextSerializer:
    """Establish a canonical boundary without changing the structured source."""

    def serialize(self, request: SerializeContextRequest) -> ContextSerializationResult:
        source = request.output_contract_result
        if not isinstance(source, SerializedOutputContractSection):
            return source

        return SerializedContext(
            serializer_identity=CANONICAL_CONTEXT_SERIALIZER_V1,
            output_contract_section=source,
        )
