from collections.abc import Iterable

from smc.application.dto import KnowledgeListResult
from smc.application.ports.knowledge_source import KnowledgeSourcePort


class ListKnowledge:
    def __init__(self, source: KnowledgeSourcePort) -> None:
        self._source = source

    def execute(self) -> KnowledgeListResult:
        items = tuple(
            sorted(
                self._source.load(),
                key=lambda item: (item.id, item.source),
            )
        )
        return KnowledgeListResult(
            items=items,
            counts_by_kind=_counts(item.kind.value for item in items),
            counts_by_status=_counts(item.status.value for item in items),
        )


def _counts(values: Iterable[str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return dict(sorted(counts.items()))
