from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest
from pydantic import ValidationError

from smc.adapters.filesystem.benchmark_suite_json_loader import (
    ExplicitPathBenchmarkSuiteJsonLoader,
)
from smc.application.build_and_store_user_prompt_only_trace_set import (
    UserPromptOnlyTraceSetBuildAndStoreCoordinator,
)
from smc.application.build_user_prompt_only_trace_set import (
    DeterministicUserPromptOnlyTraceSetBuilder,
)
from smc.application.execute_user_prompt_only_suite import (
    UserPromptOnlySuiteExecutionCoordinator,
)
from smc.application.ports.user_prompt_only_runner import UserPromptOnlyRunnerResponse
from smc.application.store_user_prompt_only_trace_set import (
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingFailure
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.user_prompt_only_invocation_result import (
    UserPromptOnlyInvocationFailure,
    UserPromptOnlyInvocationFailureReason,
    UserPromptOnlyInvocationSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    DeterministicGenerationConfiguration,
    DeterministicGenerationStrategy,
    ModelCheckpointIdentity,
    UserPromptOnlyExecutableRunnerConfiguration,
    UserPromptOnlyRunSpecificationFailure,
    UserPromptOnlyRunSpecificationFailureReason,
    UserPromptOnlyRunSpecificationSuccess,
)
from smc.domain.user_prompt_only_runtime_observation import (
    AvailableElapsedTimeEvidence,
    AvailableTerminationEvidence,
    AvailableTokenCountEvidence,
    ElapsedTimeClockSemantics,
    ElapsedTimeUnavailableReason,
    ElapsedTimeUnit,
    EvidenceAvailability,
    FinishReason,
    OpenAiCompatibleApiProtocol,
    OpenAiCompatibleRuntimeEvidence,
    ReportedRuntimeIdentity,
    RuntimeVersionUnavailableReason,
    TerminationUnavailableReason,
    TokenCountSource,
    TokenCountsUnavailableReason,
    TokenizerIdentityEvidence,
    UnavailableElapsedTimeEvidence,
    UnavailableRuntimeVersionEvidence,
    UnavailableTerminationEvidence,
    UnavailableTokenCountEvidence,
)
from smc.domain.user_prompt_only_suite_execution import (
    CANONICAL_USER_PROMPT_ONLY_SUITE_EXECUTION_V1,
    UserPromptOnlySuiteExecutionFailure,
    UserPromptOnlySuiteExecutionFailureReason,
    UserPromptOnlySuiteExecutionFormatIdentity,
    UserPromptOnlySuiteExecutionOutcome,
)
from smc.domain.user_prompt_only_trace_construction import (
    UserPromptOnlyTraceConstructionFailure,
    UserPromptOnlyTraceConstructionFailureReason,
)
from smc.domain.user_prompt_only_trace_storage import (
    UserPromptOnlyTraceSetStored,
    UserPromptOnlyTraceStorageFailure,
    UserPromptOnlyTraceStorageFailureReason,
)
from tests.unit.test_build_and_store_user_prompt_only_trace_set import (
    _RecordingTraceSetStorageFake,
)
from tests.unit.test_prepare_user_prompt_only_run_specification import (
    EXPECTED_DOCUMENT,
    _load,
)


@dataclass(frozen=True)
class _Evidence:
    runtime_evidence: OpenAiCompatibleRuntimeEvidence
    elapsed_time_evidence: AvailableElapsedTimeEvidence | UnavailableElapsedTimeEvidence
    token_count_evidence: AvailableTokenCountEvidence | UnavailableTokenCountEvidence
    termination_evidence: AvailableTerminationEvidence | UnavailableTerminationEvidence


def _runtime_evidence(
    reason: RuntimeVersionUnavailableReason,
) -> OpenAiCompatibleRuntimeEvidence:
    return OpenAiCompatibleRuntimeEvidence(
        api_protocol=OpenAiCompatibleApiProtocol.OPENAI_COMPATIBLE,
        reported_runtime_identity=ReportedRuntimeIdentity.VLLM,
        version_evidence=UnavailableRuntimeVersionEvidence(
            availability=EvidenceAvailability.UNAVAILABLE,
            reason=reason,
        ),
    )


def _available_evidence() -> _Evidence:
    return _Evidence(
        runtime_evidence=_runtime_evidence(RuntimeVersionUnavailableReason.UNAVAILABLE_FROM_API),
        elapsed_time_evidence=AvailableElapsedTimeEvidence(
            availability=EvidenceAvailability.AVAILABLE,
            clock_semantics=ElapsedTimeClockSemantics.CALLER_OBSERVED_MONOTONIC,
            unit=ElapsedTimeUnit.MILLISECONDS,
            elapsed_time_ms=5,
        ),
        token_count_evidence=AvailableTokenCountEvidence(
            availability=EvidenceAvailability.AVAILABLE,
            source=TokenCountSource.OPENAI_COMPATIBLE_API_USAGE,
            tokenizer_identity=TokenizerIdentityEvidence.UNAVAILABLE_FROM_API,
            prompt_token_count=42,
            generated_token_count=7,
            total_token_count=49,
        ),
        termination_evidence=AvailableTerminationEvidence(
            availability=EvidenceAvailability.AVAILABLE,
            finish_reason=FinishReason.STOP,
            stop_reason=None,
        ),
    )


def _failed_attempt_evidence() -> _Evidence:
    return _Evidence(
        runtime_evidence=_runtime_evidence(
            RuntimeVersionUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT
        ),
        elapsed_time_evidence=UnavailableElapsedTimeEvidence(
            availability=EvidenceAvailability.UNAVAILABLE,
            reason=ElapsedTimeUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT,
        ),
        token_count_evidence=UnavailableTokenCountEvidence(
            availability=EvidenceAvailability.UNAVAILABLE,
            tokenizer_identity=TokenizerIdentityEvidence.UNAVAILABLE_FROM_API,
            reason=TokenCountsUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT,
        ),
        termination_evidence=UnavailableTerminationEvidence(
            availability=EvidenceAvailability.UNAVAILABLE,
            reason=TerminationUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT,
        ),
    )


class _ScriptedEvidenceTakingRunner:
    """Deterministic evidence-taking runner double with per-invocation scripts."""

    def __init__(
        self,
        script: tuple[str | None, ...],
        *,
        take_raises: bool = False,
        force_failed_attempt_evidence: bool = False,
    ) -> None:
        self._script = script
        self._invocations = 0
        self._take_raises = take_raises
        self._force_failed_attempt_evidence = force_failed_attempt_evidence
        self._evidence: _Evidence | None = None
        self.calls: list[str] = []
        self.supplied_evidence: list[_Evidence] = []

    def invoke(
        self,
        run_specification: UserPromptOnlyRunSpecificationSuccess,
    ) -> UserPromptOnlyRunnerResponse:
        self.calls.append("invoke")
        output_text = self._script[self._invocations]
        self._invocations += 1
        if output_text is None:
            self._evidence = _failed_attempt_evidence()
            raise RuntimeError("host secret transport failure")
        self._evidence = (
            _failed_attempt_evidence()
            if self._force_failed_attempt_evidence
            else _available_evidence()
        )
        return UserPromptOnlyRunnerResponse(
            source_run_specification=run_specification,
            output_text=output_text,
        )

    def take_invocation_evidence(self) -> _Evidence:
        self.calls.append("take")
        if self._take_raises or self._evidence is None:
            raise ValueError("no runner invocation evidence is available to take")
        evidence = self._evidence
        self._evidence = None
        self.supplied_evidence.append(evidence)
        return evidence


def _coordinator(
    runner: _ScriptedEvidenceTakingRunner,
    storage: _RecordingTraceSetStorageFake,
) -> UserPromptOnlySuiteExecutionCoordinator:
    return UserPromptOnlySuiteExecutionCoordinator(
        runner,
        UserPromptOnlyTraceSetBuildAndStoreCoordinator(
            DeterministicUserPromptOnlyTraceSetBuilder(),
            UserPromptOnlyTraceSetStorageCoordinator(storage),
        ),
    )


def test_executes_every_task_sequentially_and_stores_the_complete_trace_set() -> None:
    runner = _ScriptedEvidenceTakingRunner(("First answer.\n", "Second answer.\n"))
    storage = _RecordingTraceSetStorageFake()
    coordinator = _coordinator(runner, storage)

    result = coordinator.execute(
        "suite-run-001",
        _load(),
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )

    assert isinstance(result, UserPromptOnlyTraceSetStored)
    trace_set = result.source_trace_set
    assert trace_set.run_id == "suite-run-001"
    assert tuple(trace.task_id for trace in trace_set.traces) == (
        "customer-filtering",
        "invoice-query",
    )
    assert runner.calls == ["invoke", "take", "invoke", "take"]
    assert storage.values["suite-run-001"] is trace_set
    observations = trace_set.source_observation_set.observations
    for observation, evidence in zip(observations, runner.supplied_evidence, strict=True):
        assert observation.runtime_evidence is evidence.runtime_evidence
        assert observation.elapsed_time_evidence is evidence.elapsed_time_evidence
        assert observation.token_count_evidence is evidence.token_count_evidence
        assert observation.termination_evidence is evidence.termination_evidence
    for attempt, output_text in zip(
        trace_set.source_observation_set.source_attempt_set.task_attempts,
        ("First answer.\n", "Second answer.\n"),
        strict=True,
    ):
        invocation_result = attempt.invocation_result
        assert isinstance(invocation_result, UserPromptOnlyInvocationSuccess)
        assert invocation_result.output_text == output_text


def test_invalid_run_id_is_refused_before_any_invocation() -> None:
    runner = _ScriptedEvidenceTakingRunner(("Answer.\n", "Answer.\n"))
    storage = _RecordingTraceSetStorageFake()
    coordinator = _coordinator(runner, storage)

    result = coordinator.execute(
        " invalid",
        _load(),
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )

    assert isinstance(result, UserPromptOnlyTraceConstructionFailure)
    assert result.reason is UserPromptOnlyTraceConstructionFailureReason.INVALID_RUN_ID
    assert runner.calls == []
    assert storage.create_calls == 0


def test_decoding_failure_passes_through_unchanged_without_invocation(tmp_path: Path) -> None:
    noncanonical_path = tmp_path / "suite.json"
    noncanonical_path.write_bytes(EXPECTED_DOCUMENT.read_bytes().removesuffix(b"\n"))
    load_result = ExplicitPathBenchmarkSuiteJsonLoader().load(noncanonical_path)
    assert isinstance(load_result, BenchmarkSuiteJsonLoadSuccess)
    assert isinstance(load_result.decoding_result, BenchmarkSuiteJsonDecodingFailure)
    runner = _ScriptedEvidenceTakingRunner(())
    storage = _RecordingTraceSetStorageFake()
    coordinator = _coordinator(runner, storage)

    result = coordinator.execute(
        "suite-run-001",
        load_result,
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )

    assert result is load_result.decoding_result
    assert runner.calls == []
    assert storage.create_calls == 0


def test_unsupported_configuration_stops_the_suite_before_any_invocation() -> None:
    runner = _ScriptedEvidenceTakingRunner(("Answer.\n", "Answer.\n"))
    storage = _RecordingTraceSetStorageFake()
    coordinator = _coordinator(runner, storage)
    unsupported = UserPromptOnlyExecutableRunnerConfiguration(
        model_checkpoint=ModelCheckpointIdentity(
            repository_id="unsloth/Qwen3.8-27B-NVFP4",
            revision="0" * 40,
        ),
        generation=DeterministicGenerationConfiguration(
            strategy=DeterministicGenerationStrategy.GREEDY,
            max_new_tokens=32_768,
            enable_thinking=True,
        ),
    )

    result = coordinator.execute("suite-run-001", _load(), unsupported)

    assert isinstance(result, UserPromptOnlyRunSpecificationFailure)
    assert result.reason is UserPromptOnlyRunSpecificationFailureReason.UNSUPPORTED_CONFIGURATION
    assert result.runner_configuration is unsupported
    assert runner.calls == []
    assert storage.create_calls == 0


def test_sanitized_invocation_failure_is_a_valid_attempt_and_the_suite_continues() -> None:
    runner = _ScriptedEvidenceTakingRunner((None, "Second answer.\n"))
    storage = _RecordingTraceSetStorageFake()
    coordinator = _coordinator(runner, storage)

    result = coordinator.execute(
        "suite-run-001",
        _load(),
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )

    assert isinstance(result, UserPromptOnlyTraceSetStored)
    assert runner.calls == ["invoke", "take", "invoke", "take"]
    first_attempt, second_attempt = (
        result.source_trace_set.source_observation_set.source_attempt_set.task_attempts
    )
    first_result = first_attempt.invocation_result
    assert isinstance(first_result, UserPromptOnlyInvocationFailure)
    assert first_result.reason is UserPromptOnlyInvocationFailureReason.RUNNER_EXCEPTION
    assert isinstance(second_attempt.invocation_result, UserPromptOnlyInvocationSuccess)
    assert "host secret" not in result.source_trace_set.model_dump_json()


def test_missing_invocation_evidence_fails_closed_without_storage() -> None:
    runner = _ScriptedEvidenceTakingRunner(("Answer.\n", "Answer.\n"), take_raises=True)
    storage = _RecordingTraceSetStorageFake()
    coordinator = _coordinator(runner, storage)

    result = coordinator.execute(
        "suite-run-001",
        _load(),
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )

    assert isinstance(result, UserPromptOnlySuiteExecutionFailure)
    assert result.format_identity is CANONICAL_USER_PROMPT_ONLY_SUITE_EXECUTION_V1
    assert result.outcome is UserPromptOnlySuiteExecutionOutcome.FAILED
    assert result.reason is UserPromptOnlySuiteExecutionFailureReason.MISSING_INVOCATION_EVIDENCE
    assert result.task_id == "customer-filtering"
    assert runner.calls == ["invoke", "take"]
    assert storage.create_calls == 0


def test_incompatible_invocation_evidence_fails_closed_without_storage() -> None:
    runner = _ScriptedEvidenceTakingRunner(
        ("Answer.\n", "Answer.\n"),
        force_failed_attempt_evidence=True,
    )
    storage = _RecordingTraceSetStorageFake()
    coordinator = _coordinator(runner, storage)

    result = coordinator.execute(
        "suite-run-001",
        _load(),
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )

    incompatible = UserPromptOnlySuiteExecutionFailureReason.INCOMPATIBLE_INVOCATION_EVIDENCE
    assert isinstance(result, UserPromptOnlySuiteExecutionFailure)
    assert result.reason is incompatible
    assert result.task_id == "customer-filtering"
    assert runner.calls == ["invoke", "take"]
    assert storage.create_calls == 0


def test_storage_conflict_result_passes_through_unchanged() -> None:
    storage = _RecordingTraceSetStorageFake()
    first = _coordinator(
        _ScriptedEvidenceTakingRunner(("First answer.\n", "Second answer.\n")),
        storage,
    ).execute(
        "suite-run-001",
        _load(),
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )
    assert isinstance(first, UserPromptOnlyTraceSetStored)

    conflict = _coordinator(
        _ScriptedEvidenceTakingRunner(("Different answer.\n", "Different answer.\n")),
        storage,
    ).execute(
        "suite-run-001",
        _load(),
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )

    assert isinstance(conflict, UserPromptOnlyTraceStorageFailure)
    assert conflict.reason is UserPromptOnlyTraceStorageFailureReason.ALREADY_EXISTS
    assert storage.values["suite-run-001"] is first.source_trace_set


def test_suite_execution_failure_contract_is_closed_and_immutable() -> None:
    failure = UserPromptOnlySuiteExecutionFailure(
        format_identity=CANONICAL_USER_PROMPT_ONLY_SUITE_EXECUTION_V1,
        outcome=UserPromptOnlySuiteExecutionOutcome.FAILED,
        reason=UserPromptOnlySuiteExecutionFailureReason.MISSING_INVOCATION_EVIDENCE,
        task_id="customer-filtering",
    )
    assert failure.model_dump().keys() == {"format_identity", "outcome", "reason", "task_id"}

    with pytest.raises(ValidationError):
        failure.task_id = "other-task"
    with pytest.raises(ValidationError, match="supported format identity"):
        UserPromptOnlySuiteExecutionFailure(
            format_identity=UserPromptOnlySuiteExecutionFormatIdentity(
                name="canonical_user_prompt_only_suite_execution",
                version=2,
            ),
            outcome=UserPromptOnlySuiteExecutionOutcome.FAILED,
            reason=UserPromptOnlySuiteExecutionFailureReason.MISSING_INVOCATION_EVIDENCE,
            task_id="customer-filtering",
        )
    with pytest.raises(ValidationError):
        UserPromptOnlySuiteExecutionFailure(
            format_identity=CANONICAL_USER_PROMPT_ONLY_SUITE_EXECUTION_V1,
            outcome=UserPromptOnlySuiteExecutionOutcome.FAILED,
            reason="unclosed_reason",  # type: ignore[arg-type]
            task_id="customer-filtering",
        )
    with pytest.raises(ValidationError):
        UserPromptOnlySuiteExecutionFailure(
            format_identity=CANONICAL_USER_PROMPT_ONLY_SUITE_EXECUTION_V1,
            outcome=UserPromptOnlySuiteExecutionOutcome.FAILED,
            reason=UserPromptOnlySuiteExecutionFailureReason.MISSING_INVOCATION_EVIDENCE,
            task_id=" invalid",
        )
