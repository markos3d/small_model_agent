import json
from pathlib import Path

from smc.application.serialize_benchmark_suite_json import (
    DeterministicBenchmarkSuiteJsonSerializer,
)
from smc.domain.benchmark_suite import BenchmarkSuite

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
SUITE_EXPECTED = EXPECTED_ROOT / "phase5-benchmark-suite-v1.json"
DOCUMENT_EXPECTED = EXPECTED_ROOT / "phase5-benchmark-suite-json-v1.json"


def test_versioned_canonical_benchmark_suite_json_document() -> None:
    suite_fixture = json.loads(SUITE_EXPECTED.read_text(encoding="utf-8"))
    suite = BenchmarkSuite.model_validate(suite_fixture["suite"])

    result = DeterministicBenchmarkSuiteJsonSerializer().serialize(suite)

    expected_bytes = DOCUMENT_EXPECTED.read_bytes()
    assert result.source_suite is suite
    assert result.text.encode(result.encoding) == expected_bytes
    assert json.loads(result.text) == suite.model_dump(mode="json")
