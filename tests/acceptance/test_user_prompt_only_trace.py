import json
from pathlib import Path

from smc.domain.user_prompt_only_trace import (
    CANONICAL_USER_PROMPT_ONLY_TRACE_V1,
    UserPromptOnlyTrace,
)
from tests.unit.test_user_prompt_only_runtime_observation_set import _attempt_set, _observation

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
TRACE_EXPECTED = EXPECTED_ROOT / "phase5-user-prompt-only-trace-v1.json"


def test_versioned_single_task_user_prompt_only_trace_contract() -> None:
    expected = json.loads(TRACE_EXPECTED.read_text(encoding="utf-8"))
    attempt = _attempt_set().task_attempts[0]
    observation = _observation(attempt)

    trace = UserPromptOnlyTrace(
        format_identity=CANONICAL_USER_PROMPT_ONLY_TRACE_V1,
        run_id="suite-run-001",
        source_attempt=attempt,
        source_observation=observation,
    )
    run_specification = attempt.invocation_result.source_run_specification
    task_preparation = run_specification.source_preparation.source_preparation
    decoding_result = task_preparation.source_load_result.decoding_result

    projection = {
        "format_identity": trace.format_identity.model_dump(mode="json"),
        "run_id": trace.run_id,
        "task_id": trace.task_id,
        "trace_key": list(trace.trace_key),
        "suite_id": decoding_result.suite.suite_id,
        "baseline": task_preparation.baseline_identity.value,
        "repository_revision": task_preparation.selected_task.repository_version,
        "attempt_outcome": attempt.invocation_result.outcome.value,
        "observation_format_identity": observation.format_identity.model_dump(mode="json"),
        "identity_preserved": observation.source_attempt is attempt,
    }

    assert projection == expected
