"""Write-only persistence boundary for session-owned stored-context packets."""

from typing import Protocol

from smc.domain.stored_context_packet import StoredContextPacket


class StoredContextPacketPersistencePort(Protocol):
    """Replace the canonical packet owned by one task session."""

    def replace(self, session_id: str, packet: StoredContextPacket) -> None: ...
