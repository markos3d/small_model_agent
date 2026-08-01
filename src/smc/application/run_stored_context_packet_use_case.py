"""Build and persist one session-owned stored-context packet."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from smc.application.build_stored_context_packet import (
    BuildStoredContextPacketRequest,
    DeterministicStoredContextPacketBuilder,
    StoredContextPacketResult,
)
from smc.application.explain_context import ContextExplanationResult
from smc.application.persist_stored_context_packet import (
    PersistStoredContextPacketRequest,
    StoredContextPacketPersistenceCoordinator,
)
from smc.application.ports.stored_context_packet_persistence import (
    StoredContextPacketPersistencePort,
)


class BuildAndPersistStoredContextPacketRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    session_id: str = Field(strict=True)
    explanation_result: ContextExplanationResult


class DeterministicStoredContextPacketUseCase:
    """Compose the accepted packet builder and write-only persistence boundary."""

    def __init__(self, persistence: StoredContextPacketPersistencePort) -> None:
        self._builder = DeterministicStoredContextPacketBuilder()
        self._persistence = StoredContextPacketPersistenceCoordinator(persistence)

    def run(
        self,
        request: BuildAndPersistStoredContextPacketRequest,
    ) -> StoredContextPacketResult:
        packet_result = self._builder.build(
            BuildStoredContextPacketRequest(
                explanation_result=request.explanation_result,
            )
        )
        return self._persistence.persist(
            PersistStoredContextPacketRequest(
                session_id=request.session_id,
                packet_result=packet_result,
            )
        )
