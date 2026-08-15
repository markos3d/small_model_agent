from pathlib import Path

from smc.adapters.filesystem.benchmark_suite_json_loader import (
    ExplicitPathBenchmarkSuiteJsonLoader,
)
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingSuccess
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
DOCUMENT_EXPECTED = EXPECTED_ROOT / "phase5-benchmark-suite-json-v1.json"


def test_load_versioned_canonical_benchmark_suite_json_document_without_changing_bytes() -> None:
    before = DOCUMENT_EXPECTED.read_bytes()

    result = ExplicitPathBenchmarkSuiteJsonLoader().load(DOCUMENT_EXPECTED)

    assert isinstance(result, BenchmarkSuiteJsonLoadSuccess)
    assert result.source_path is DOCUMENT_EXPECTED
    assert isinstance(result.decoding_result, BenchmarkSuiteJsonDecodingSuccess)
    assert result.document_bytes == before
    assert result.decoding_result.document_bytes is result.document_bytes
    assert result.decoding_result.suite.suite_id == "phase5-core"
    assert DOCUMENT_EXPECTED.read_bytes() == before
