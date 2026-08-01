"""Coordinate successful stored-context packet persistence."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from smc.application.build_stored_context_packet import StoredContextPacketResult
from smc.application.ports.stored_context_packet_persistence import (
    StoredContextPacketPersistencePort,
)
from smc.domain.stored_context_packet import StoredContextPacket


class PersistStoredContextPacketRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    session_id: str = Field(strict=True)
    packet_result: StoredContextPacketResult


class StoredContextPacketPersistenceCoordinator:
    """Persist only successful packet builds under their owning session id."""

    def __init__(self, persistence: StoredContextPacketPersistencePort) -> None:
        self._persistence = persistence

    def persist(self, request: PersistStoredContextPacketRequest) -> StoredContextPacketResult:
        result = request.packet_result
        if not isinstance(result, StoredContextPacket):
            return result

        self._persistence.replace(request.session_id, result)
        return result
