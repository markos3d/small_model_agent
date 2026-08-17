import json
from pathlib import Path

from smc.domain.user_prompt_only_execution_attempt_set import UserPromptOnlyTaskExecutionAttempt
from smc.domain.user_prompt_only_invocation_result import UserPromptOnlyInvocationSuccess
from smc.domain.user_prompt_only_runtime_observation import (
    CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_V1,
    AvailableElapsedTimeEvidence,
    AvailableRuntimeVersionEvidence,
    AvailableTerminationEvidence,
    AvailableTokenCountEvidence,
    ElapsedTimeClockSemantics,
    ElapsedTimeUnit,
    EvidenceAvailability,
    FinishReason,
    OpenAiCompatibleApiProtocol,
    OpenAiCompatibleRuntimeEvidence,
    ReportedRuntimeIdentity,
    TokenCountSource,
    TokenizerIdentityEvidence,
    UserPromptOnlyRuntimeObservation,
)
from tests.unit.test_user_prompt_only_execution_attempt_set import _attempts, _binding

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
OBSERVATION_EXPECTED = EXPECTED_ROOT / "phase5-user-prompt-only-runtime-observation-v1.json"


def test_versioned_single_attempt_user_prompt_only_runtime_observation_contract() -> None:
    expected = json.loads(OBSERVATION_EXPECTED.read_text(encoding="utf-8"))
    suite, success, _ = _attempts()
    attempt = _binding(success)
    runtime_version = AvailableRuntimeVersionEvidence(
        availability=EvidenceAvailability.AVAILABLE,
        runtime_version="0.23.0",
        system_fingerprint="vllm-0.23.0-094eac01",
    )
    runtime = OpenAiCompatibleRuntimeEvidence(
        api_protocol=OpenAiCompatibleApiProtocol.OPENAI_COMPATIBLE,
        reported_runtime_identity=ReportedRuntimeIdentity.VLLM,
        version_evidence=runtime_version,
    )
    elapsed = AvailableElapsedTimeEvidence(
        availability=EvidenceAvailability.AVAILABLE,
        clock_semantics=ElapsedTimeClockSemantics.CALLER_OBSERVED_MONOTONIC,
        unit=ElapsedTimeUnit.MILLISECONDS,
        elapsed_time_ms=22_000,
    )
    tokens = AvailableTokenCountEvidence(
        availability=EvidenceAvailability.AVAILABLE,
        source=TokenCountSource.OPENAI_COMPATIBLE_API_USAGE,
        tokenizer_identity=TokenizerIdentityEvidence.UNAVAILABLE_FROM_API,
        prompt_token_count=18,
        generated_token_count=200,
        total_token_count=218,
    )
    termination = AvailableTerminationEvidence(
        availability=EvidenceAvailability.AVAILABLE,
        finish_reason=FinishReason.LENGTH,
        stop_reason=None,
    )

    observation = UserPromptOnlyRuntimeObservation(
        format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_V1,
        source_attempt=attempt,
        runtime_evidence=runtime,
        elapsed_time_evidence=elapsed,
        token_count_evidence=tokens,
        termination_evidence=termination,
    )

    invocation_result = observation.source_attempt.invocation_result
    assert isinstance(invocation_result, UserPromptOnlyInvocationSuccess)
    run_specification = invocation_result.source_run_specification
    projection = {
        "format_identity": observation.format_identity.model_dump(mode="json"),
        "task_id": observation.source_attempt.task_id,
        "outcome": invocation_result.outcome,
        "api_protocol": runtime.api_protocol,
        "reported_runtime_identity": runtime.reported_runtime_identity,
        "runtime_version": runtime_version.runtime_version,
        "system_fingerprint": runtime_version.system_fingerprint,
        "elapsed_time_clock_semantics": elapsed.clock_semantics,
        "elapsed_time_unit": elapsed.unit,
        "elapsed_time_ms": elapsed.elapsed_time_ms,
        "token_count_source": tokens.source,
        "tokenizer_identity": tokens.tokenizer_identity,
        "prompt_token_count": tokens.prompt_token_count,
        "generated_token_count": tokens.generated_token_count,
        "total_token_count": tokens.total_token_count,
        "finish_reason": termination.finish_reason,
        "stop_reason": termination.stop_reason,
        "model_checkpoint": run_specification.runner_configuration.model_checkpoint.model_dump(
            mode="json"
        ),
    }

    assert projection == expected
    assert observation.source_attempt is attempt
    assert observation.runtime_evidence is runtime
    assert observation.elapsed_time_evidence is elapsed
    assert observation.token_count_evidence is tokens
    assert observation.termination_evidence is termination
    assert run_specification.source_preparation.source_preparation.selected_task is suite.tasks[0]
    assert isinstance(observation.source_attempt, UserPromptOnlyTaskExecutionAttempt)
