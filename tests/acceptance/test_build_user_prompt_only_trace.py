import json
from pathlib import Path

from smc.application.build_user_prompt_only_trace import DeterministicUserPromptOnlyTraceBuilder
from smc.domain.user_prompt_only_trace import UserPromptOnlyTrace
from smc.domain.user_prompt_only_trace_construction import UserPromptOnlyTraceConstructionFailure
from tests.unit.test_user_prompt_only_runtime_observation_set import _attempt_set, _observation

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
CONSTRUCTION_EXPECTED = EXPECTED_ROOT / "phase5-user-prompt-only-trace-construction-v1.json"


def test_versioned_user_prompt_only_trace_construction_contract() -> None:
    expected = json.loads(CONSTRUCTION_EXPECTED.read_text(encoding="utf-8"))
    attempt = _attempt_set().task_attempts[0]
    observation = _observation(attempt)
    builder = DeterministicUserPromptOnlyTraceBuilder()

    trace = builder.build("suite-run-001", attempt, observation)
    failure = builder.build(" invalid", attempt, observation)
    assert isinstance(trace, UserPromptOnlyTrace)
    assert isinstance(failure, UserPromptOnlyTraceConstructionFailure)

    projection = {
        "trace_format_identity": trace.format_identity.model_dump(mode="json"),
        "run_id": trace.run_id,
        "task_id": trace.task_id,
        "trace_key": list(trace.trace_key),
        "attempt_outcome": trace.source_attempt.invocation_result.outcome.value,
        "identity_preserved": (
            trace.source_attempt is attempt and trace.source_observation is observation
        ),
        "failure_format_identity": failure.format_identity.model_dump(mode="json"),
        "failure_outcome": failure.outcome.value,
        "failure_reason": failure.reason.value,
    }

    assert projection == expected
