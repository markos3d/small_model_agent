from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from smc.application.decode_smc_context_baseline_plan import (
    DeterministicSmcContextBaselinePlanDecoder,
)
from smc.domain.context_patterns import ProjectStackVersion
from smc.domain.smc_context_baseline_plan import (
    CANONICAL_SMC_CONTEXT_BASELINE_PLAN_V1,
    SmcContextBaselinePlan,
    SmcContextBaselinePlanDecodingFailure,
    SmcContextBaselinePlanDecodingFailureReason,
    SmcContextBaselinePlanDecodingSuccess,
    SmcContextBaselinePlanEntry,
    canonical_smc_context_baseline_plan_json_text,
)


def _plan() -> SmcContextBaselinePlan:
    return SmcContextBaselinePlan(
        format_identity=CANONICAL_SMC_CONTEXT_BASELINE_PLAN_V1,
        suite_id="suite-1",
        tasks=(
            SmcContextBaselinePlanEntry(
                task_id="task-1",
                repository_version="a" * 40,
                task_intents=("add_filtering",),
                project_stack_versions=(ProjectStackVersion(stack="angular", version="21"),),
                known_feature_modules=("customer",),
                maximum_included_candidates=5,
                maximum_tokens=10_000,
                model_output_reserve_tokens=3_000,
            ),
        ),
    )


def test_canonical_plan_round_trips_exact_bytes() -> None:
    plan = _plan()
    document = canonical_smc_context_baseline_plan_json_text(plan).encode()

    result = DeterministicSmcContextBaselinePlanDecoder().decode(document)

    assert isinstance(result, SmcContextBaselinePlanDecodingSuccess)
    assert result.document_bytes is document
    assert result.plan == plan


@pytest.mark.parametrize(
    ("document", "reason"),
    (
        (b"\xef\xbb\xbf{}\n", SmcContextBaselinePlanDecodingFailureReason.UTF8_BOM_NOT_ALLOWED),
        (b"\xff", SmcContextBaselinePlanDecodingFailureReason.MALFORMED_UTF8),
        (b"{", SmcContextBaselinePlanDecodingFailureReason.MALFORMED_JSON),
        (
            b'{"format_identity":{},"format_identity":{}}\n',
            SmcContextBaselinePlanDecodingFailureReason.DUPLICATE_JSON_OBJECT_KEY,
        ),
        (b"{}\n", SmcContextBaselinePlanDecodingFailureReason.SCHEMA_VALIDATION_FAILED),
    ),
)
def test_decoder_fails_closed(
    document: bytes, reason: SmcContextBaselinePlanDecodingFailureReason
) -> None:
    result = DeterministicSmcContextBaselinePlanDecoder().decode(document)

    assert isinstance(result, SmcContextBaselinePlanDecodingFailure)
    assert result.reason is reason


def test_decoder_rejects_semantically_valid_noncanonical_json() -> None:
    document = json.dumps(_plan().model_dump(mode="json"), indent=2).encode()

    result = DeterministicSmcContextBaselinePlanDecoder().decode(document)

    assert isinstance(result, SmcContextBaselinePlanDecodingFailure)
    assert result.reason is SmcContextBaselinePlanDecodingFailureReason.NONCANONICAL_DOCUMENT


def test_plan_requires_canonical_order_unique_values_and_valid_reserve() -> None:
    base = _plan().tasks[0].model_dump()
    base["task_intents"] = ("z", "a")
    with pytest.raises(ValidationError):
        SmcContextBaselinePlanEntry.model_validate(base)

    base = _plan().tasks[0].model_dump()
    base["known_feature_modules"] = ("customer", "customer")
    with pytest.raises(ValidationError):
        SmcContextBaselinePlanEntry.model_validate(base)

    base = _plan().tasks[0].model_dump()
    base["model_output_reserve_tokens"] = base["maximum_tokens"]
    with pytest.raises(ValidationError):
        SmcContextBaselinePlanEntry.model_validate(base)
