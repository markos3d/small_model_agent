"""Build the canonical stored-context packet payload without performing I/O."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.explain_context import ContextExplanationResult
from smc.domain.context_explanation import ContextExplanation
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure
from smc.domain.stored_context_packet import (
    CANONICAL_STORED_CONTEXT_PACKET_V1,
    StoredContextPacket,
)

type StoredContextPacketResult = (
    StoredContextPacket
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class BuildStoredContextPacketRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    explanation_result: ContextExplanationResult


class DeterministicStoredContextPacketBuilder:
    """Establish a storable payload boundary without performing persistence."""

    def build(self, request: BuildStoredContextPacketRequest) -> StoredContextPacketResult:
        source = request.explanation_result
        if not isinstance(source, ContextExplanation):
            return source

        return StoredContextPacket(
            contract_identity=CANONICAL_STORED_CONTEXT_PACKET_V1,
            source_explanation=source,
        )
