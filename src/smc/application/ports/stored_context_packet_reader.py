"""Read-only persistence seam for session-owned stored-context packets."""

from typing import Protocol

from smc.domain.stored_context_packet import StoredContextPacket


class StoredContextPacketReadPort(Protocol):
    """Load the canonical packet owned by one task session, when present."""

    def get(self, session_id: str) -> StoredContextPacket | None: ...
