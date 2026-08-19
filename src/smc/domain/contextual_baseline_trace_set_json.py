"""Canonical baseline-specific JSON evidence for contextual trace sets."""

from __future__ import annotations

import json
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, JsonValue, model_validator

from smc.domain.agents_md_baseline_input_preparation import (
    CANONICAL_AGENTS_MD_MAX_SIZE_BYTES,
    CANONICAL_AGENTS_MD_PATH,
    AgentsMdBaselineInputPreparationSuccess,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite import BenchmarkSuite
from smc.domain.benchmark_suite_json import canonical_benchmark_suite_json_text
from smc.domain.context_json_accounting import (
    CANONICAL_CONTEXT_JSON_ACCOUNTING_V1,
    ContextJsonAccountingIdentity,
    ContextJsonBudgetOutcomeCode,
    ContextJsonTokenEstimatorIdentity,
)
from smc.domain.contextual_baseline_invocation_result import (
    ContextualBaselineInvocationFailure,
    ContextualBaselineInvocationFailureReason,
    ContextualBaselineInvocationOutcome,
    ContextualBaselineInvocationSuccess,
)
from smc.domain.contextual_baseline_run_specification import (
    ContextualBaselineInputPreparationSuccess,
)
from smc.domain.contextual_baseline_trace import ContextualBaselineTrace
from smc.domain.contextual_baseline_trace_set import (
    ContextualBaselineTraceSet,
    validate_canonical_contextual_baseline_trace_set,
)
from smc.domain.manual_file_selection import (
    MANUAL_SELECTED_FILES_MAX_TOTAL_SIZE_BYTES,
    ManualFilesBaselineInputPreparationSuccess,
    ManualFileSelectionEntry,
    ManualFileSelectionManifest,
    ManualFileSelectionManifestDecodingSuccess,
)
from smc.domain.scan import RepositoryScanSnapshot
from smc.domain.smc_context_baseline_input_preparation import (
    SmcContextBaselineInputPreparationSuccess,
)
from smc.domain.smc_context_baseline_plan import (
    SmcContextBaselinePlan,
    SmcContextBaselinePlanDecodingSuccess,
    SmcContextBaselinePlanEntry,
)
from smc.domain.user_prompt_only_runtime_observation import (
    AvailableElapsedTimeEvidence,
    AvailableRuntimeVersionEvidence,
    AvailableTerminationEvidence,
    AvailableTokenCountEvidence,
    OpenAiCompatibleApiProtocol,
    ReportedRuntimeIdentity,
    UnavailableElapsedTimeEvidence,
    UnavailableRuntimeVersionEvidence,
    UnavailableTerminationEvidence,
    UnavailableTokenCountEvidence,
)


class ContextualTraceSetJsonIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_AGENTS_MD_TRACE_SET_JSON_V1 = ContextualTraceSetJsonIdentity(
    name="canonical_agents_md_trace_set_json", version=1
)
CANONICAL_MANUALLY_SELECTED_FILES_TRACE_SET_JSON_V1 = ContextualTraceSetJsonIdentity(
    name="canonical_manually_selected_files_trace_set_json", version=1
)
CANONICAL_SMC_CONTEXT_PACKET_TRACE_SET_JSON_V1 = ContextualTraceSetJsonIdentity(
    name="canonical_smc_context_packet_trace_set_json", version=1
)

type SupportedContextualTraceSetJsonIdentity = ContextualTraceSetJsonIdentity


class AgentsMdTraceInputEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    baseline_identity: BenchmarkBaselineIdentity
    repository_revision: str = Field(pattern=r"^[0-9a-f]{40}$", strict=True)
    logical_path: str = Field(strict=True)
    maximum_size_bytes: int = Field(gt=0, strict=True)
    content_size_bytes: int = Field(ge=0, strict=True)
    content: str = Field(min_length=1, strict=True)

    @model_validator(mode="after")
    def validate_evidence(self) -> AgentsMdTraceInputEvidence:
        if self.baseline_identity is not BenchmarkBaselineIdentity.AGENTS_MD:
            raise ValueError("AGENTS.md evidence requires its baseline identity")
        if self.logical_path != CANONICAL_AGENTS_MD_PATH:
            raise ValueError("AGENTS.md evidence requires the canonical logical path")
        if self.maximum_size_bytes != CANONICAL_AGENTS_MD_MAX_SIZE_BYTES:
            raise ValueError("AGENTS.md evidence requires the canonical size bound")
        if self.content_size_bytes != len(self.content.encode("utf-8")):
            raise ValueError("AGENTS.md evidence requires its exact UTF-8 size")
        if self.content_size_bytes > self.maximum_size_bytes:
            raise ValueError("AGENTS.md evidence exceeds its accepted bound")
        return self


class ManualSelectedFileEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    relative_path: str = Field(min_length=1, strict=True)
    maximum_size_bytes: int = Field(gt=0, strict=True)
    content_size_bytes: int = Field(ge=0, strict=True)
    content: str = Field(strict=True)

    @model_validator(mode="after")
    def validate_evidence(self) -> ManualSelectedFileEvidence:
        if self.content_size_bytes != len(self.content.encode("utf-8")):
            raise ValueError("manual file evidence requires its exact UTF-8 size")
        if self.content_size_bytes > self.maximum_size_bytes:
            raise ValueError("manual file evidence exceeds its accepted bound")
        return self


class ManualFilesTraceInputEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    baseline_identity: BenchmarkBaselineIdentity
    repository_revision: str = Field(pattern=r"^[0-9a-f]{40}$", strict=True)
    selected_entry: ManualFileSelectionEntry
    selected_files: tuple[ManualSelectedFileEvidence, ...] = Field(min_length=1)
    total_size_bytes: int = Field(ge=0, strict=True)
    maximum_total_size_bytes: int = Field(gt=0, strict=True)
    system_input: str = Field(min_length=1, strict=True)

    @model_validator(mode="after")
    def validate_evidence(self) -> ManualFilesTraceInputEvidence:
        if self.baseline_identity is not BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES:
            raise ValueError("manual evidence requires its baseline identity")
        if self.maximum_total_size_bytes != MANUAL_SELECTED_FILES_MAX_TOTAL_SIZE_BYTES:
            raise ValueError("manual evidence requires the canonical aggregate bound")
        total = sum(item.content_size_bytes for item in self.selected_files)
        if self.total_size_bytes != total or total > self.maximum_total_size_bytes:
            raise ValueError("manual evidence requires consistent aggregate byte bounds")
        paths = [item.relative_path for item in self.selected_files]
        if list(self.selected_entry.selected_file_paths) != paths:
            raise ValueError("manual evidence must preserve selected-entry file order")
        expected_input = (
            json.dumps(
                {
                    "selected_files": [
                        {"path": item.relative_path, "content": item.content}
                        for item in self.selected_files
                    ]
                },
                ensure_ascii=True,
                separators=(",", ":"),
            )
            + "\n"
        )
        if self.system_input != expected_input:
            raise ValueError("manual evidence requires the exact canonical system input")
        return self


class ContextJsonTokenAccountingEvidence(BaseModel):
    """Typed outer accounting contract retaining the complete rendered value graph."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    source_rendered_context: dict[str, JsonValue]
    accounting_identity: ContextJsonAccountingIdentity
    estimator_identity: ContextJsonTokenEstimatorIdentity
    maximum_context_tokens: int = Field(gt=0, strict=True)
    estimated_tokens: int = Field(ge=0, strict=True)
    budget_outcome: ContextJsonBudgetOutcomeCode
    remaining_tokens: int | None = Field(default=None, ge=0, strict=True)
    excess_tokens: int | None = Field(default=None, gt=0, strict=True)

    @model_validator(mode="after")
    def validate_evidence(self) -> ContextJsonTokenAccountingEvidence:
        if self.accounting_identity != CANONICAL_CONTEXT_JSON_ACCOUNTING_V1:
            raise ValueError("context accounting evidence requires its canonical identity")
        if set(self.source_rendered_context) != {
            "source_context_sections",
            "renderer_identity",
            "media_type",
            "text",
        }:
            raise ValueError("context accounting requires the complete rendered value graph")
        if self.source_rendered_context["media_type"] != "application/json":
            raise ValueError("context accounting requires rendered JSON evidence")
        sections = self.source_rendered_context["source_context_sections"]
        if not isinstance(sections, dict) or set(sections) != {
            "source_approved_patterns_section",
            "aggregation_identity",
            "sections",
        }:
            raise ValueError("context accounting requires the complete aggregate value graph")
        section_values = sections["sections"]
        if not isinstance(section_values, list) or len(section_values) != 7:
            raise ValueError("context accounting requires all seven canonical sections")
        if self.estimated_tokens <= self.maximum_context_tokens:
            valid = (
                self.budget_outcome is ContextJsonBudgetOutcomeCode.WITHIN_BUDGET
                and self.remaining_tokens == self.maximum_context_tokens - self.estimated_tokens
                and self.excess_tokens is None
            )
        else:
            valid = (
                self.budget_outcome is ContextJsonBudgetOutcomeCode.EXCEEDS_BUDGET
                and self.remaining_tokens is None
                and self.excess_tokens == self.estimated_tokens - self.maximum_context_tokens
            )
        if not valid:
            raise ValueError("context accounting evidence has inconsistent budget arithmetic")
        return self


class SmcContextTraceInputEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    baseline_identity: BenchmarkBaselineIdentity
    repository_revision: str = Field(pattern=r"^[0-9a-f]{40}$", strict=True)
    repository_id: str = Field(min_length=1, strict=True)
    scan_id: str = Field(min_length=1, strict=True)
    scan_snapshot: RepositoryScanSnapshot
    selected_entry: SmcContextBaselinePlanEntry
    context_accounting: ContextJsonTokenAccountingEvidence
    system_input: str = Field(min_length=1, strict=True)

    @model_validator(mode="after")
    def validate_evidence(self) -> SmcContextTraceInputEvidence:
        if self.baseline_identity is not BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET:
            raise ValueError("SMC context evidence requires its baseline identity")
        scan = self.scan_snapshot.scan
        if scan.id != self.scan_id or scan.repository_id != self.repository_id:
            raise ValueError("SMC context evidence requires exact scan identities")
        if self.selected_entry.repository_version != self.repository_revision:
            raise ValueError("SMC context evidence requires exact plan-entry revision")
        if self.context_accounting.source_rendered_context["text"] != self.system_input:
            raise ValueError("SMC context evidence requires exact rendered system input")
        return self


type ContextualTraceInputEvidence = (
    AgentsMdTraceInputEvidence | ManualFilesTraceInputEvidence | SmcContextTraceInputEvidence
)


class ContextualInvocationEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    outcome: ContextualBaselineInvocationOutcome
    output_text: str | None = Field(default=None, min_length=1, strict=True)
    reason: ContextualBaselineInvocationFailureReason | None = None

    @model_validator(mode="after")
    def validate_evidence(self) -> ContextualInvocationEvidence:
        if (self.outcome is ContextualBaselineInvocationOutcome.SUCCEEDED) is not (
            self.output_text is not None
        ):
            raise ValueError("successful invocation evidence requires only output text")
        if (self.outcome is ContextualBaselineInvocationOutcome.FAILED) is not (
            self.reason is not None
        ):
            raise ValueError("failed invocation evidence requires only one closed reason")
        return self


class ContextualRuntimeEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    api_protocol: OpenAiCompatibleApiProtocol
    reported_runtime_identity: ReportedRuntimeIdentity
    version_evidence: AvailableRuntimeVersionEvidence | UnavailableRuntimeVersionEvidence


class ContextualRuntimeObservationEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    runtime_evidence: ContextualRuntimeEvidence
    elapsed_time_evidence: AvailableElapsedTimeEvidence | UnavailableElapsedTimeEvidence
    token_count_evidence: AvailableTokenCountEvidence | UnavailableTokenCountEvidence
    termination_evidence: AvailableTerminationEvidence | UnavailableTerminationEvidence


class ContextualTaskTraceEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    task_id: str = Field(min_length=1, strict=True)
    input_evidence: ContextualTraceInputEvidence
    invocation_result: ContextualInvocationEvidence
    runtime_observation: ContextualRuntimeObservationEvidence


class ContextualTraceSetDecodedEvidence(BaseModel):
    """Closed immutable persisted projection; deliberately not a live preparation graph."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualTraceSetJsonIdentity
    run_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$", strict=True)
    baseline_identity: BenchmarkBaselineIdentity
    source_suite: BenchmarkSuite
    baseline_authority: ManualFileSelectionManifest | SmcContextBaselinePlan | None
    task_traces: tuple[ContextualTaskTraceEvidence, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_evidence(self) -> ContextualTraceSetDecodedEvidence:
        expected = contextual_trace_set_json_identity(self.baseline_identity)
        if self.format_identity != expected:
            raise ValueError("contextual trace JSON identity does not match its baseline")
        _validate_baseline_authority(self)
        task_ids = tuple(item.task_id for item in self.task_traces)
        expected_ids = tuple(item.task_id for item in self.source_suite.tasks)
        if task_ids != expected_ids:
            raise ValueError("contextual trace JSON requires canonical complete task order")
        for index, (task, item) in enumerate(
            zip(self.source_suite.tasks, self.task_traces, strict=True)
        ):
            input_evidence = item.input_evidence
            if input_evidence.baseline_identity is not self.baseline_identity:
                raise ValueError("contextual trace JSON cannot mix baseline input evidence")
            if input_evidence.repository_revision != task.repository_version:
                raise ValueError("contextual trace JSON requires exact task revision continuity")
            if (
                isinstance(input_evidence, ManualFilesTraceInputEvidence)
                and input_evidence.selected_entry.task_id != task.task_id
            ):
                raise ValueError("manual trace evidence requires its exact task entry")
            if (
                isinstance(input_evidence, ManualFilesTraceInputEvidence)
                and isinstance(self.baseline_authority, ManualFileSelectionManifest)
                and input_evidence.selected_entry != self.baseline_authority.tasks[index]
            ):
                raise ValueError("manual trace evidence must match its suite manifest")
            if (
                isinstance(input_evidence, SmcContextTraceInputEvidence)
                and input_evidence.selected_entry.task_id != task.task_id
            ):
                raise ValueError("SMC trace evidence requires its exact task entry")
            if (
                isinstance(input_evidence, SmcContextTraceInputEvidence)
                and isinstance(self.baseline_authority, SmcContextBaselinePlan)
                and input_evidence.selected_entry != self.baseline_authority.tasks[index]
            ):
                raise ValueError("SMC trace evidence must match its suite plan")
        return self


class ContextualTraceSetJsonDocument(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    source_trace_set: InstanceOf[ContextualBaselineTraceSet]
    serializer_identity: ContextualTraceSetJsonIdentity
    media_type: str = Field(strict=True)
    encoding: str = Field(strict=True)
    text: str = Field(strict=True)

    @model_validator(mode="after")
    def validate_document(self) -> ContextualTraceSetJsonDocument:
        if self.serializer_identity != contextual_trace_set_json_identity(
            self.source_trace_set.baseline_identity
        ):
            raise ValueError("contextual trace JSON requires its baseline serializer identity")
        if self.media_type != "application/json" or self.encoding != "utf-8":
            raise ValueError("contextual trace JSON requires application/json UTF-8")
        if self.text != canonical_contextual_trace_set_json_text(self.source_trace_set):
            raise ValueError("contextual trace JSON text must be the exact version 1 projection")
        return self


class ContextualTraceSetJsonSerializationOutcome(StrEnum):
    FAILED = "failed"


class ContextualTraceSetJsonSerializationFailureReason(StrEnum):
    NONCANONICAL_TRACE_SET = "noncanonical_trace_set"


class ContextualTraceSetJsonSerializationFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    outcome: ContextualTraceSetJsonSerializationOutcome
    reason: ContextualTraceSetJsonSerializationFailureReason


def _validate_baseline_authority(evidence: ContextualTraceSetDecodedEvidence) -> None:
    baseline = evidence.baseline_identity
    authority = evidence.baseline_authority
    if baseline is BenchmarkBaselineIdentity.AGENTS_MD:
        if authority is not None:
            raise ValueError("AGENTS.md trace JSON cannot contain suite authority")
        return
    if baseline is BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES:
        if not isinstance(authority, ManualFileSelectionManifest):
            raise ValueError("contextual trace JSON has inconsistent baseline authority")
        validated_authority: ManualFileSelectionManifest | SmcContextBaselinePlan = authority
    elif baseline is BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET:
        if not isinstance(authority, SmcContextBaselinePlan):
            raise ValueError("contextual trace JSON has inconsistent baseline authority")
        validated_authority = authority
    else:
        raise ValueError("unsupported contextual baseline authority")
    if validated_authority.suite_id != evidence.source_suite.suite_id:
        raise ValueError("contextual trace JSON authority requires exact suite identity")
    authority_tasks = tuple(
        (item.task_id, item.repository_version) for item in validated_authority.tasks
    )
    suite_tasks = tuple(
        (item.task_id, item.repository_version) for item in evidence.source_suite.tasks
    )
    if authority_tasks != suite_tasks:
        raise ValueError("contextual trace JSON authority requires complete task continuity")


def contextual_trace_set_json_identity(
    baseline: BenchmarkBaselineIdentity,
) -> ContextualTraceSetJsonIdentity:
    identities = {
        BenchmarkBaselineIdentity.AGENTS_MD: CANONICAL_AGENTS_MD_TRACE_SET_JSON_V1,
        BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES: (
            CANONICAL_MANUALLY_SELECTED_FILES_TRACE_SET_JSON_V1
        ),
        BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET: (
            CANONICAL_SMC_CONTEXT_PACKET_TRACE_SET_JSON_V1
        ),
    }
    try:
        return identities[baseline]
    except KeyError as error:
        raise ValueError("unsupported contextual baseline identity") from error


def contextual_trace_set_decoded_evidence(
    source: ContextualBaselineTraceSet,
) -> ContextualTraceSetDecodedEvidence:
    validate_canonical_contextual_baseline_trace_set(source)
    suite = source.source_observation_set.source_attempt_set.source_suite
    baseline = source.baseline_identity
    return ContextualTraceSetDecodedEvidence(
        format_identity=contextual_trace_set_json_identity(baseline),
        run_id=source.run_id,
        baseline_identity=baseline,
        source_suite=suite,
        baseline_authority=contextual_baseline_authority_evidence(_preparation(source.traces[0])),
        task_traces=tuple(_task_trace_evidence(trace) for trace in source.traces),
    )


def canonical_contextual_trace_set_json_text(
    source: ContextualBaselineTraceSet,
) -> str:
    return canonical_contextual_decoded_evidence_json_text(
        contextual_trace_set_decoded_evidence(source)
    )


def canonical_contextual_decoded_evidence_json_text(
    evidence: ContextualTraceSetDecodedEvidence,
) -> str:
    value = evidence.model_dump(mode="json")
    value["source_suite"] = json.loads(canonical_benchmark_suite_json_text(evidence.source_suite))
    return (
        json.dumps(
            value, ensure_ascii=True, allow_nan=False, separators=(",", ":"), sort_keys=False
        )
        + "\n"
    )


def contextual_baseline_authority_evidence(
    preparation: ContextualBaselineInputPreparationSuccess,
) -> ManualFileSelectionManifest | SmcContextBaselinePlan | None:
    """Project the one suite-wide authority without its operational loader path."""

    if isinstance(preparation, AgentsMdBaselineInputPreparationSuccess):
        return None
    if isinstance(preparation, ManualFilesBaselineInputPreparationSuccess):
        manifest_decoding = preparation.source_manifest_load.decoding_result
        if not isinstance(manifest_decoding, ManualFileSelectionManifestDecodingSuccess):
            raise ValueError("manual preparation requires decoded manifest evidence")
        manifest = manifest_decoding.manifest
        return manifest
    if isinstance(preparation, SmcContextBaselineInputPreparationSuccess):
        plan_decoding = preparation.source_plan_load.decoding_result
        if not isinstance(plan_decoding, SmcContextBaselinePlanDecodingSuccess):
            raise ValueError("SMC preparation requires decoded plan evidence")
        plan = plan_decoding.plan
        return plan
    raise ValueError("unsupported contextual preparation evidence")


def _task_trace_evidence(trace: ContextualBaselineTrace) -> ContextualTaskTraceEvidence:
    observation = trace.source_observation
    result = trace.source_attempt.invocation_result
    return ContextualTaskTraceEvidence(
        task_id=trace.task_id,
        input_evidence=contextual_trace_input_evidence(_preparation(trace)),
        invocation_result=_invocation_evidence(result),
        runtime_observation=ContextualRuntimeObservationEvidence(
            runtime_evidence=ContextualRuntimeEvidence.model_validate(
                observation.runtime_evidence.model_dump(mode="json")
            ),
            elapsed_time_evidence=observation.elapsed_time_evidence,
            token_count_evidence=observation.token_count_evidence,
            termination_evidence=observation.termination_evidence,
        ),
    )


def contextual_trace_input_evidence(
    preparation: ContextualBaselineInputPreparationSuccess,
) -> ContextualTraceInputEvidence:
    """Project one exact baseline input without any operational loader path."""

    if isinstance(preparation, AgentsMdBaselineInputPreparationSuccess):
        return AgentsMdTraceInputEvidence(
            baseline_identity=BenchmarkBaselineIdentity.AGENTS_MD,
            repository_revision=preparation.repository_revision,
            logical_path=preparation.logical_path,
            maximum_size_bytes=preparation.maximum_size_bytes,
            content_size_bytes=len(preparation.document_bytes),
            content=preparation.baseline_input,
        )
    if isinstance(preparation, ManualFilesBaselineInputPreparationSuccess):
        return ManualFilesTraceInputEvidence(
            baseline_identity=BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES,
            repository_revision=preparation.repository_revision,
            selected_entry=preparation.selected_entry,
            selected_files=tuple(
                ManualSelectedFileEvidence(
                    relative_path=item.relative_path,
                    maximum_size_bytes=item.maximum_size_bytes,
                    content_size_bytes=len(item.document_bytes),
                    content=item.text,
                )
                for item in preparation.selected_files
            ),
            total_size_bytes=preparation.total_size_bytes,
            maximum_total_size_bytes=preparation.maximum_total_size_bytes,
            system_input=preparation.baseline_input,
        )
    if isinstance(preparation, SmcContextBaselineInputPreparationSuccess):
        return SmcContextTraceInputEvidence(
            baseline_identity=BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
            repository_revision=preparation.repository_revision,
            repository_id=preparation.repository_id,
            scan_id=preparation.source_scan_snapshot.scan.id,
            scan_snapshot=preparation.source_scan_snapshot,
            selected_entry=preparation.selected_entry,
            context_accounting=ContextJsonTokenAccountingEvidence.model_validate(
                preparation.source_context_accounting.model_dump(mode="json")
            ),
            system_input=preparation.baseline_input,
        )
    raise ValueError("unsupported contextual preparation evidence")


def _preparation(trace: ContextualBaselineTrace) -> ContextualBaselineInputPreparationSuccess:
    return trace.source_attempt.invocation_result.source_run_specification.source_preparation


def _invocation_evidence(
    result: ContextualBaselineInvocationSuccess | ContextualBaselineInvocationFailure,
) -> ContextualInvocationEvidence:
    if isinstance(result, ContextualBaselineInvocationSuccess):
        return ContextualInvocationEvidence(outcome=result.outcome, output_text=result.output_text)
    return ContextualInvocationEvidence(outcome=result.outcome, reason=result.reason)
