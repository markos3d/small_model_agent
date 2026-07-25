from collections.abc import Iterable

from smc.application.dto import PatternListResult
from smc.application.ports.pattern_source import PatternSourcePort


class ListPatterns:
    def __init__(self, source: PatternSourcePort) -> None:
        self._source = source

    def execute(self) -> PatternListResult:
        patterns = tuple(
            sorted(
                self._source.load(),
                key=lambda pattern: (pattern.id, pattern.metadata_path),
            )
        )
        return PatternListResult(
            patterns=patterns,
            counts_by_status=_counts(pattern.status.value for pattern in patterns),
        )


def _counts(values: Iterable[str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return dict(sorted(counts.items()))
