from pathlib import Path

from smc.application.decode_benchmark_suite_json import (
    DeterministicBenchmarkSuiteJsonDecoder,
)
from smc.domain.benchmark_suite import BenchmarkSuite
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingSuccess

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
DOCUMENT_EXPECTED = EXPECTED_ROOT / "phase5-benchmark-suite-json-v1.json"


def test_decode_versioned_canonical_benchmark_suite_json_document_bytes() -> None:
    document_bytes = DOCUMENT_EXPECTED.read_bytes()

    result = DeterministicBenchmarkSuiteJsonDecoder().decode(document_bytes)

    assert isinstance(result, BenchmarkSuiteJsonDecodingSuccess)
    assert result.document_bytes is document_bytes
    assert isinstance(result.suite, BenchmarkSuite)
    assert result.suite.suite_id == "phase5-core"
    assert tuple(task.task_id for task in result.suite.tasks) == (
        "customer-filtering",
        "invoice-query",
    )
