"""Serialize one explicitly supplied benchmark suite as exact canonical JSON."""

from __future__ import annotations

from smc.domain.benchmark_suite import BenchmarkSuite
from smc.domain.benchmark_suite_json import (
    CANONICAL_BENCHMARK_SUITE_JSON_V1,
    BenchmarkSuiteJsonDocument,
    canonical_benchmark_suite_json_text,
)


class DeterministicBenchmarkSuiteJsonSerializer:
    """Produce one immutable in-memory JSON document without external behavior."""

    def serialize(self, suite: BenchmarkSuite) -> BenchmarkSuiteJsonDocument:
        return BenchmarkSuiteJsonDocument(
            source_suite=suite,
            serializer_identity=CANONICAL_BENCHMARK_SUITE_JSON_V1,
            media_type="application/json",
            encoding="utf-8",
            text=canonical_benchmark_suite_json_text(suite),
        )
