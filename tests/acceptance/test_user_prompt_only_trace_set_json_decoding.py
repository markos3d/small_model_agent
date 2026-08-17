import json
from pathlib import Path

from smc.application.decode_user_prompt_only_trace_set_json import (
    DeterministicUserPromptOnlyTraceSetJsonDecoder,
)
from smc.application.serialize_user_prompt_only_trace_set_json import (
    DeterministicUserPromptOnlyTraceSetJsonSerializer,
)
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingSuccess
from smc.domain.user_prompt_only_trace_set import validate_canonical_user_prompt_only_trace_set
from smc.domain.user_prompt_only_trace_set_json import UserPromptOnlyTraceSetJsonDocument
from smc.domain.user_prompt_only_trace_set_json_decoding import (
    UserPromptOnlyTraceSetJsonDecodingFailure,
    UserPromptOnlyTraceSetJsonDecodingSuccess,
)
from tests.unit.test_user_prompt_only_trace_set import _trace_set

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
DECODING_EXPECTED = EXPECTED_ROOT / "phase5-user-prompt-only-trace-set-json-decoding-v1.json"


def test_versioned_fail_closed_user_prompt_only_trace_set_json_decoding() -> None:
    expected = json.loads(DECODING_EXPECTED.read_text(encoding="utf-8"))
    trace_set = _trace_set()
    document = DeterministicUserPromptOnlyTraceSetJsonSerializer().serialize(trace_set)
    assert isinstance(document, UserPromptOnlyTraceSetJsonDocument)
    document_bytes = document.text.encode(document.encoding)
    decoder = DeterministicUserPromptOnlyTraceSetJsonDecoder()

    success = decoder.decode(document_bytes)
    assert isinstance(success, UserPromptOnlyTraceSetJsonDecodingSuccess)
    validate_canonical_user_prompt_only_trace_set(success.trace_set)
    noncanonical = decoder.decode(document_bytes + b"\n")
    assert isinstance(noncanonical, UserPromptOnlyTraceSetJsonDecodingFailure)

    decoded = success.trace_set
    suite = decoded.source_observation_set.source_attempt_set.source_suite
    identity_relinked = []
    for index, trace in enumerate(decoded.traces):
        run_specification = trace.source_attempt.invocation_result.source_run_specification
        task_preparation = run_specification.source_preparation.source_preparation
        decoding_result = task_preparation.source_load_result.decoding_result
        assert isinstance(decoding_result, BenchmarkSuiteJsonDecodingSuccess)
        identity_relinked.append(
            decoding_result.suite is suite
            and task_preparation.selected_task is suite.tasks[index]
            and trace.source_observation is decoded.source_observation_set.observations[index]
            and trace.source_attempt is trace.source_observation.source_attempt
        )

    projection = {
        "decoder_identity": success.decoder_identity.model_dump(mode="json"),
        "success_outcome": success.outcome.value,
        "run_id": decoded.run_id,
        "task_ids": [trace.task_id for trace in decoded.traces],
        "decoded_equals_source_trace_set": decoded == trace_set,
        "identity_relinked": identity_relinked,
        "document_bytes_preserved": success.document_bytes == document_bytes,
        "noncanonical_outcome": noncanonical.outcome.value,
        "noncanonical_reason": noncanonical.reason.value,
        "noncanonical_replacement_is_canonical": (
            noncanonical.evidence.canonical_document_bytes == document_bytes
        ),
    }

    assert projection == expected
