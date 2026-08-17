import json
from pathlib import Path

from tests.unit.test_user_prompt_only_trace_set import _trace_set

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
TRACE_SET_EXPECTED = EXPECTED_ROOT / "phase5-user-prompt-only-trace-set-v1.json"


def test_versioned_task_keyed_user_prompt_only_trace_set_contract() -> None:
    expected = json.loads(TRACE_SET_EXPECTED.read_text(encoding="utf-8"))
    trace_set = _trace_set()

    projection = {
        "format_identity": trace_set.format_identity.model_dump(mode="json"),
        "run_id": trace_set.run_id,
        "suite_id": trace_set.source_observation_set.source_attempt_set.source_suite.suite_id,
        "task_ids": [trace.task_id for trace in trace_set.traces],
        "trace_keys": [list(trace.trace_key) for trace in trace_set.traces],
        "attempt_outcomes": [
            trace.source_attempt.invocation_result.outcome.value for trace in trace_set.traces
        ],
        "identity_preserved": [
            trace.source_observation is observation
            and trace.source_attempt is observation.source_attempt
            for trace, observation in zip(
                trace_set.traces,
                trace_set.source_observation_set.observations,
                strict=True,
            )
        ],
    }

    assert projection == expected
