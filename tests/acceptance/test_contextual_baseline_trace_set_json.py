from pathlib import Path

from smc.application.build_contextual_baseline_trace_set import (
    DeterministicContextualBaselineTraceSetBuilder,
)
from smc.application.decode_contextual_baseline_trace_set_json import (
    DeterministicContextualTraceSetJsonDecoder,
)
from smc.application.serialize_contextual_baseline_trace_set_json import (
    DeterministicContextualTraceSetJsonSerializer,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_baseline_trace_set import ContextualBaselineTraceSet
from smc.domain.contextual_baseline_trace_set_json import ContextualTraceSetJsonDocument
from smc.domain.contextual_baseline_trace_set_json_decoding import (
    ContextualTraceSetJsonDecodingSuccess,
)
from tests.unit.test_contextual_baseline_trace_set import _observations


def test_contextual_observations_round_trip_as_typed_persisted_evidence(
    tmp_path: Path,
) -> None:
    built = DeterministicContextualBaselineTraceSetBuilder().build(
        "accepted-contextual-run", _observations(tmp_path)
    )
    assert isinstance(built, ContextualBaselineTraceSet)

    document = DeterministicContextualTraceSetJsonSerializer().serialize(built)
    assert isinstance(document, ContextualTraceSetJsonDocument)
    decoded = DeterministicContextualTraceSetJsonDecoder(
        BenchmarkBaselineIdentity.AGENTS_MD
    ).decode(document.text.encode())

    assert isinstance(decoded, ContextualTraceSetJsonDecodingSuccess)
    assert (
        decoded.evidence.source_suite
        is not built.source_observation_set.source_attempt_set.source_suite
    )
    assert (
        decoded.evidence.source_suite
        == built.source_observation_set.source_attempt_set.source_suite
    )
    assert decoded.document_bytes == document.text.encode()
