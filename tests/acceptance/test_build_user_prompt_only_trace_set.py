import json
from pathlib import Path

from smc.application.build_user_prompt_only_trace_set import (
    DeterministicUserPromptOnlyTraceSetBuilder,
)
from smc.domain.user_prompt_only_trace_construction import UserPromptOnlyTraceConstructionFailure
from smc.domain.user_prompt_only_trace_set import UserPromptOnlyTraceSet
from tests.unit.test_user_prompt_only_trace_set import _observation_set

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
SET_EXPECTED = EXPECTED_ROOT / "phase5-user-prompt-only-trace-set-construction-v1.json"


def test_versioned_user_prompt_only_trace_set_construction_contract() -> None:
    expected = json.loads(SET_EXPECTED.read_text(encoding="utf-8"))
    observation_set = _observation_set()
    builder = DeterministicUserPromptOnlyTraceSetBuilder()

    trace_set = builder.build("suite-run-001", observation_set)
    failure = builder.build(" invalid", observation_set)
    assert isinstance(trace_set, UserPromptOnlyTraceSet)
    assert isinstance(failure, UserPromptOnlyTraceConstructionFailure)

    projection = {
        "trace_set_format_identity": trace_set.format_identity.model_dump(mode="json"),
        "run_id": trace_set.run_id,
        "task_ids": [trace.task_id for trace in trace_set.traces],
        "trace_keys": [list(trace.trace_key) for trace in trace_set.traces],
        "attempt_outcomes": [
            trace.source_attempt.invocation_result.outcome.value for trace in trace_set.traces
        ],
        "identity_preserved": trace_set.source_observation_set is observation_set
        and all(
            trace.source_observation is observation
            and trace.source_attempt is observation.source_attempt
            for observation, trace in zip(
                observation_set.observations, trace_set.traces, strict=True
            )
        ),
        "failure_format_identity": failure.format_identity.model_dump(mode="json"),
        "failure_outcome": failure.outcome.value,
        "failure_reason": failure.reason.value,
    }

    assert projection == expected
