import json
from pathlib import Path

from smc.application.serialize_user_prompt_only_trace_set_json import (
    DeterministicUserPromptOnlyTraceSetJsonSerializer,
)
from smc.domain.user_prompt_only_trace_set_json import UserPromptOnlyTraceSetJsonDocument
from tests.unit.test_user_prompt_only_trace_set import _trace_set

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
DOCUMENT_EXPECTED = EXPECTED_ROOT / "phase5-user-prompt-only-trace-set-json-v1.json"
SUITE_DOCUMENT = EXPECTED_ROOT / "phase5-benchmark-suite-json-v1.json"
SOURCE_PATH_PLACEHOLDER = "<absolute-benchmark-suite-json-path>"


def test_versioned_canonical_user_prompt_only_trace_set_json_document() -> None:
    expected = json.loads(DOCUMENT_EXPECTED.read_text(encoding="utf-8"))
    trace_set = _trace_set()

    result = DeterministicUserPromptOnlyTraceSetJsonSerializer().serialize(trace_set)

    assert isinstance(result, UserPromptOnlyTraceSetJsonDocument)
    document = json.loads(result.text)
    for entry in document["task_traces"]:
        assert entry["source_path"] == str(SUITE_DOCUMENT)
        entry["source_path"] = SOURCE_PATH_PLACEHOLDER

    projection = {
        "serializer_identity": result.serializer_identity.model_dump(mode="json"),
        "media_type": result.media_type,
        "encoding": result.encoding,
        "source_identity_preserved": result.source_trace_set is trace_set,
        "document": document,
    }

    assert projection == expected
