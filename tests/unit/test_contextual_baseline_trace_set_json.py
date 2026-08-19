import json
from pathlib import Path

from smc.application.build_contextual_baseline_trace_set import (
    DeterministicContextualBaselineTraceSetBuilder,
)
from smc.application.decode_contextual_baseline_trace_set_json import (
    DeterministicContextualTraceSetJsonDecoder,
)
from smc.application.execute_contextual_baseline_suite import (
    ContextualBaselineSuiteExecutionCoordinator,
)
from smc.application.prepare_manual_files_baseline_input import (
    DeterministicManualFilesBaselineInputPreparer,
)
from smc.application.serialize_contextual_baseline_trace_set_json import (
    DeterministicContextualTraceSetJsonSerializer,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationSuccess
from smc.domain.contextual_baseline_runtime_observation_set import (
    ContextualBaselineRuntimeObservationSet,
)
from smc.domain.contextual_baseline_trace_set import ContextualBaselineTraceSet
from smc.domain.contextual_baseline_trace_set_json import (
    CANONICAL_AGENTS_MD_TRACE_SET_JSON_V1,
    AgentsMdTraceInputEvidence,
    ContextualTraceSetJsonDocument,
    ManualFilesTraceInputEvidence,
    SmcContextTraceInputEvidence,
    contextual_baseline_authority_evidence,
    contextual_trace_input_evidence,
)
from smc.domain.contextual_baseline_trace_set_json_decoding import (
    ContextualTraceSetJsonDecodingFailure,
    ContextualTraceSetJsonDecodingFailureReason,
    ContextualTraceSetJsonDecodingSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
)
from tests.unit.test_contextual_baseline_trace_set import _observations
from tests.unit.test_execute_contextual_baseline_suite import _runner
from tests.unit.test_manual_file_selection import (
    REVISION as MANUAL_REVISION,
)
from tests.unit.test_manual_file_selection import (
    _manifest_load,
    _suite_and_preparation,
)
from tests.unit.test_manual_file_selection import (
    _Source as ManualSource,
)
from tests.unit.test_prepare_contextual_baseline_run_specification import _manual, _smc
from tests.unit.test_prepare_smc_context_baseline_input import _evidence as smc_evidence
from tests.unit.test_prepare_smc_context_baseline_input import _preparer as smc_preparer


def _trace_set(tmp_path: Path) -> ContextualBaselineTraceSet:
    result = DeterministicContextualBaselineTraceSetBuilder().build(
        "agents-json-run", _observations(tmp_path)
    )
    assert isinstance(result, ContextualBaselineTraceSet)
    return result


class _ManualInputPreparer:
    def __init__(self, tmp_path: Path) -> None:
        self._manifest = _manifest_load(tmp_path)

    def prepare(self, task: BenchmarkTaskPreparationSuccess):
        return DeterministicManualFilesBaselineInputPreparer(ManualSource()).prepare(
            task, self._manifest, MANUAL_REVISION
        )


class _SmcInputPreparer:
    def __init__(self, evidence: tuple[object, ...]) -> None:
        self._evidence = evidence

    def prepare(self, task: BenchmarkTaskPreparationSuccess):
        return smc_preparer().prepare(task, *self._evidence[1:])


def _contextual_trace_set(
    tmp_path: Path, baseline: BenchmarkBaselineIdentity
) -> ContextualBaselineTraceSet:
    tmp_path.mkdir()
    if baseline is BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES:
        loaded, _ = _suite_and_preparation(tmp_path)
        preparer = _ManualInputPreparer(tmp_path)
    else:
        evidence = smc_evidence(tmp_path)
        first = evidence[0]
        assert isinstance(first, BenchmarkTaskPreparationSuccess)
        loaded = first.source_load_result
        preparer = _SmcInputPreparer(evidence)
    observations = ContextualBaselineSuiteExecutionCoordinator(preparer, _runner()).execute(
        loaded,
        baseline,
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )
    assert isinstance(observations, ContextualBaselineRuntimeObservationSet)
    result = DeterministicContextualBaselineTraceSetBuilder().build(
        f"{baseline.value}-json-run", observations
    )
    assert isinstance(result, ContextualBaselineTraceSet)
    return result


def test_serializes_and_decodes_exact_agents_md_evidence(tmp_path: Path) -> None:
    trace_set = _trace_set(tmp_path)

    document = DeterministicContextualTraceSetJsonSerializer().serialize(trace_set)

    assert isinstance(document, ContextualTraceSetJsonDocument)
    assert document.serializer_identity == CANONICAL_AGENTS_MD_TRACE_SET_JSON_V1
    value = json.loads(document.text)
    assert value["baseline_identity"] == "agents_md"
    assert value["baseline_authority"] is None
    assert "source_path" not in document.text
    assert value["task_traces"][0]["input_evidence"]["content"]

    decoded = DeterministicContextualTraceSetJsonDecoder(
        BenchmarkBaselineIdentity.AGENTS_MD
    ).decode(document.text.encode())
    assert isinstance(decoded, ContextualTraceSetJsonDecodingSuccess)
    assert decoded.document_bytes == document.text.encode()
    assert decoded.evidence.run_id == trace_set.run_id
    assert decoded.evidence.task_traces[0].input_evidence.baseline_identity is (
        BenchmarkBaselineIdentity.AGENTS_MD
    )


def test_decoder_fails_closed_without_rejected_evidence(tmp_path: Path) -> None:
    document = DeterministicContextualTraceSetJsonSerializer().serialize(_trace_set(tmp_path))
    assert isinstance(document, ContextualTraceSetJsonDocument)
    decoder = DeterministicContextualTraceSetJsonDecoder(BenchmarkBaselineIdentity.AGENTS_MD)

    duplicate = decoder.decode(
        document.text.encode().replace(b'"run_id":', b'"run_id":"x","run_id":')
    )
    noncanonical = decoder.decode(document.text.replace(":", ": ", 1).encode())
    wrong_decoder = DeterministicContextualTraceSetJsonDecoder(
        BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES
    ).decode(document.text.encode())

    assert isinstance(duplicate, ContextualTraceSetJsonDecodingFailure)
    assert duplicate.reason is (
        ContextualTraceSetJsonDecodingFailureReason.DUPLICATE_JSON_OBJECT_KEY
    )
    assert isinstance(noncanonical, ContextualTraceSetJsonDecodingFailure)
    assert noncanonical.reason is ContextualTraceSetJsonDecodingFailureReason.NONCANONICAL_DOCUMENT
    assert isinstance(wrong_decoder, ContextualTraceSetJsonDecodingFailure)
    assert wrong_decoder.reason is (
        ContextualTraceSetJsonDecodingFailureReason.UNSUPPORTED_DOCUMENT_IDENTITY
    )
    assert set(duplicate.model_dump()) == {"decoder_identity", "outcome", "reason"}


def test_projects_manual_input_and_manifest_without_loader_path(tmp_path: Path) -> None:
    preparation = _manual(tmp_path)

    input_evidence = contextual_trace_input_evidence(preparation)
    authority = contextual_baseline_authority_evidence(preparation)

    assert isinstance(input_evidence, ManualFilesTraceInputEvidence)
    assert [item.relative_path for item in input_evidence.selected_files] == [
        "src/B.ts",
        "src/A.java",
    ]
    assert input_evidence.system_input == preparation.baseline_input
    assert authority is not None
    assert authority.model_dump(mode="json") == (
        preparation.source_manifest_load.decoding_result.manifest.model_dump(mode="json")
    )
    assert "source_path" not in authority.model_dump_json()


def test_projects_complete_smc_input_graph_without_loader_path(tmp_path: Path) -> None:
    preparation = _smc(tmp_path)

    input_evidence = contextual_trace_input_evidence(preparation)
    authority = contextual_baseline_authority_evidence(preparation)

    assert isinstance(input_evidence, SmcContextTraceInputEvidence)
    assert input_evidence.scan_snapshot.model_dump(mode="json") == (
        preparation.source_scan_snapshot.model_dump(mode="json")
    )
    assert input_evidence.context_accounting.model_dump(mode="json") == (
        preparation.source_context_accounting.model_dump(mode="json")
    )
    assert input_evidence.system_input == preparation.baseline_input
    assert authority is not None
    assert authority.model_dump(mode="json") == (
        preparation.source_plan_load.decoding_result.plan.model_dump(mode="json")
    )
    assert "source_path" not in authority.model_dump_json()


def test_projects_agents_md_exact_utf8_size(tmp_path: Path) -> None:
    preparation = (
        _observations(tmp_path)
        .observations[0]
        .source_attempt.invocation_result.source_run_specification.source_preparation
    )

    evidence = contextual_trace_input_evidence(preparation)

    assert isinstance(evidence, AgentsMdTraceInputEvidence)
    assert evidence.content_size_bytes == len(evidence.content.encode())


def test_serializes_and_decodes_complete_manual_and_smc_suite_evidence(
    tmp_path: Path,
) -> None:
    for baseline in (
        BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES,
        BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
    ):
        trace_set = _contextual_trace_set(tmp_path / baseline.value, baseline)
        document = DeterministicContextualTraceSetJsonSerializer().serialize(trace_set)
        assert isinstance(document, ContextualTraceSetJsonDocument)

        decoded = DeterministicContextualTraceSetJsonDecoder(baseline).decode(
            document.text.encode()
        )

        assert isinstance(decoded, ContextualTraceSetJsonDecodingSuccess)
        assert decoded.evidence.baseline_identity is baseline
        assert decoded.evidence.baseline_authority is not None
        value = json.loads(document.text)
        assert "source_path" not in value
        assert "source_path" not in value["baseline_authority"]
        assert "source_path" not in value["task_traces"][0]["input_evidence"]
