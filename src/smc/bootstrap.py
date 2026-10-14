"""Application composition root."""

from datetime import UTC, date, datetime
from pathlib import Path
from uuid import uuid4

from smc.adapters.authentication.local_registry import LocalRegistryHumanScorerAuthenticator
from smc.adapters.authentication.local_registry_initializer import (
    FilesystemLocalHumanScorerAuthenticationRegistryInitializer,
)
from smc.adapters.configuration.diagnostics import YamlConfigurationProbe
from smc.adapters.configuration.model import SmcConfig
from smc.adapters.configuration.yaml_loader import YamlConfigLoader
from smc.adapters.diagnostics.local_environment import LocalEnvironmentProbe
from smc.adapters.export.json_manifest_exporter import JsonManifestExporter
from smc.adapters.filesystem.agents_md_source import FilesystemAgentsMdSource
from smc.adapters.filesystem.benchmark_suite_json_loader import (
    ExplicitPathBenchmarkSuiteJsonLoader,
)
from smc.adapters.filesystem.completed_human_scoring_sheet_json_loader import (
    ExplicitPathCompletedHumanScoringSheetJsonLoader,
)
from smc.adapters.filesystem.contextual_human_scoring_sheet_json_loader import (
    ExplicitPathContextualHumanScoringSheetJsonLoader,
)
from smc.adapters.filesystem.manual_file_selection_manifest_loader import (
    ExplicitPathManualFileSelectionManifestLoader,
)
from smc.adapters.filesystem.manual_selected_file_source import (
    FilesystemManualSelectedFileSource,
)
from smc.adapters.filesystem.planning_source import IndexedPlanningSource
from smc.adapters.filesystem.project_workspace import FilesystemProjectWorkspace
from smc.adapters.filesystem.repository_context_content import (
    FilesystemRepositoryContextContentReader,
)
from smc.adapters.filesystem.repository_source import FilesystemSourceRepository
from smc.adapters.filesystem.smc_context_baseline_plan_loader import (
    ExplicitPathSmcContextBaselinePlanLoader,
)
from smc.adapters.git.patch_workspace import GitPatchWorkspace
from smc.adapters.git.repository_metadata import GitRepositoryMetadata
from smc.adapters.knowledge.markdown_source import MarkdownKnowledgeSource
from smc.adapters.parsers.java_parser import JavaSpringParser
from smc.adapters.parsers.planning_regions import TreeSitterPlanningRegions
from smc.adapters.parsers.typescript_parser import TypeScriptAngularParser
from smc.adapters.patterns.proposal_support import FilesystemPatternProposalSupport
from smc.adapters.patterns.yaml_source import YamlPatternSource
from smc.adapters.persistence.sqlite_artifact_index import SQLiteArtifactIndex
from smc.adapters.persistence.sqlite_contextual_human_scoring_store import (
    SQLiteContextualHumanScoringStore,
)
from smc.adapters.persistence.sqlite_contextual_trace_set_document_store import (
    SQLiteContextualTraceSetDocumentStore,
)
from smc.adapters.persistence.sqlite_diagnostics import SQLiteDiagnosticProbe
from smc.adapters.persistence.sqlite_human_scorer_provenance_store import (
    SQLiteHumanScorerProvenanceStore,
)
from smc.adapters.persistence.sqlite_runtime_sessions import SQLiteRuntimeSessions
from smc.adapters.persistence.sqlite_user_prompt_only_completed_human_scoring_sheet_store import (
    SQLiteUserPromptOnlyCompletedHumanScoringSheetStore,
)
from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    SQLiteUserPromptOnlyTraceSetStore,
)
from smc.adapters.qwen35_context_json_token_estimator import (
    Qwen35ContextJsonTokenEstimator,
    Qwen35ContextJsonTokenEstimatorInitializationError,
)
from smc.adapters.repository_context_token_estimator import (
    Utf8BytesRepositoryContextTokenEstimator,
)
from smc.adapters.runners.mcp_read_tools import McpReadTool
from smc.adapters.runners.openai_compatible_contextual_baseline_runner import (
    ContextualBaselineRunnerTransport,
    OpenAiCompatibleContextualBaselineRunner,
)
from smc.adapters.runners.openai_compatible_user_prompt_only_runner import (
    OpenAiCompatibleUserPromptOnlyRunner,
    UserPromptOnlyRunnerTransport,
    send_with_urllib,
)
from smc.adapters.runners.scoring_models import VllmEmbeddings, VllmReranker
from smc.adapters.runners.vllm_patch_model import VllmPatchModel
from smc.adapters.runners.vllm_planning_model import VllmPlanningModel
from smc.application.aggregate_contextual_human_scores import ContextualHumanScoreAggregator
from smc.application.aggregate_user_prompt_only_human_scores import (
    UserPromptOnlyHumanScoreAggregator,
)
from smc.application.analyze_repository import AnalyzeRepository
from smc.application.build_and_store_user_prompt_only_trace_set import (
    UserPromptOnlyTraceSetBuildAndStoreCoordinator,
)
from smc.application.build_contextual_baseline_trace_set import (
    DeterministicContextualBaselineTraceSetBuilder,
)
from smc.application.build_user_prompt_only_trace_set import (
    DeterministicUserPromptOnlyTraceSetBuilder,
)
from smc.application.compare_benchmark_metrics import BenchmarkMetricsComparer
from smc.application.compare_cross_baseline_human_scores import (
    CrossBaselineHumanScoreComparator,
)
from smc.application.compare_user_prompt_only_human_scores import (
    UserPromptOnlyHumanScoreComparator,
)
from smc.application.contextual_baseline_input_providers import (
    AgentsMdBaselineInputProvider,
    ManualFilesBaselineInputProvider,
    SmcContextBaselineInputProvider,
)
from smc.application.contextual_human_scoring import (
    ContextualHumanScoringSheetIngestor,
    ContextualHumanScoringSheetProducer,
)
from smc.application.controlled_execution import (
    ControlledExecution,
    PatchFailure,
    prepare_controlled_patch,
)
from smc.application.diagnose_project import DiagnoseProject
from smc.application.execute_and_store_contextual_baseline_suite import (
    ContextualBaselineRunCoordinator,
)
from smc.application.execute_contextual_baseline_suite import (
    ContextualBaselineSuiteExecutionCoordinator,
)
from smc.application.execute_user_prompt_only_suite import (
    UserPromptOnlySuiteExecutionCoordinator,
)
from smc.application.generate_controlled_patch import generate_controlled_patch
from smc.application.hybrid_planning_search import HybridPlanningSearch
from smc.application.ingest_user_prompt_only_human_scoring_sheet import (
    UserPromptOnlyHumanScoringSheetIngestor,
)
from smc.application.initialize_human_scorer_registry import (
    InitializeLocalHumanScorerAuthenticationRegistry,
)
from smc.application.initialize_project import InitializeProject
from smc.application.list_knowledge import ListKnowledge
from smc.application.list_patterns import ListPatterns
from smc.application.plan_repository_task import PlanningFailure, ReadOnlyRepositoryPlanner
from smc.application.planning_knowledge import planning_knowledge
from smc.application.ports.contextual_baseline_input_preparation import (
    ContextualBaselineInputPreparationPort,
)
from smc.application.ports.source_parser import SourceParserPort
from smc.application.preflight_benchmark import BenchmarkPreflight, PreflightInputUnavailable
from smc.application.prepare_agents_md_baseline_input import (
    DeterministicAgentsMdBaselineInputPreparer,
)
from smc.application.prepare_manual_files_baseline_input import (
    DeterministicManualFilesBaselineInputPreparer,
)
from smc.application.prepare_smc_context_baseline_input import (
    DeterministicSmcContextBaselineInputPreparer,
)
from smc.application.produce_benchmark_metrics_report import BenchmarkMetricsReportProducer
from smc.application.produce_contextual_human_scoring_report import (
    ContextualHumanScoringReportProducer,
)
from smc.application.produce_cross_baseline_human_score_comparison_report import (
    CrossBaselineHumanScoreComparisonReportProducer,
)
from smc.application.produce_user_prompt_only_human_score_comparison_report import (
    UserPromptOnlyHumanScoreComparisonReportProducer,
)
from smc.application.produce_user_prompt_only_human_scoring_report import (
    UserPromptOnlyHumanScoringReportProducer,
)
from smc.application.produce_user_prompt_only_human_scoring_sheet import (
    UserPromptOnlyHumanScoringSheetProducer,
)
from smc.application.propose_pattern import ProposePattern
from smc.application.repository_tools import RepositoryTools
from smc.application.respond_to_context_json_budget import ContextJsonBudgetResponseResult
from smc.application.run_context_json_use_case import (
    DeterministicContextJsonUseCase,
    RunContextJsonUseCaseRequest,
)
from smc.application.runtime_sessions import RuntimeSession, save_planning_session
from smc.application.store_contextual_human_scoring import (
    ContextualHumanScoringStorageCoordinator,
)
from smc.application.store_contextual_trace_set import (
    ContextualTraceSetStorageCoordinator,
)
from smc.application.store_human_scorer_provenance import (
    AtomicHumanScorerProvenanceStorageCoordinator,
    HumanScorerProvenanceStorageCoordinator,
)
from smc.application.store_user_prompt_only_completed_human_scoring_sheet import (
    UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator,
)
from smc.application.store_user_prompt_only_trace_set import (
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.application.submit_authenticated_human_scoring_sheet import (
    AtomicAuthenticatedHumanScoringSheetSubmissionCoordinator,
    AuthenticatedHumanScoringSheetSubmissionCoordinator,
)
from smc.application.submit_contextual_human_scoring_sheet import (
    ContextualAuthenticatedHumanScoringSheetSubmissionCoordinator,
)
from smc.application.submit_user_prompt_only_completed_human_scoring_sheet import (
    UserPromptOnlyCompletedHumanScoringSheetSubmissionCoordinator,
)
from smc.application.tool_governor import ToolGovernor
from smc.application.validate_knowledge import ValidateKnowledge
from smc.application.validate_patterns import ValidatePatterns
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.context_patterns import ProjectStackVersion
from smc.domain.controlled_patch import ModelPatchProposal
from smc.domain.errors import (
    BenchmarkAuthenticatedScoringSheetSubmissionPreconditionError,
    BenchmarkHumanScoreAggregationPreconditionError,
    BenchmarkHumanScoreComparisonPreconditionError,
    BenchmarkHumanScoreComparisonReportPreconditionError,
    BenchmarkHumanScoringReportPreconditionError,
    BenchmarkRunPreconditionError,
    BenchmarkScorerProvenanceReportPreconditionError,
    BenchmarkScoringSheetPreconditionError,
    BenchmarkScoringSheetSubmissionPreconditionError,
    PatternProposalRepositoryError,
)
from smc.domain.knowledge import KnowledgeOrigin
from smc.domain.tool_policy import ToolLimits, ToolPhase


def build_initialize_project() -> InitializeProject:
    config_loader = YamlConfigLoader()
    workspace = FilesystemProjectWorkspace(
        config_loader=config_loader,
        index_factory=SQLiteArtifactIndex,
        trace_store_factory=SQLiteUserPromptOnlyTraceSetStore,
    )
    return InitializeProject(workspace)


def build_diagnose_project() -> DiagnoseProject:
    return DiagnoseProject(
        YamlConfigurationProbe(YamlConfigLoader()),
        LocalEnvironmentProbe(),
        SQLiteDiagnosticProbe(),
    )


def build_analyze_repository(root: Path) -> AnalyzeRepository:
    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    repository = GitRepositoryMetadata().describe(config.project.root)
    source_repository = FilesystemSourceRepository(
        repository.root,
        max_file_size_bytes=config.scan.max_file_size_bytes,
        allow_internal_symlinks=config.scan.allow_internal_symlinks,
    )

    def parser_factory(protected_paths: tuple[str, ...]) -> tuple[SourceParserPort, ...]:
        return (
            TypeScriptAngularParser(protected_paths),
            JavaSpringParser(protected_paths),
        )

    return AnalyzeRepository(
        repository=repository,
        source_repository=source_repository,
        parser_factory=parser_factory,
        artifact_index=SQLiteArtifactIndex(config.storage.path),
        manifest_exporter=JsonManifestExporter(),
        manifest_destination=repository.root / ".smc",
        clock=lambda: datetime.now(UTC),
        scan_id_factory=lambda: f"scan_{uuid4().hex}",
    )


def build_validate_knowledge(root: Path) -> ValidateKnowledge:
    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    return ValidateKnowledge(
        MarkdownKnowledgeSource(
            project_root=config.project.root,
            locations={
                KnowledgeOrigin.COMPANY: config.knowledge.company,
                KnowledgeOrigin.PROJECT: config.knowledge.project,
                KnowledgeOrigin.STACK: config.knowledge.stack,
            },
        )
    )


def build_list_knowledge(root: Path) -> ListKnowledge:
    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    return ListKnowledge(
        MarkdownKnowledgeSource(
            project_root=config.project.root,
            locations={
                KnowledgeOrigin.COMPANY: config.knowledge.company,
                KnowledgeOrigin.PROJECT: config.knowledge.project,
                KnowledgeOrigin.STACK: config.knowledge.stack,
            },
        )
    )


def build_validate_patterns(root: Path) -> ValidatePatterns:
    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    return ValidatePatterns(
        YamlPatternSource(
            project_root=config.project.root,
            location=config.patterns,
        )
    )


def build_list_patterns(root: Path) -> ListPatterns:
    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    return ListPatterns(
        YamlPatternSource(
            project_root=config.project.root,
            location=config.patterns,
        )
    )


def build_propose_pattern(root: Path) -> ProposePattern:
    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    if not config.storage.path.is_file():
        raise PatternProposalRepositoryError(
            "missing_artifact_index",
            "a completed smc analyze scan is required before proposing a pattern",
        )
    git = GitRepositoryMetadata()
    repository = git.describe(config.project.root)
    pattern_location = config.patterns.relative_to(config.project.root).as_posix()
    return ProposePattern(
        repository=repository,
        repository_name=config.project.name,
        configured_stacks=tuple(config.project.stacks),
        pattern_location=pattern_location,
        working_tree_clean=git.working_tree_is_clean(config.project.root),
        source_repository=FilesystemSourceRepository(
            repository.root,
            max_file_size_bytes=config.scan.max_file_size_bytes,
            allow_internal_symlinks=config.scan.allow_internal_symlinks,
        ),
        artifact_index=SQLiteArtifactIndex(config.storage.path),
        pattern_source=YamlPatternSource(
            project_root=config.project.root,
            location=config.patterns,
        ),
        proposal_support=FilesystemPatternProposalSupport(config.project.root),
    )


def build_benchmark_suite_json_loader() -> ExplicitPathBenchmarkSuiteJsonLoader:
    return ExplicitPathBenchmarkSuiteJsonLoader()


def build_benchmark_preflight(
    root: Path,
    *,
    manifest_path: Path,
    plan_path: Path,
    tokenizer_path: Path | None,
) -> BenchmarkPreflight:
    """Reuse production preparers without creating runners or benchmark databases."""
    config = YamlConfigLoader().load(root.resolve(strict=True) / ".smc/config.yaml")

    def inputs(
        baseline: BenchmarkBaselineIdentity,
    ) -> ContextualBaselineInputPreparationPort | PreflightInputUnavailable:
        if baseline is BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET and tokenizer_path is None:
            return PreflightInputUnavailable("tokenizer_required")
        try:
            return build_contextual_baseline_input_preparer(
                config,
                baseline,
                manifest_path=(
                    manifest_path
                    if baseline is BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES
                    else None
                ),
                plan_path=plan_path
                if baseline is BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET
                else None,
                tokenizer_path=(
                    tokenizer_path
                    if baseline is BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET
                    else None
                ),
            )
        except Qwen35ContextJsonTokenEstimatorInitializationError as error:
            return PreflightInputUnavailable("tokenizer_" + error.reason.value)
        except BenchmarkRunPreconditionError:
            return PreflightInputUnavailable("missing_repository_scan")

    return BenchmarkPreflight(
        inputs,
        lambda: GitRepositoryMetadata().describe(config.project.root).commit_sha or "",
        lambda: GitRepositoryMetadata.working_tree_is_clean(config.project.root),
    )


def build_user_prompt_only_benchmark_run(
    root: Path,
    transport: UserPromptOnlyRunnerTransport = send_with_urllib,
) -> UserPromptOnlySuiteExecutionCoordinator:
    """Compose the production suite run from loaded workspace configuration."""

    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    benchmark_traces_path = config.storage.benchmark_traces_path
    if not benchmark_traces_path.is_file():
        raise BenchmarkRunPreconditionError(
            "missing_benchmark_trace_database",
            "run smc init to create and migrate the configured benchmark trace database",
        )
    runner = OpenAiCompatibleUserPromptOnlyRunner(config.benchmark.runner, transport)
    return UserPromptOnlySuiteExecutionCoordinator(
        runner,
        UserPromptOnlyTraceSetBuildAndStoreCoordinator(
            DeterministicUserPromptOnlyTraceSetBuilder(),
            UserPromptOnlyTraceSetStorageCoordinator(
                SQLiteUserPromptOnlyTraceSetStore(benchmark_traces_path)
            ),
        ),
    )


def build_contextual_benchmark_run(
    root: Path,
    baseline_identity: BenchmarkBaselineIdentity,
    *,
    manifest_path: Path | None = None,
    plan_path: Path | None = None,
    tokenizer_path: Path | None = None,
    transport: ContextualBaselineRunnerTransport = send_with_urllib,
) -> ContextualBaselineRunCoordinator:
    """Compose one production B–D suite run from explicit local authorities."""

    _validate_contextual_baseline_options(
        baseline_identity, manifest_path, plan_path, tokenizer_path
    )
    config = YamlConfigLoader().load(root.resolve(strict=True) / ".smc/config.yaml")
    benchmark_traces_path = config.storage.benchmark_traces_path
    if not benchmark_traces_path.is_file():
        raise BenchmarkRunPreconditionError(
            "missing_benchmark_trace_database",
            "run smc init to create and migrate the configured benchmark trace database",
        )
    input_preparer = build_contextual_baseline_input_preparer(
        config,
        baseline_identity,
        manifest_path=manifest_path,
        plan_path=plan_path,
        tokenizer_path=tokenizer_path,
    )
    runner = OpenAiCompatibleContextualBaselineRunner(config.benchmark.runner, transport)
    return ContextualBaselineRunCoordinator(
        ContextualBaselineSuiteExecutionCoordinator(input_preparer, runner),
        DeterministicContextualBaselineTraceSetBuilder(),
        ContextualTraceSetStorageCoordinator(
            SQLiteContextualTraceSetDocumentStore(benchmark_traces_path)
        ),
    )


def _validate_contextual_baseline_options(
    baseline_identity: BenchmarkBaselineIdentity,
    manifest_path: Path | None,
    plan_path: Path | None,
    tokenizer_path: Path | None,
) -> None:
    contextual = {
        BenchmarkBaselineIdentity.AGENTS_MD,
        BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES,
        BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
    }
    if baseline_identity not in contextual:
        raise ValueError("contextual benchmark run requires baseline B, C, or D")
    if baseline_identity is BenchmarkBaselineIdentity.AGENTS_MD and any(
        value is not None for value in (manifest_path, plan_path, tokenizer_path)
    ):
        raise ValueError("agents_md accepts no manifest, plan, or tokenizer option")
    if baseline_identity is BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES and (
        manifest_path is None or plan_path is not None or tokenizer_path is not None
    ):
        raise ValueError("manually_selected_files requires only one manifest option")
    if baseline_identity is BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET and (
        manifest_path is not None or plan_path is None or tokenizer_path is None
    ):
        raise ValueError("smc_context_packet requires only plan and tokenizer options")


def build_contextual_baseline_input_preparer(
    config: SmcConfig,
    baseline_identity: BenchmarkBaselineIdentity,
    *,
    manifest_path: Path | None = None,
    plan_path: Path | None = None,
    tokenizer_path: Path | None = None,
) -> ContextualBaselineInputPreparationPort:
    """Compose the same offline input preparation for runs and preflight checks."""
    _validate_contextual_baseline_options(
        baseline_identity, manifest_path, plan_path, tokenizer_path
    )
    repository = GitRepositoryMetadata().describe(config.project.root)
    revision = repository.commit_sha or ""
    input_preparer: ContextualBaselineInputPreparationPort
    if baseline_identity is BenchmarkBaselineIdentity.AGENTS_MD:
        input_preparer = AgentsMdBaselineInputProvider(
            DeterministicAgentsMdBaselineInputPreparer(
                FilesystemAgentsMdSource(config.project.root)
            ),
            revision,
        )
    elif baseline_identity is BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES:
        assert manifest_path is not None
        input_preparer = ManualFilesBaselineInputProvider(
            DeterministicManualFilesBaselineInputPreparer(
                FilesystemManualSelectedFileSource(config.project.root)
            ),
            ExplicitPathManualFileSelectionManifestLoader().load(manifest_path),
            revision,
        )
    else:
        assert plan_path is not None
        assert tokenizer_path is not None
        snapshot = SQLiteArtifactIndex(config.storage.path).load_latest_completed_scan(
            repository.id
        )
        if snapshot is None:
            raise BenchmarkRunPreconditionError(
                "missing_repository_scan",
                "run smc analyze for the current repository before the contextual benchmark",
            )
        knowledge_inventory = MarkdownKnowledgeSource(
            project_root=config.project.root,
            locations={
                KnowledgeOrigin.COMPANY: config.knowledge.company,
                KnowledgeOrigin.PROJECT: config.knowledge.project,
                KnowledgeOrigin.STACK: config.knowledge.stack,
            },
        ).load()
        pattern_inventory = YamlPatternSource(
            project_root=config.project.root,
            location=config.patterns,
        ).load()
        context_use_case = DeterministicContextJsonUseCase(
            FilesystemRepositoryContextContentReader(config.project.root),
            Utf8BytesRepositoryContextTokenEstimator(),
            Qwen35ContextJsonTokenEstimator(tokenizer_path),
        )
        input_preparer = SmcContextBaselineInputProvider(
            DeterministicSmcContextBaselineInputPreparer(context_use_case),
            ExplicitPathSmcContextBaselinePlanLoader().load(plan_path),
            repository,
            snapshot,
            knowledge_inventory,
            pattern_inventory,
        )

    return input_preparer


def build_user_prompt_only_human_scoring_sheet(
    root: Path,
) -> UserPromptOnlyHumanScoringSheetProducer:
    """Compose read-only human-sheet production from stored trace evidence."""

    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    benchmark_traces_path = config.storage.benchmark_traces_path
    if not benchmark_traces_path.is_file():
        raise BenchmarkScoringSheetPreconditionError(
            "missing_benchmark_trace_database",
            "run smc init to create and migrate the configured benchmark trace database",
        )
    return UserPromptOnlyHumanScoringSheetProducer(
        UserPromptOnlyTraceSetStorageCoordinator(
            SQLiteUserPromptOnlyTraceSetStore(benchmark_traces_path)
        )
    )


def build_contextual_human_scoring_sheet(
    root: Path,
) -> ContextualHumanScoringSheetProducer:
    """Compose read-only B-D human-sheet production from contextual traces."""

    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    benchmark_traces_path = config.storage.benchmark_traces_path
    if not benchmark_traces_path.is_file():
        raise BenchmarkScoringSheetPreconditionError(
            "missing_benchmark_trace_database",
            "run smc init to create and migrate the configured benchmark trace database",
        )
    return ContextualHumanScoringSheetProducer(
        ContextualTraceSetStorageCoordinator(
            SQLiteContextualTraceSetDocumentStore(benchmark_traces_path)
        )
    )


def build_completed_human_scoring_sheet_json_loader() -> (
    ExplicitPathCompletedHumanScoringSheetJsonLoader
):
    """Build the explicit-path completed human scoring sheet loader."""

    return ExplicitPathCompletedHumanScoringSheetJsonLoader()


def build_contextual_human_scoring_sheet_json_loader() -> (
    ExplicitPathContextualHumanScoringSheetJsonLoader
):
    return ExplicitPathContextualHumanScoringSheetJsonLoader()


def build_user_prompt_only_completed_human_scoring_sheet_submission(
    root: Path,
) -> UserPromptOnlyCompletedHumanScoringSheetSubmissionCoordinator:
    """Compose completed-sheet submission from existing ingestion and storage seams."""

    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    benchmark_traces_path = config.storage.benchmark_traces_path
    if not benchmark_traces_path.is_file():
        raise BenchmarkScoringSheetSubmissionPreconditionError(
            "missing_benchmark_trace_database",
            "run smc init to create and migrate the configured benchmark trace database",
        )
    trace_storage = UserPromptOnlyTraceSetStorageCoordinator(
        SQLiteUserPromptOnlyTraceSetStore(benchmark_traces_path)
    )
    return UserPromptOnlyCompletedHumanScoringSheetSubmissionCoordinator(
        UserPromptOnlyHumanScoringSheetIngestor(trace_storage),
        UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator(
            SQLiteUserPromptOnlyCompletedHumanScoringSheetStore(benchmark_traces_path),
            trace_storage,
        ),
    )


def build_authenticated_human_scoring_sheet_submission(
    root: Path,
) -> AuthenticatedHumanScoringSheetSubmissionCoordinator:
    """Compose local authentication ahead of the unchanged submission chain."""

    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    registry_path = config.benchmark.human_scorer_authentication_registry_path
    if not registry_path.is_file():
        raise BenchmarkAuthenticatedScoringSheetSubmissionPreconditionError(
            "missing_human_scorer_authentication_registry",
            "configure a provisioned local human-scorer authentication registry",
        )
    benchmark_traces_path = config.storage.benchmark_traces_path
    if not benchmark_traces_path.is_file():
        raise BenchmarkAuthenticatedScoringSheetSubmissionPreconditionError(
            "missing_benchmark_trace_database",
            "run smc init to create and migrate the configured benchmark trace database",
        )

    def atomic_submission() -> AtomicAuthenticatedHumanScoringSheetSubmissionCoordinator:
        trace_storage = UserPromptOnlyTraceSetStorageCoordinator(
            SQLiteUserPromptOnlyTraceSetStore(benchmark_traces_path)
        )
        ingestor = UserPromptOnlyHumanScoringSheetIngestor(trace_storage)
        return AtomicAuthenticatedHumanScoringSheetSubmissionCoordinator(
            ingestor,
            AtomicHumanScorerProvenanceStorageCoordinator(
                SQLiteHumanScorerProvenanceStore(benchmark_traces_path),
                ingestor,
            ),
        )

    return AuthenticatedHumanScoringSheetSubmissionCoordinator(
        LocalRegistryHumanScorerAuthenticator(registry_path), atomic_submission
    )


def build_contextual_authenticated_human_scoring_sheet_submission(
    root: Path,
) -> ContextualAuthenticatedHumanScoringSheetSubmissionCoordinator:
    """Compose authenticated atomic B-D completed-sheet submission."""

    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    registry_path = config.benchmark.human_scorer_authentication_registry_path
    if not registry_path.is_file():
        raise BenchmarkAuthenticatedScoringSheetSubmissionPreconditionError(
            "missing_human_scorer_authentication_registry",
            "configure a provisioned local human-scorer authentication registry",
        )
    benchmark_traces_path = config.storage.benchmark_traces_path
    if not benchmark_traces_path.is_file():
        raise BenchmarkAuthenticatedScoringSheetSubmissionPreconditionError(
            "missing_benchmark_trace_database",
            "run smc init to create and migrate the configured benchmark trace database",
        )
    trace_storage = ContextualTraceSetStorageCoordinator(
        SQLiteContextualTraceSetDocumentStore(benchmark_traces_path)
    )
    ingestor = ContextualHumanScoringSheetIngestor(trace_storage)
    storage = ContextualHumanScoringStorageCoordinator(
        SQLiteContextualHumanScoringStore(benchmark_traces_path), ingestor
    )
    return ContextualAuthenticatedHumanScoringSheetSubmissionCoordinator(
        LocalRegistryHumanScorerAuthenticator(registry_path), ingestor, storage
    )


def build_local_human_scorer_authentication_registry_initialization(
    root: Path,
) -> InitializeLocalHumanScorerAuthenticationRegistry:
    """Compose registry initialization without constructing benchmark dependencies."""

    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    return InitializeLocalHumanScorerAuthenticationRegistry(
        FilesystemLocalHumanScorerAuthenticationRegistryInitializer(),
        config.benchmark.human_scorer_authentication_registry_path,
    )


def build_human_scorer_provenance_report(
    root: Path,
) -> HumanScorerProvenanceStorageCoordinator:
    """Compose read-only scorer provenance lookup over the benchmark database."""

    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    benchmark_traces_path = config.storage.benchmark_traces_path
    if not benchmark_traces_path.is_file():
        raise BenchmarkScorerProvenanceReportPreconditionError(
            "missing_benchmark_trace_database",
            "run smc init to create and migrate the configured benchmark trace database",
        )
    trace_storage = UserPromptOnlyTraceSetStorageCoordinator(
        SQLiteUserPromptOnlyTraceSetStore(benchmark_traces_path)
    )
    return HumanScorerProvenanceStorageCoordinator(
        SQLiteHumanScorerProvenanceStore(benchmark_traces_path),
        UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator(
            SQLiteUserPromptOnlyCompletedHumanScoringSheetStore(benchmark_traces_path),
            trace_storage,
        ),
    )


def build_contextual_human_scorer_provenance_report(
    root: Path,
) -> ContextualHumanScoringStorageCoordinator:
    """Compose verified baseline-aware contextual provenance lookup."""

    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    benchmark_traces_path = config.storage.benchmark_traces_path
    if not benchmark_traces_path.is_file():
        raise BenchmarkScorerProvenanceReportPreconditionError(
            "missing_benchmark_trace_database",
            "run smc init to create and migrate the configured benchmark trace database",
        )
    trace_storage = ContextualTraceSetStorageCoordinator(
        SQLiteContextualTraceSetDocumentStore(benchmark_traces_path)
    )
    return ContextualHumanScoringStorageCoordinator(
        SQLiteContextualHumanScoringStore(benchmark_traces_path),
        ContextualHumanScoringSheetIngestor(trace_storage),
    )


def run_read_only_plan(
    root: Path,
    task: str,
    maximum_tokens: int | None,
    maximum_output: int | None,
    *,
    prepare_only: bool = False,
    enable_thinking: bool | None = None,
    evidence_rounds: int | None = None,
    repair_attempts: int | None = None,
    verify_claims: bool | None = None,
) -> dict[str, object]:
    task = task.strip()
    if not task:
        raise PlanningFailure("invalid_request")
    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    repository = GitRepositoryMetadata().describe(config.project.root)
    snapshot = SQLiteArtifactIndex(config.storage.path).load_latest_completed_scan(repository.id)
    if snapshot is None:
        raise ValueError("run smc analyze before planning")
    endpoint = config.benchmark.runner
    planning = config.planning
    maximum_tokens = planning.maximum_tokens if maximum_tokens is None else maximum_tokens
    maximum_output = planning.maximum_output if maximum_output is None else maximum_output
    evidence_rounds = planning.evidence_rounds if evidence_rounds is None else evidence_rounds
    enable_thinking = planning.thinking if enable_thinking is None else enable_thinking
    verify_claims = planning.verify_claims if verify_claims is None else verify_claims
    knowledge = MarkdownKnowledgeSource(
        project_root=config.project.root,
        locations={
            KnowledgeOrigin.COMPANY: config.knowledge.company,
            KnowledgeOrigin.PROJECT: config.knowledge.project,
            KnowledgeOrigin.STACK: config.knowledge.stack,
        },
    ).load()
    patterns = YamlPatternSource(project_root=config.project.root, location=config.patterns).load()
    embeddings = planning.embeddings if not prepare_only else None
    reranker = planning.reranker if not prepare_only else None
    model = VllmPlanningModel(
        endpoint.base_url,
        endpoint.served_model_id,
        endpoint.request_timeout_ms / 1000,
        enable_thinking=enable_thinking,
        retry_attempts=planning.request_retries,
    )
    planner = ReadOnlyRepositoryPlanner(
        IndexedPlanningSource(config.project.root, snapshot.fingerprints),
        model,
        snapshot.artifacts,
        regions=TreeSitterPlanningRegions() if planning.excerpt_selection == "syntax" else None,
        follow_up_regions=TreeSitterPlanningRegions() if planning.follow_up_declarations else None,
        search=HybridPlanningSearch(
            snapshot.artifacts,
            snapshot.relationships,
            embeddings=VllmEmbeddings(
                embeddings.base_url,
                embeddings.served_model_id,
                embeddings.request_timeout_ms / 1000,
            )
            if embeddings
            else None,
            reranker=VllmReranker(
                reranker.base_url, reranker.served_model_id, reranker.request_timeout_ms / 1000
            )
            if reranker
            else None,
        )
        if planning.retrieval == "hybrid"
        else None,
        knowledge=planning_knowledge(
            task,
            knowledge,
            patterns,
            task_intents=planning.task_intents,
            stack_versions=planning.stack_versions,
            as_of=date.today(),
        ),
        tool_limits=planning.tool_limits,
    )
    result = planner.plan(
        task,
        maximum_tokens,
        maximum_output,
        prepare_only=prepare_only,
        evidence_rounds=evidence_rounds,
        repair_attempts=planning.repair_attempts if repair_attempts is None else repair_attempts,
        verify_claims=verify_claims,
    )
    result.update(
        {
            "repository_id": repository.id,
            "scan_id": snapshot.scan.id,
            "served_model": endpoint.served_model_id,
            "enable_thinking": enable_thinking,
            "transport_events": model.transport_events,
        }
    )
    if planning.persist_sessions and not prepare_only:
        result["session_id"] = save_planning_session(
            SQLiteRuntimeSessions(config.project.root),
            task,
            result,
        )
    return result


def build_runtime_sessions(root: Path) -> SQLiteRuntimeSessions:
    config = YamlConfigLoader().load(root.resolve(strict=True) / ".smc/config.yaml")
    return SQLiteRuntimeSessions(config.project.root)


def build_controlled_execution(root: Path) -> ControlledExecution:
    config = YamlConfigLoader().load(root.resolve(strict=True) / ".smc/config.yaml")
    return ControlledExecution(
        GitPatchWorkspace(config.project.root, config.execution),
        SQLiteRuntimeSessions(config.project.root),
        enabled=config.execution.enabled,
    )


def prepare_execution(
    root: Path,
    task: str,
    paths: tuple[str, ...],
    *,
    proposal_path: Path | None = None,
    maximum_tokens: int = 32768,
    maximum_output: int = 8192,
) -> RuntimeSession:
    config = YamlConfigLoader().load(root.resolve(strict=True) / ".smc/config.yaml")
    workspace = GitPatchWorkspace(config.project.root, config.execution)
    if not 1 <= len(paths) <= 8 or len(set(path.casefold() for path in paths)) != len(paths):
        raise PatchFailure("invalid_patch_scope")
    with workspace.exclusive():
        workspace.identity()
        if GitRepositoryMetadata.working_tree_is_clean(config.project.root) is not True:
            raise PatchFailure("clean_worktree_required")
        originals = {path: workspace.read(path) for path in paths}
    if proposal_path is not None:
        with proposal_path.open("rb") as stream:
            data = stream.read(8_000_001)
        if len(data) > 8_000_000:
            raise PatchFailure("patch_proposal_too_large")
        proposal = ModelPatchProposal.model_validate_json(data)
        patch = prepare_controlled_patch(workspace, task, originals, proposal)
        generation: dict[str, object] = {"kind": "imported"}
    else:
        source = IndexedPlanningSource(config.project.root, ())
        instructions = source.instructions(paths)
        endpoint = config.benchmark.runner
        patch, generation = generate_controlled_patch(
            workspace,
            VllmPatchModel(
                endpoint.base_url, endpoint.served_model_id, endpoint.request_timeout_ms / 1000
            ),
            task,
            originals,
            instructions,
            maximum_tokens=maximum_tokens,
            maximum_output=maximum_output,
        )
        if source.instructions(paths) != instructions:
            raise PatchFailure("project_instructions_changed")
        generation["served_model"] = endpoint.served_model_id
        generation["schema_constraints"] = "string_lengths_validated_locally"
    return ControlledExecution(
        workspace,
        SQLiteRuntimeSessions(config.project.root),
        enabled=config.execution.enabled,
    ).prepare(patch, generation=generation)


def build_runtime_tools(
    root: Path,
    phase: ToolPhase,
    *,
    repository_only: bool = False,
    limits: ToolLimits | None = None,
    verification_workspace: Path | None = None,
) -> ToolGovernor:
    config = YamlConfigLoader().load(root.resolve(strict=True) / ".smc/config.yaml")
    if repository_only and config.project.root.resolve() != root.resolve(strict=True):
        raise ValueError("approved_repository_root_mismatch")
    repository = GitRepositoryMetadata().describe(config.project.root)
    snapshot = SQLiteArtifactIndex(config.storage.path).load_latest_completed_scan(repository.id)
    if snapshot is None:
        raise ValueError("scan_required")
    knowledge = MarkdownKnowledgeSource(
        project_root=config.project.root,
        locations={
            KnowledgeOrigin.COMPANY: config.knowledge.company,
            KnowledgeOrigin.PROJECT: config.knowledge.project,
            KnowledgeOrigin.STACK: config.knowledge.stack,
        },
    ).load()
    patterns = YamlPatternSource(project_root=config.project.root, location=config.patterns).load()
    from smc.adapters.filesystem.guarded_planning_source import GuardedPlanningSource

    tools = RepositoryTools(
        (GuardedPlanningSource if repository_only else IndexedPlanningSource)(
            config.project.root, snapshot.fingerprints
        ),
        snapshot.artifacts,
        snapshot.relationships,
        knowledge,
        patterns,
        verify_metadata=repository_only,
    )
    external = tuple(
        McpReadTool(
            item.endpoint, item.remote_name, timeout_seconds=item.timeout_seconds
        ).definition(item.local_name)
        for item in config.planning.mcp_read_tools
        if not repository_only
    )
    definitions = tools.definitions()
    if repository_only:
        definitions = tuple(
            t
            for t in definitions
            if t.name in {"find_files", "search_code", "read_file", "find_symbol", "inspect_graph"}
        )
    if verification_workspace is not None:
        if not repository_only:
            raise ValueError("verification_requires_experimental_repository_tools")
        from smc.adapters.runners.experimental_verification_tool import verification_tool

        verification_config = YamlConfigLoader().load(
            verification_workspace.resolve(strict=True) / ".smc/config.yaml"
        )
        if verification_config.project.root.resolve() != verification_workspace.resolve(
            strict=True
        ):
            raise ValueError("verification_workspace_root_mismatch")
        definitions = (
            *definitions,
            verification_tool(verification_workspace, verification_config.execution),
        )
    return ToolGovernor(
        (*definitions, *external), phase=phase, limits=limits or config.planning.tool_limits
    )


def build_benchmark_metrics_comparison(root: Path) -> BenchmarkMetricsComparer:
    return BenchmarkMetricsComparer(build_benchmark_metrics_report(root))


def build_benchmark_metrics_report(root: Path) -> BenchmarkMetricsReportProducer:
    """Compose read-only automated metrics without opening a model connection."""

    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    database = config.storage.benchmark_traces_path
    if not database.is_file():
        raise BenchmarkHumanScoringReportPreconditionError(
            "missing_benchmark_trace_database",
            "run smc init to create and migrate the configured benchmark trace database",
        )
    return BenchmarkMetricsReportProducer(
        UserPromptOnlyTraceSetStorageCoordinator(SQLiteUserPromptOnlyTraceSetStore(database)),
        ContextualTraceSetStorageCoordinator(SQLiteContextualTraceSetDocumentStore(database)),
    )


def build_user_prompt_only_human_scoring_report(
    root: Path,
) -> UserPromptOnlyHumanScoringReportProducer:
    """Compose read-only reporting from persisted completed human scores."""

    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    benchmark_traces_path = config.storage.benchmark_traces_path
    if not benchmark_traces_path.is_file():
        raise BenchmarkHumanScoringReportPreconditionError(
            "missing_benchmark_trace_database",
            "run smc init to create and migrate the configured benchmark trace database",
        )
    trace_storage = UserPromptOnlyTraceSetStorageCoordinator(
        SQLiteUserPromptOnlyTraceSetStore(benchmark_traces_path)
    )
    return UserPromptOnlyHumanScoringReportProducer(
        UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator(
            SQLiteUserPromptOnlyCompletedHumanScoringSheetStore(benchmark_traces_path),
            trace_storage,
        )
    )


def build_user_prompt_only_human_score_aggregation(
    root: Path,
) -> UserPromptOnlyHumanScoreAggregator:
    """Compose exact read-only aggregation from persisted completed human scores."""

    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    benchmark_traces_path = config.storage.benchmark_traces_path
    if not benchmark_traces_path.is_file():
        raise BenchmarkHumanScoreAggregationPreconditionError(
            "missing_benchmark_trace_database",
            "run smc init to create and migrate the configured benchmark trace database",
        )
    trace_storage = UserPromptOnlyTraceSetStorageCoordinator(
        SQLiteUserPromptOnlyTraceSetStore(benchmark_traces_path)
    )
    return UserPromptOnlyHumanScoreAggregator(
        UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator(
            SQLiteUserPromptOnlyCompletedHumanScoringSheetStore(benchmark_traces_path),
            trace_storage,
        )
    )


def build_contextual_human_scoring_report(
    root: Path,
) -> ContextualHumanScoringReportProducer:
    """Compose score-only contextual reporting through verified storage."""

    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    benchmark_traces_path = config.storage.benchmark_traces_path
    if not benchmark_traces_path.is_file():
        raise BenchmarkHumanScoringReportPreconditionError(
            "missing_benchmark_trace_database",
            "run smc init to create and migrate the configured benchmark trace database",
        )
    trace_storage = ContextualTraceSetStorageCoordinator(
        SQLiteContextualTraceSetDocumentStore(benchmark_traces_path)
    )
    ingestor = ContextualHumanScoringSheetIngestor(trace_storage)
    return ContextualHumanScoringReportProducer(
        ContextualHumanScoringStorageCoordinator(
            SQLiteContextualHumanScoringStore(benchmark_traces_path), ingestor
        )
    )


def build_contextual_human_score_aggregation(root: Path) -> ContextualHumanScoreAggregator:
    """Compose exact contextual aggregation through verified storage."""

    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    benchmark_traces_path = config.storage.benchmark_traces_path
    if not benchmark_traces_path.is_file():
        raise BenchmarkHumanScoreAggregationPreconditionError(
            "missing_benchmark_trace_database",
            "run smc init to create and migrate the configured benchmark trace database",
        )
    trace_storage = ContextualTraceSetStorageCoordinator(
        SQLiteContextualTraceSetDocumentStore(benchmark_traces_path)
    )
    ingestor = ContextualHumanScoringSheetIngestor(trace_storage)
    return ContextualHumanScoreAggregator(
        ContextualHumanScoringStorageCoordinator(
            SQLiteContextualHumanScoringStore(benchmark_traces_path), ingestor
        )
    )


def build_user_prompt_only_human_score_comparison(
    root: Path,
) -> UserPromptOnlyHumanScoreComparator:
    """Compose exact read-only comparison from persisted completed human scores."""

    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    benchmark_traces_path = config.storage.benchmark_traces_path
    if not benchmark_traces_path.is_file():
        raise BenchmarkHumanScoreComparisonPreconditionError(
            "missing_benchmark_trace_database",
            "run smc init to create and migrate the configured benchmark trace database",
        )
    trace_storage = UserPromptOnlyTraceSetStorageCoordinator(
        SQLiteUserPromptOnlyTraceSetStore(benchmark_traces_path)
    )
    return UserPromptOnlyHumanScoreComparator(
        UserPromptOnlyHumanScoreAggregator(
            UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator(
                SQLiteUserPromptOnlyCompletedHumanScoringSheetStore(benchmark_traces_path),
                trace_storage,
            )
        )
    )


def build_user_prompt_only_human_score_comparison_report(
    root: Path,
) -> UserPromptOnlyHumanScoreComparisonReportProducer:
    """Compose reporting over one exact persisted human-score comparison."""

    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    benchmark_traces_path = config.storage.benchmark_traces_path
    if not benchmark_traces_path.is_file():
        raise BenchmarkHumanScoreComparisonReportPreconditionError(
            "missing_benchmark_trace_database",
            "run smc init to create and migrate the configured benchmark trace database",
        )
    trace_storage = UserPromptOnlyTraceSetStorageCoordinator(
        SQLiteUserPromptOnlyTraceSetStore(benchmark_traces_path)
    )
    aggregator = UserPromptOnlyHumanScoreAggregator(
        UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator(
            SQLiteUserPromptOnlyCompletedHumanScoringSheetStore(benchmark_traces_path),
            trace_storage,
        )
    )
    return UserPromptOnlyHumanScoreComparisonReportProducer(
        UserPromptOnlyHumanScoreComparator(aggregator)
    )


def build_cross_baseline_human_score_comparison(
    root: Path,
) -> CrossBaselineHumanScoreComparator:
    """Compose exact comparison across distinct baseline namespaces."""

    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    benchmark_traces_path = config.storage.benchmark_traces_path
    if not benchmark_traces_path.is_file():
        raise BenchmarkHumanScoreComparisonPreconditionError(
            "missing_benchmark_trace_database",
            "run smc init to create and migrate the configured benchmark trace database",
        )
    user_trace_storage = UserPromptOnlyTraceSetStorageCoordinator(
        SQLiteUserPromptOnlyTraceSetStore(benchmark_traces_path)
    )
    contextual_trace_storage = ContextualTraceSetStorageCoordinator(
        SQLiteContextualTraceSetDocumentStore(benchmark_traces_path)
    )
    contextual_ingestor = ContextualHumanScoringSheetIngestor(contextual_trace_storage)
    return CrossBaselineHumanScoreComparator(
        UserPromptOnlyHumanScoreAggregator(
            UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator(
                SQLiteUserPromptOnlyCompletedHumanScoringSheetStore(benchmark_traces_path),
                user_trace_storage,
            )
        ),
        ContextualHumanScoreAggregator(
            ContextualHumanScoringStorageCoordinator(
                SQLiteContextualHumanScoringStore(benchmark_traces_path),
                contextual_ingestor,
            )
        ),
    )


def build_cross_baseline_human_score_comparison_report(
    root: Path,
) -> CrossBaselineHumanScoreComparisonReportProducer:
    """Compose deterministic reporting over cross-baseline comparison."""

    try:
        comparator = build_cross_baseline_human_score_comparison(root)
    except BenchmarkHumanScoreComparisonPreconditionError as error:
        raise BenchmarkHumanScoreComparisonReportPreconditionError(error.code, str(error)) from None
    return CrossBaselineHumanScoreComparisonReportProducer(comparator)


def run_context_json_use_case(
    root: Path,
    *,
    task_text: str,
    tokenizer_json_path: Path,
    task_intents: tuple[str, ...],
    project_stack_versions: tuple[ProjectStackVersion, ...],
    maximum_included_candidates: int,
    maximum_tokens: int,
    model_output_reserve_tokens: int,
    known_feature_modules: tuple[str, ...] = (),
) -> ContextJsonBudgetResponseResult:
    """Run the existing JSON use case with production local dependencies."""

    requested_root = root.resolve(strict=True)
    config = YamlConfigLoader().load(requested_root / ".smc/config.yaml")
    repository = GitRepositoryMetadata().describe(config.project.root)
    snapshot = SQLiteArtifactIndex(config.storage.path).load_latest_completed_scan(repository.id)
    if snapshot is None:
        raise RuntimeError("a completed repository scan is required for JSON context production")

    knowledge_inventory = MarkdownKnowledgeSource(
        project_root=config.project.root,
        locations={
            KnowledgeOrigin.COMPANY: config.knowledge.company,
            KnowledgeOrigin.PROJECT: config.knowledge.project,
            KnowledgeOrigin.STACK: config.knowledge.stack,
        },
    ).load()
    pattern_inventory = YamlPatternSource(
        project_root=config.project.root,
        location=config.patterns,
    ).load()
    use_case = DeterministicContextJsonUseCase(
        FilesystemRepositoryContextContentReader(config.project.root),
        Utf8BytesRepositoryContextTokenEstimator(),
        Qwen35ContextJsonTokenEstimator(tokenizer_json_path),
    )
    return use_case.run(
        RunContextJsonUseCaseRequest(
            task_text=task_text,
            artifacts=snapshot.artifacts,
            known_feature_modules=known_feature_modules,
            maximum_included_candidates=maximum_included_candidates,
            maximum_tokens=maximum_tokens,
            model_output_reserve_tokens=model_output_reserve_tokens,
            knowledge_inventory=knowledge_inventory,
            pattern_inventory=pattern_inventory,
            task_intents=task_intents,
            project_stack_versions=project_stack_versions,
        )
    )
