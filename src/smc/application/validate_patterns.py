from collections.abc import Iterable

from smc.application.dto import PatternValidationResult
from smc.application.ports.pattern_source import PatternSourcePort


class ValidatePatterns:
    def __init__(self, source: PatternSourcePort) -> None:
        self._source = source

    def execute(self) -> PatternValidationResult:
        patterns = self._source.load()
        return PatternValidationResult(
            patterns=patterns,
            counts_by_status=_counts(pattern.status.value for pattern in patterns),
        )


def _counts(values: Iterable[str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return dict(sorted(counts.items()))
