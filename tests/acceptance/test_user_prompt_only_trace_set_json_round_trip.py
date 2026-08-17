from smc.application.decode_user_prompt_only_trace_set_json import (
    DeterministicUserPromptOnlyTraceSetJsonDecoder,
)
from smc.application.serialize_user_prompt_only_trace_set_json import (
    DeterministicUserPromptOnlyTraceSetJsonSerializer,
)
from smc.domain.user_prompt_only_trace_set import validate_canonical_user_prompt_only_trace_set
from smc.domain.user_prompt_only_trace_set_json import UserPromptOnlyTraceSetJsonDocument
from smc.domain.user_prompt_only_trace_set_json_decoding import (
    UserPromptOnlyTraceSetJsonDecodingSuccess,
)
from tests.unit.test_user_prompt_only_trace_set import _trace_set


def test_serialize_then_decode_yields_an_equal_canonical_trace_set() -> None:
    trace_set = _trace_set()

    document = DeterministicUserPromptOnlyTraceSetJsonSerializer().serialize(trace_set)
    assert isinstance(document, UserPromptOnlyTraceSetJsonDocument)
    decoded = DeterministicUserPromptOnlyTraceSetJsonDecoder().decode(
        document.text.encode(document.encoding)
    )

    assert isinstance(decoded, UserPromptOnlyTraceSetJsonDecodingSuccess)
    assert decoded.trace_set == trace_set
    validate_canonical_user_prompt_only_trace_set(decoded.trace_set)


def test_decode_then_serialize_reproduces_the_exact_canonical_bytes() -> None:
    original = DeterministicUserPromptOnlyTraceSetJsonSerializer().serialize(_trace_set())
    assert isinstance(original, UserPromptOnlyTraceSetJsonDocument)
    document_bytes = original.text.encode(original.encoding)

    decoded = DeterministicUserPromptOnlyTraceSetJsonDecoder().decode(document_bytes)
    assert isinstance(decoded, UserPromptOnlyTraceSetJsonDecodingSuccess)
    reserialized = DeterministicUserPromptOnlyTraceSetJsonSerializer().serialize(decoded.trace_set)

    assert isinstance(reserialized, UserPromptOnlyTraceSetJsonDocument)
    assert reserialized.text.encode(reserialized.encoding) == document_bytes
