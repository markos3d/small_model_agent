from typing import Protocol

from smc.domain.knowledge import KnowledgeItem


class KnowledgeSourcePort(Protocol):
    def load(self) -> tuple[KnowledgeItem, ...]: ...
