import logging
from pathlib import Path
from typing import Annotated

import typer

from smc import __version__
from smc.application.dto import DiagnosticFailureKind
from smc.application.execute_and_store_contextual_baseline_suite import (
    ContextualBaselineRunResult,
)
from smc.application.execute_user_prompt_only_suite import UserPromptOnlySuiteExecutionResult
from smc.application.plan_repository_task import PlanningFailure
from smc.application.propose_pattern import ProposePatternRequest
from smc.application.store_contextual_human_scoring import (
    GetContextualCompletedHumanScoringSheetRequest,
)
from smc.bootstrap import (
    build_analyze_repository,
    build_authenticated_human_scoring_sheet_submission,
    build_benchmark_metrics_comparison,
    build_benchmark_metrics_report,
    build_benchmark_suite_json_loader,
    build_completed_human_scoring_sheet_json_loader,
    build_contextual_authenticated_human_scoring_sheet_submission,
    build_contextual_benchmark_run,
    build_contextual_human_score_aggregation,
    build_contextual_human_scorer_provenance_report,
    build_contextual_human_scoring_report,
    build_contextual_human_scoring_sheet,
    build_contextual_human_scoring_sheet_json_loader,
    build_cross_baseline_human_score_comparison,
    build_cross_baseline_human_score_comparison_report,
    build_diagnose_project,
    build_human_scorer_provenance_report,
    build_initialize_project,
    build_list_knowledge,
    build_list_patterns,
    build_local_human_scorer_authentication_registry_initialization,
    build_propose_pattern,
    build_user_prompt_only_benchmark_run,
    build_user_prompt_only_completed_human_scoring_sheet_submission,
    build_user_prompt_only_human_score_aggregation,
    build_user_prompt_only_human_score_comparison,
    build_user_prompt_only_human_score_comparison_report,
    build_user_prompt_only_human_scoring_report,
    build_user_prompt_only_human_scoring_sheet,
    build_validate_knowledge,
    build_validate_patterns,
    run_context_json_use_case,
    run_read_only_plan,
)
from smc.cli.benchmark_preflight import benchmark_preflight_command
from smc.cli.errors import ExitCode
from smc.cli.execution import execute_task, patches_app
from smc.cli.output import OutputFormat, OutputWriter
from smc.cli.runtime import review_session, sessions_app, tools_app
from smc.domain.benchmark_metrics_comparison import BenchmarkMetricsComparisonFailure
from smc.domain.benchmark_metrics_report import BenchmarkMetricsReportFailure
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingFailure
from smc.domain.benchmark_suite_json_loading import (
    BenchmarkSuiteJsonLoadFailure,
    BenchmarkSuiteJsonLoadSuccess,
)
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationFailure
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.context_json_accounting import (
    ContextJsonTokenAccounting,
    ContextJsonTokenEstimationFailure,
)
from smc.domain.context_json_budget_response import ContextJsonBudgetExceededFailure
from smc.domain.context_patterns import ProjectStackVersion
from smc.domain.contextual_human_score_aggregation import ContextualHumanScoreAggregation
from smc.domain.contextual_human_scoring_report import ContextualHumanScoringReport
from smc.domain.contextual_human_scoring_sheet import ContextualHumanScoringSheetJsonDocument
from smc.domain.contextual_human_scoring_storage import (
    ContextualAuthenticatedSubmissionSuccess,
)
from smc.domain.contextual_trace_storage import ContextualTraceSetStored
from smc.domain.cross_baseline_human_score_comparison import (
    CrossBaselineHumanScoreComparison,
)
from smc.domain.cross_baseline_human_score_comparison_report import (
    CrossBaselineHumanScoreComparisonReport,
)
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
    ConfigurationError,
    KnowledgeValidationError,
    PatternProposalInputError,
    PatternProposalRepositoryError,
    PatternValidationError,
)
from smc.domain.human_scorer_authentication import (
    AuthenticatedHumanScoringSheetSubmissionFailure,
    AuthenticatedHumanScoringSheetSubmissionSuccess,
)
from smc.domain.human_scorer_provenance import (
    HumanScorerProvenanceFound,
    HumanScorerProvenanceNotFound,
    HumanScorerProvenanceStorageFailure,
)
from smc.domain.human_scorer_registry_initialization import (
    LocalHumanScorerAuthenticationRegistryInitializationFailure,
)
from smc.domain.pattern import Pattern
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure
from smc.domain.stack import StackDetectionStatus
from smc.domain.user_prompt_only_baseline_input_preparation import (
    UserPromptOnlyBaselineInputPreparationFailure,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_loading import (
    UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailure,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_storage import (
    UserPromptOnlyCompletedHumanScoringSheetNotFound,
    UserPromptOnlyCompletedHumanScoringSheetStorageFailure,
    UserPromptOnlyCompletedHumanScoringSheetStored,
)
from smc.domain.user_prompt_only_human_score_aggregation import (
    UserPromptOnlyHumanScoreAggregation,
    UserPromptOnlyHumanScoreAggregationFailure,
)
from smc.domain.user_prompt_only_human_score_comparison import (
    UserPromptOnlyHumanScoreComparison,
    UserPromptOnlyHumanScoreComparisonFailure,
)
from smc.domain.user_prompt_only_human_score_comparison_report import (
    UserPromptOnlyHumanScoreComparisonReport,
)
from smc.domain.user_prompt_only_human_scoring_report import (
    UserPromptOnlyHumanScoringReport,
    UserPromptOnlyHumanScoringReportFailure,
)
from smc.domain.user_prompt_only_human_scoring_sheet import (
    UserPromptOnlyHumanScoringSheetJsonDocument,
    UserPromptOnlyHumanScoringSheetProductionFailure,
)
from smc.domain.user_prompt_only_human_scoring_sheet_ingestion import (
    UserPromptOnlyHumanScoringSheetIngestionFailure,
    UserPromptOnlyHumanScoringSheetJsonDecodingFailure,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    UserPromptOnlyRunSpecificationFailure,
)
from smc.domain.user_prompt_only_suite_execution import UserPromptOnlySuiteExecutionFailure
from smc.domain.user_prompt_only_trace_construction import (
    UserPromptOnlyTraceConstructionFailure,
)
from smc.domain.user_prompt_only_trace_storage import (
    UserPromptOnlyTraceSetNotFound,
    UserPromptOnlyTraceSetStored,
    UserPromptOnlyTraceStorageFailure,
)

app = typer.Typer(
    name="smc",
    help="Small Model Coding Runtime",
    no_args_is_help=True,
    pretty_exceptions_enable=False,
)
knowledge_app = typer.Typer(help="Validate repository knowledge.", no_args_is_help=True)
patterns_app = typer.Typer(help="Inspect and validate repository patterns.", no_args_is_help=True)
benchmark_app = typer.Typer(help="Run benchmark suites.", no_args_is_help=True)
benchmark_app.command("preflight")(benchmark_preflight_command)
app.add_typer(knowledge_app, name="knowledge")
app.add_typer(patterns_app, name="patterns")
app.add_typer(benchmark_app, name="benchmark")
app.add_typer(sessions_app, name="sessions")
app.add_typer(tools_app, name="tools")
app.add_typer(patches_app, name="patches")
app.command("execute")(execute_task)
app.command("review")(review_session)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(__version__)
        raise typer.Exit()


@app.callback()
def root(
    context: typer.Context,
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            callback=_version_callback,
            is_eager=True,
            help="Show the SMC version.",
        ),
    ] = False,
    debug: Annotated[
        bool,
        typer.Option("--debug", help="Enable debug logging."),
    ] = False,
) -> None:
    del version
    logging.basicConfig(
        level=logging.DEBUG if debug else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )
    context.ensure_object(dict)
    context.obj["debug"] = debug


@app.command("init")
def init_command(
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat,
        typer.Option("--format", help="Output format."),
    ] = OutputFormat.HUMAN,
) -> None:
    result = build_initialize_project().execute(path)
    payload = {
        "command": "init",
        "root": str(result.root),
        "created": list(result.created),
        "existing": list(result.existing),
    }
    OutputWriter(output_format).write(
        payload,
        f"Initialized SMC in [bold]{result.root}[/bold] "
        f"({len(result.created)} created, {len(result.existing)} existing).",
    )


@app.command("doctor")
def doctor_command(
    context: typer.Context,
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat,
        typer.Option("--format", help="Output format."),
    ] = OutputFormat.HUMAN,
) -> None:
    writer = OutputWriter(output_format)
    try:
        report = build_diagnose_project().execute(path)
    except Exception as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": "doctor", "status": "failed", "error": str(error)},
            f"Diagnostics failed: {error}",
        )
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from None
    payload = {
        "command": "doctor",
        "root": str(report.root),
        "healthy": report.healthy,
        "checks": [
            {
                "name": check.name,
                "status": check.status.value,
                "message": check.message,
                "corrective_action": check.corrective_action,
            }
            for check in report.checks
        ],
    }
    lines = [f"SMC doctor: {'healthy' if report.healthy else 'failed'}"]
    for check in report.checks:
        lines.append(f"- {check.name}: {check.status.value} — {check.message}")
        if check.corrective_action:
            lines.append(f"  Action: {check.corrective_action}")
    writer.write(payload, "\n".join(lines))
    if not report.healthy:
        code = (
            ExitCode.INVALID_CONFIGURATION
            if report.failure_kind is DiagnosticFailureKind.INVALID_CONFIGURATION
            else ExitCode.GENERAL_FAILURE
        )
        raise typer.Exit(code=int(code))


@app.command("analyze")
def analyze_command(
    context: typer.Context,
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat,
        typer.Option("--format", help="Output format."),
    ] = OutputFormat.HUMAN,
) -> None:
    writer = OutputWriter(output_format)
    try:
        result = build_analyze_repository(path).execute()
    except ConfigurationError as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": "analyze", "status": "failed", "error": str(error)},
            f"Analysis failed: {error}",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except Exception as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": "analyze", "status": "failed", "error": str(error)},
            f"Analysis failed: {error}",
        )
        raise typer.Exit(code=int(ExitCode.REPOSITORY_ANALYSIS_FAILURE)) from None

    detected_stacks = [
        stack.stack.value
        for stack in result.stacks
        if stack.status is StackDetectionStatus.DETECTED
    ]
    payload = {
        "command": "analyze",
        "repository_id": result.repository_id,
        "scan_id": result.scan_id,
        "scan_status": result.scan_status.value,
        "detected_stacks": detected_stacks,
        "stacks": [
            {
                "stack": stack.stack.value,
                "status": stack.status.value,
                "reason": stack.reason,
                "evidence_count": len(stack.evidence),
            }
            for stack in result.stacks
        ],
        "artifacts_by_role": result.artifacts_by_role,
        "artifacts_by_quality": result.artifacts_by_quality,
        "artifact_count": sum(result.artifacts_by_role.values()),
        "relationship_count": result.relationship_count,
        "fingerprint_counts": result.fingerprint_counts,
        "fingerprint_count": sum(
            count for decision, count in result.fingerprint_counts.items() if decision != "deleted"
        ),
        "parser_warning_count": len(result.parser_warnings),
        "parser_warnings": [
            {
                "path": warning.path,
                "code": warning.code,
                "message": warning.message,
                "line": warning.line,
                "column": warning.column,
            }
            for warning in result.parser_warnings
        ],
        "skipped_source_count": len(result.skipped_sources),
        "skipped_sources": list(result.skipped_sources),
        "exported_manifest_paths": list(result.exported_manifest_paths),
    }
    lines = [
        f"Analyzed repository {result.repository_id}",
        f"Scan: {result.scan_id} ({result.scan_status.value})",
        f"Stacks: {', '.join(detected_stacks) if detected_stacks else 'none detected'}",
        (
            f"Artifacts: {payload['artifact_count']}; "
            f"relationships: {result.relationship_count}; "
            f"warnings: {len(result.parser_warnings)}; "
            f"skipped: {len(result.skipped_sources)}"
        ),
        "Incremental: "
        + ", ".join(f"{decision}={count}" for decision, count in result.fingerprint_counts.items()),
        "Manifests: " + ", ".join(result.exported_manifest_paths),
    ]
    lines.extend(
        f"Warning {warning.path} [{warning.code}]: {warning.message}"
        for warning in result.parser_warnings
    )
    lines.extend(
        f"Skipped {item['path']} [{item['reason']}]: {item['detail']}"
        for item in result.skipped_sources
    )
    writer.write(payload, "\n".join(lines))


@app.command("plan")
def plan_command(
    context: typer.Context,
    task: Annotated[
        str, typer.Argument(help="Read-only repository investigation or planning task.")
    ],
    project: Annotated[Path, typer.Option("--project")] = Path("."),
    maximum_tokens: Annotated[int | None, typer.Option("--maximum-tokens", min=2)] = None,
    maximum_output: Annotated[int | None, typer.Option("--maximum-output", min=1)] = None,
    evidence_rounds: Annotated[
        int | None,
        typer.Option(
            "--evidence-rounds",
            min=1,
            max=2,
            help="Maximum model rounds, including one optional missing-evidence follow-up.",
        ),
    ] = None,
    repair_attempts: Annotated[
        int | None,
        typer.Option(
            "--repair-attempts",
            min=0,
            max=1,
            help="Maximum answer repairs; defaults to project configuration.",
        ),
    ] = None,
    thinking: Annotated[
        bool | None,
        typer.Option(
            "--thinking/--no-thinking", help="Enable or disable the served model's thinking mode."
        ),
    ] = None,
    verify_claims: Annotated[
        bool | None, typer.Option("--verify-claims/--no-verify-claims")
    ] = None,
    prepare_only: Annotated[
        bool,
        typer.Option("--prepare-only", help="Prepare source context without contacting the model."),
    ] = False,
    output: Annotated[
        Path | None,
        typer.Option("--output", help="Write the complete result to a new UTF-8 JSON file."),
    ] = None,
    output_format: Annotated[OutputFormat, typer.Option("--format")] = OutputFormat.HUMAN,
) -> None:
    """Gather indexed source evidence and ask the configured local model for a read-only plan."""
    writer = OutputWriter(output_format)
    if output is not None and (output.exists() or output.is_symlink()):
        writer.write(
            {"command": "plan", "status": "failed", "reason": "output_exists"},
            "Output already exists; choose a new filename.",
        )
        raise typer.Exit(code=2)
    try:
        result = run_read_only_plan(
            project,
            task,
            maximum_tokens,
            maximum_output,
            prepare_only=prepare_only,
            enable_thinking=thinking,
            evidence_rounds=evidence_rounds,
            repair_attempts=repair_attempts,
            verify_claims=verify_claims,
        )
    except PlanningFailure as error:
        actions = {
            "invalid_request": "Provide a task; reserve fewer output tokens than the window.",
            "no_source_evidence": "Include code identifiers and check the repository scan.",
            "context_budget_exceeded": "Increase the context budget or reduce the output reserve.",
            "server_unavailable": "Check the Qwen server address, process and network/VPN.",
            "server_timeout": "The model request timed out; check server load and request timeout.",
            "server_rejected": "The server rejected the request; check model and schema support.",
            "server_busy": "The server is busy or temporarily unavailable; try again later.",
            "invalid_server_response": "Check vLLM tokenization and chat-completion support.",
            "source_changed": "Run smc analyze again; indexed source content has changed.",
            "source_unavailable": "Check source access, UTF-8 encoding and path boundaries.",
            "retrieval_failed": "Check retrieval service configuration and tool-call limits.",
        }
        writer.write(
            {
                "command": "plan",
                "status": "failed",
                "reason": error.reason,
                "corrective_action": actions[error.reason],
                **(
                    {"transport_events": list(error.transport_events)}
                    if error.transport_events
                    else {}
                ),
            },
            actions[error.reason],
        )
        raise typer.Exit(code=1) from None
    except Exception:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": "plan", "status": "failed", "reason": "planning_failed"},
            "Planning failed. Check the scan, configured server and token budget; "
            "use --debug for local diagnostics.",
        )
        raise typer.Exit(code=1) from None
    status = "prepared" if prepare_only else "completed" if result["complete"] else "incomplete"
    payload = {"command": "plan", "status": status, "plan": result}
    if output is not None:
        import json

        try:
            with output.open("x", encoding="utf-8", newline="\n") as destination:
                destination.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
        except OSError:
            writer.write(
                {**payload, "output_error": "output_unavailable"},
                "The result could not be saved. The JSON output retains the result.",
                literal=True,
            )
            raise typer.Exit(code=1) from None
    selected_evidence = result["selected_evidence"]
    assert isinstance(selected_evidence, list)
    message = (
        f"Prepared {len(selected_evidence)} source files. "
        "Model not contacted; token budget not yet checked."
        if prepare_only
        else str(result["answer"])
        + ("\n[This plan is incomplete.]" if not result["complete"] else "")
    )
    if not prepare_only and result.get("incomplete_reason") == "answer_validation_failed":
        message = (
            "The model answer failed schema or source-citation validation. "
            "Inspect raw_answer and answer_validation in the JSON result; "
            "no validated plan is available."
        )
    if not prepare_only and result.get("incomplete_reason") == "output_truncated":
        message = "The model answer reached the output limit; this plan is incomplete."
    if not prepare_only and result.get("incomplete_reason") == "generation_budget_exhausted":
        message = (
            "Qwen exhausted the output budget before producing a final answer. "
            "Increase --maximum-output and the total window, or use --no-thinking."
        )
    writer.write(payload, message, literal=True)
    if not prepare_only and not result["complete"]:
        raise typer.Exit(code=1)


@app.command("context")
def context_command(
    context: typer.Context,
    task: Annotated[str, typer.Argument(help="Task text to build context for.")],
    tokenizer: Annotated[
        Path,
        typer.Option("--tokenizer", help="Absolute or project-relative tokenizer.json path."),
    ],
    project: Annotated[
        Path,
        typer.Option("--project", help="Repository root."),
    ] = Path("."),
    intents: Annotated[
        list[str] | None,
        typer.Option("--intent", help="Repeatable explicit task intent."),
    ] = None,
    stack_versions: Annotated[
        list[str] | None,
        typer.Option("--stack-version", help="Repeatable project stack version as NAME=VERSION."),
    ] = None,
    known_feature_modules: Annotated[
        list[str] | None,
        typer.Option("--feature-module", help="Repeatable known feature module."),
    ] = None,
    maximum_included_candidates: Annotated[
        int,
        typer.Option("--maximum-candidates", min=1, help="Maximum lexical candidates."),
    ] = 5,
    maximum_tokens: Annotated[
        int,
        typer.Option("--maximum-tokens", min=1, help="Complete model token window."),
    ] = 10_000,
    model_output_reserve_tokens: Annotated[
        int,
        typer.Option("--output-reserve-tokens", min=0, help="Reserved model-output tokens."),
    ] = 3_000,
) -> None:
    """Render one transient, independently budgeted canonical JSON context."""

    try:
        if not intents:
            raise ValueError("at least one --intent is required")
        if not stack_versions:
            raise ValueError("at least one --stack-version is required")
        parsed_stack_versions = tuple(
            _parse_project_stack_version(value) for value in stack_versions
        )
        tokenizer_path = tokenizer if tokenizer.is_absolute() else project / tokenizer
        result = run_context_json_use_case(
            project,
            task_text=task,
            tokenizer_json_path=tokenizer_path.resolve(),
            task_intents=tuple(intents),
            project_stack_versions=parsed_stack_versions,
            maximum_included_candidates=maximum_included_candidates,
            maximum_tokens=maximum_tokens,
            model_output_reserve_tokens=model_output_reserve_tokens,
            known_feature_modules=tuple(known_feature_modules or ()),
        )
    except (ConfigurationError, ValueError) as error:
        if context.obj and context.obj.get("debug"):
            raise
        typer.echo(f"Context production failed: {error}", err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except Exception as error:
        if context.obj and context.obj.get("debug"):
            raise
        typer.echo(f"Context production failed: {error}", err=True)
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from None

    if isinstance(result, ContextJsonTokenAccounting):
        typer.echo(result.source_rendered_context.text, nl=False)
        return

    typer.echo(_context_failure_message(result), err=True)
    raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE))


@benchmark_app.command("run")
def benchmark_run_command(
    context: typer.Context,
    run_id: Annotated[
        str,
        typer.Option("--run-id", help="Explicit benchmark suite run ID."),
    ],
    suite: Annotated[
        Path,
        typer.Option(
            "--suite",
            help="Absolute or repository-root-relative canonical benchmark-suite JSON path.",
        ),
    ],
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat,
        typer.Option("--format", help="Output format."),
    ] = OutputFormat.HUMAN,
) -> None:
    """Execute one complete benchmark suite run under the user_prompt_only baseline."""

    writer = OutputWriter(output_format)
    suite_path = suite
    try:
        coordinator = build_user_prompt_only_benchmark_run(path)
        if not suite_path.is_absolute():
            suite_path = path.resolve(strict=True) / suite_path
        load_result = build_benchmark_suite_json_loader().load(suite_path)
        result: BenchmarkSuiteJsonLoadFailure | UserPromptOnlySuiteExecutionResult
        if isinstance(load_result, BenchmarkSuiteJsonLoadSuccess):
            result = coordinator.execute(
                run_id,
                load_result,
                QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
            )
        else:
            result = load_result
    except ConfigurationError as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": "benchmark run", "status": "failed", "error": str(error)},
            f"Benchmark run failed: {error}",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except BenchmarkRunPreconditionError as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "benchmark run",
                "status": "failed",
                "code": error.code,
                "error": str(error),
            },
            f"Benchmark run failed [{error.code}]: {error}",
        )
        raise typer.Exit(code=int(ExitCode.BENCHMARK_RUN_FAILURE)) from None
    except Exception as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": "benchmark run", "status": "failed", "error": str(error)},
            f"Benchmark run failed: {error}",
        )
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from None

    if isinstance(result, UserPromptOnlyTraceSetStored):
        trace_set = result.source_trace_set
        writer.write(
            {
                "command": "benchmark run",
                "status": "stored",
                "run_id": trace_set.run_id,
                "suite_path": str(suite_path),
                "task_count": len(trace_set.traces),
            },
            f"Benchmark run {trace_set.run_id} stored {len(trace_set.traces)} task trace(s).",
        )
        return

    contract, outcome, reason, task_id = _benchmark_run_failure_fields(result)
    writer.write(
        {
            "command": "benchmark run",
            "status": "failed",
            "run_id": run_id,
            "suite_path": str(suite_path),
            "contract": contract,
            "outcome": outcome,
            "reason": reason,
            "task_id": task_id,
        },
        f"Benchmark run failed [{contract}/{reason}]"
        + (f" at task {task_id}." if task_id else "."),
    )
    raise typer.Exit(code=int(ExitCode.BENCHMARK_RUN_FAILURE))


@benchmark_app.command("run-contextual")
def benchmark_run_contextual_command(
    context: typer.Context,
    run_id: Annotated[
        str,
        typer.Option("--run-id", help="Explicit contextual benchmark suite run ID."),
    ],
    suite: Annotated[
        Path,
        typer.Option("--suite", help="Canonical benchmark-suite JSON path."),
    ],
    baseline: Annotated[
        BenchmarkBaselineIdentity,
        typer.Option("--baseline", help="Contextual baseline B, C, or D."),
    ],
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    manifest: Annotated[
        Path | None,
        typer.Option("--manifest", help="Manual-selection manifest path."),
    ] = None,
    plan: Annotated[
        Path | None,
        typer.Option("--plan", help="SMC context baseline plan path."),
    ] = None,
    tokenizer: Annotated[
        Path | None,
        typer.Option("--tokenizer", help="Pinned tokenizer.json path for SMC context."),
    ] = None,
    output_format: Annotated[
        OutputFormat,
        typer.Option("--format", help="Output format."),
    ] = OutputFormat.HUMAN,
) -> None:
    """Execute one complete suite run under contextual baseline B, C, or D."""

    command = "benchmark run-contextual"
    writer = OutputWriter(output_format)
    try:
        root = path.resolve(strict=True)
        suite_path = _project_relative_option(root, suite)
        manifest_path = _project_relative_optional_option(root, manifest)
        plan_path = _project_relative_optional_option(root, plan)
        tokenizer_path = _project_relative_optional_option(root, tokenizer)
        coordinator = build_contextual_benchmark_run(
            root,
            baseline,
            manifest_path=manifest_path,
            plan_path=plan_path,
            tokenizer_path=tokenizer_path,
        )
        load_result = build_benchmark_suite_json_loader().load(suite_path)
        result: BenchmarkSuiteJsonLoadFailure | ContextualBaselineRunResult
        if isinstance(load_result, BenchmarkSuiteJsonLoadSuccess):
            result = coordinator.execute(
                run_id,
                load_result,
                baseline,
                QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
            )
        else:
            result = load_result
    except (ConfigurationError, ValueError):
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "error": "invalid configuration"},
            "Contextual benchmark run failed: invalid configuration.",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except BenchmarkRunPreconditionError as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": command,
                "status": "failed",
                "code": error.code,
                "error": str(error),
            },
            f"Contextual benchmark run failed [{error.code}]: {error}",
        )
        raise typer.Exit(code=int(ExitCode.BENCHMARK_RUN_FAILURE)) from None
    except Exception:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "error": "execution unavailable"},
            "Contextual benchmark run failed: execution unavailable.",
        )
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from None

    if isinstance(result, ContextualTraceSetStored):
        trace_set = result.source_trace_set
        writer.write(
            {
                "command": command,
                "status": "stored",
                "baseline": trace_set.baseline_identity.value,
                "run_id": trace_set.run_id,
                "task_count": len(trace_set.traces),
            },
            (
                f"Contextual benchmark run {trace_set.run_id} stored "
                f"{len(trace_set.traces)} task trace(s) for "
                f"{trace_set.baseline_identity.value}."
            ),
        )
        return

    contract, outcome, reason, task_id = _contextual_benchmark_run_failure_fields(result)
    writer.write(
        {
            "command": command,
            "status": "failed",
            "baseline": baseline.value,
            "run_id": run_id,
            "contract": contract,
            "outcome": outcome,
            "reason": reason,
            "task_id": task_id,
        },
        f"Contextual benchmark run failed [{contract}/{reason}]"
        + (f" at task {task_id}." if task_id else "."),
    )
    raise typer.Exit(code=int(ExitCode.BENCHMARK_RUN_FAILURE))


@benchmark_app.command("scoring-sheet")
def benchmark_scoring_sheet_command(
    context: typer.Context,
    run_id: Annotated[
        str,
        typer.Option("--run-id", help="Stored user-prompt-only benchmark run ID."),
    ],
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
) -> None:
    """Emit one exact editable human scoring sheet for a stored run."""

    try:
        result = build_user_prompt_only_human_scoring_sheet(path).produce(run_id)
    except ConfigurationError as error:
        if context.obj and context.obj.get("debug"):
            raise
        typer.echo(f"Human scoring sheet failed: {error}", err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except BenchmarkScoringSheetPreconditionError as error:
        if context.obj and context.obj.get("debug"):
            raise
        typer.echo(f"Human scoring sheet failed [{error.code}]: {error}", err=True)
        raise typer.Exit(code=int(ExitCode.BENCHMARK_SCORING_SHEET_FAILURE)) from None
    except Exception:
        if context.obj and context.obj.get("debug"):
            raise
        typer.echo("Human scoring sheet failed: unexpected_failure", err=True)
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from None

    if isinstance(result, UserPromptOnlyHumanScoringSheetJsonDocument):
        typer.echo(result.text, nl=False)
        return

    contract, outcome, reason = _benchmark_scoring_sheet_failure_fields(result)
    typer.echo(
        f"Human scoring sheet failed [{contract}/{outcome}/{reason}] for run {run_id}.",
        err=True,
    )
    raise typer.Exit(code=int(ExitCode.BENCHMARK_SCORING_SHEET_FAILURE))


@benchmark_app.command("submit-scoring-sheet")
def benchmark_submit_scoring_sheet_command(
    context: typer.Context,
    sheet: Annotated[
        Path,
        typer.Option(
            "--sheet",
            help="Absolute or repository-root-relative completed scoring-sheet path.",
        ),
    ],
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat,
        typer.Option("--format", help="Output format."),
    ] = OutputFormat.HUMAN,
) -> None:
    """Load, verify, and immutably store one completed human scoring sheet."""

    writer = OutputWriter(output_format)
    sheet_path = sheet
    try:
        coordinator = build_user_prompt_only_completed_human_scoring_sheet_submission(path)
        if not sheet_path.is_absolute():
            sheet_path = path.resolve(strict=True) / sheet_path
        load_result = build_completed_human_scoring_sheet_json_loader().load(sheet_path)
        result = coordinator.submit(load_result)
    except ConfigurationError:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "benchmark submit-scoring-sheet",
                "status": "failed",
                "reason": "invalid_configuration",
            },
            "Human scoring sheet submission failed: invalid_configuration",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except BenchmarkScoringSheetSubmissionPreconditionError as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "benchmark submit-scoring-sheet",
                "status": "failed",
                "code": error.code,
                "corrective_action": str(error),
            },
            f"Human scoring sheet submission failed [{error.code}]: {error}",
        )
        raise typer.Exit(code=int(ExitCode.BENCHMARK_SCORING_SHEET_SUBMISSION_FAILURE)) from None
    except Exception:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "benchmark submit-scoring-sheet",
                "status": "failed",
                "reason": "unexpected_failure",
            },
            "Human scoring sheet submission failed: unexpected_failure",
        )
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from None

    if isinstance(result, UserPromptOnlyCompletedHumanScoringSheetStored):
        completed = result.completed_sheet
        writer.write(
            {
                "command": "benchmark submit-scoring-sheet",
                "status": "stored",
                "run_id": completed.source_trace_set.run_id,
                "sheet_path": str(sheet_path),
                "task_count": len(completed.task_scores),
            },
            (
                f"Human scoring sheet for run {completed.source_trace_set.run_id} stored "
                f"{len(completed.task_scores)} task score(s) from {sheet_path}."
            ),
        )
        return

    contract, outcome, reason, run_id = _benchmark_scoring_sheet_submission_failure_fields(result)
    payload: dict[str, object] = {
        "command": "benchmark submit-scoring-sheet",
        "status": "failed",
        "sheet_path": str(sheet_path),
        "contract": contract,
        "outcome": outcome,
        "reason": reason,
    }
    if run_id is not None:
        payload["run_id"] = run_id
    writer.write(
        payload,
        f"Human scoring sheet submission failed [{contract}/{reason}]"
        + (f" for run {run_id}." if run_id else "."),
    )
    raise typer.Exit(code=int(ExitCode.BENCHMARK_SCORING_SHEET_SUBMISSION_FAILURE))


@benchmark_app.command("scoring-sheet-contextual")
def benchmark_contextual_scoring_sheet_command(
    context: typer.Context,
    baseline: Annotated[
        BenchmarkBaselineIdentity,
        typer.Option("--baseline", help="Contextual baseline B, C, or D."),
    ],
    run_id: Annotated[str, typer.Option("--run-id", help="Stored contextual run ID.")],
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
) -> None:
    """Emit an exact editable human sheet from one contextual trace document."""

    try:
        result = build_contextual_human_scoring_sheet(path).produce(baseline, run_id)
    except (ConfigurationError, ValueError):
        if context.obj and context.obj.get("debug"):
            raise
        typer.echo("Contextual human scoring sheet failed: invalid_configuration", err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except BenchmarkScoringSheetPreconditionError as error:
        if context.obj and context.obj.get("debug"):
            raise
        typer.echo(f"Contextual human scoring sheet failed [{error.code}].", err=True)
        raise typer.Exit(code=int(ExitCode.BENCHMARK_SCORING_SHEET_FAILURE)) from None
    except Exception:
        if context.obj and context.obj.get("debug"):
            raise
        typer.echo("Contextual human scoring sheet failed: unexpected_failure", err=True)
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from None
    if isinstance(result, ContextualHumanScoringSheetJsonDocument):
        typer.echo(result.text, nl=False)
        return
    contract, outcome, reason = _safe_contextual_human_failure_fields(result)
    typer.echo(
        f"Contextual human scoring sheet failed [{contract}/{outcome}/{reason}] "
        f"for {baseline.value} run {run_id}.",
        err=True,
    )
    raise typer.Exit(code=int(ExitCode.BENCHMARK_SCORING_SHEET_FAILURE))


@benchmark_app.command("initialize-human-scorer-registry")
def benchmark_initialize_human_scorer_registry_command(
    context: typer.Context,
    issuer_id: Annotated[
        str,
        typer.Option("--issuer-id", help="Canonical local issuer identifier."),
    ],
    principal_id: Annotated[
        str,
        typer.Option("--principal-id", help="Canonical local principal identifier."),
    ],
    authentication_proof: Annotated[
        Path,
        typer.Option("--authentication-proof", help="Existing authentication proof path."),
    ],
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat,
        typer.Option("--format", help="Output format."),
    ] = OutputFormat.HUMAN,
) -> None:
    """Initialize one new local human-scorer authentication registry."""

    writer = OutputWriter(output_format)
    command = "benchmark initialize-human-scorer-registry"
    try:
        requested_root = path.resolve(strict=True)
        proof_path = authentication_proof
        if not proof_path.is_absolute():
            proof_path = requested_root / proof_path
        coordinator = build_local_human_scorer_authentication_registry_initialization(
            requested_root
        )
        result = coordinator.initialize_configured(issuer_id, principal_id, proof_path)
    except ConfigurationError:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "reason": "invalid_configuration"},
            "Human-scorer registry initialization failed: invalid_configuration",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except Exception:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "reason": "unexpected_failure"},
            "Human-scorer registry initialization failed: unexpected_failure",
        )
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from None

    if isinstance(result, LocalHumanScorerAuthenticationRegistryInitializationFailure):
        writer.write(
            {
                "command": command,
                "status": "failed",
                "contract": result.format_identity.name,
                "outcome": result.outcome.value,
                "reason": result.reason.value,
            },
            (
                "Human-scorer registry initialization failed "
                f"[{result.format_identity.name}/{result.outcome.value}/"
                f"{result.reason.value}]."
            ),
        )
        raise typer.Exit(code=int(ExitCode.BENCHMARK_HUMAN_SCORER_REGISTRY_INITIALIZATION_FAILURE))
    writer.write(
        {"command": command, "status": "initialized"},
        "Human-scorer registry initialized.",
    )


@benchmark_app.command("submit-authenticated-scoring-sheet")
def benchmark_submit_authenticated_scoring_sheet_command(
    context: typer.Context,
    sheet: Annotated[
        Path,
        typer.Option("--sheet", help="Completed scoring-sheet path."),
    ],
    authentication_proof: Annotated[
        Path,
        typer.Option("--authentication-proof", help="Local authentication proof path."),
    ],
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat,
        typer.Option("--format", help="Output format."),
    ] = OutputFormat.HUMAN,
) -> None:
    """Authenticate a scorer, then immutably submit one completed sheet."""

    writer = OutputWriter(output_format)
    sheet_path = sheet
    try:
        requested_root = path.resolve(strict=True)
        if not sheet_path.is_absolute():
            sheet_path = requested_root / sheet_path
        proof_path = authentication_proof
        if not proof_path.is_absolute():
            proof_path = requested_root / proof_path
        coordinator = build_authenticated_human_scoring_sheet_submission(requested_root)
        result = coordinator.submit(
            proof_path,
            lambda: build_completed_human_scoring_sheet_json_loader().load(sheet_path),
        )
    except ConfigurationError:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "benchmark submit-authenticated-scoring-sheet",
                "status": "failed",
                "reason": "invalid_configuration",
            },
            "Authenticated scoring sheet submission failed: invalid_configuration",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except (
        BenchmarkAuthenticatedScoringSheetSubmissionPreconditionError,
        BenchmarkScoringSheetSubmissionPreconditionError,
    ) as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "benchmark submit-authenticated-scoring-sheet",
                "status": "failed",
                "code": error.code,
                "corrective_action": str(error),
            },
            f"Authenticated scoring sheet submission failed [{error.code}]: {error}",
        )
        raise typer.Exit(
            code=int(ExitCode.BENCHMARK_AUTHENTICATED_SCORING_SHEET_SUBMISSION_FAILURE)
        ) from None
    except Exception:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "benchmark submit-authenticated-scoring-sheet",
                "status": "failed",
                "reason": "unexpected_failure",
            },
            "Authenticated scoring sheet submission failed: unexpected_failure",
        )
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from None

    if isinstance(result, AuthenticatedHumanScoringSheetSubmissionSuccess):
        completed = result.stored_result.completed_sheet
        writer.write(
            {
                "command": "benchmark submit-authenticated-scoring-sheet",
                "status": "authenticated",
                "run_id": completed.source_trace_set.run_id,
                "sheet_path": str(sheet_path),
                "task_count": len(completed.task_scores),
            },
            (
                f"Authenticated human scoring sheet for run "
                f"{completed.source_trace_set.run_id} stored "
                f"{len(completed.task_scores)} task score(s) from {sheet_path}."
            ),
        )
        return

    if isinstance(result, AuthenticatedHumanScoringSheetSubmissionFailure):
        writer.write(
            {
                "command": "benchmark submit-authenticated-scoring-sheet",
                "status": "failed",
                "contract": result.format_identity.name,
                "outcome": result.outcome.value,
                "reason": result.reason.value,
            },
            f"Authenticated scoring sheet submission failed [{result.reason.value}].",
        )
    elif not isinstance(result, UserPromptOnlyCompletedHumanScoringSheetStored):
        contract, outcome, reason, run_id = _benchmark_scoring_sheet_submission_failure_fields(
            result
        )
        payload: dict[str, object] = {
            "command": "benchmark submit-authenticated-scoring-sheet",
            "status": "failed",
            "sheet_path": str(sheet_path),
            "contract": contract,
            "outcome": outcome,
            "reason": reason,
        }
        if run_id is not None:
            payload["run_id"] = run_id
        writer.write(
            payload,
            f"Authenticated scoring sheet submission failed [{contract}/{reason}]"
            + (f" for run {run_id}." if run_id else "."),
        )
    else:
        raise RuntimeError("authenticated submission returned an unbound stored result")
    raise typer.Exit(code=int(ExitCode.BENCHMARK_AUTHENTICATED_SCORING_SHEET_SUBMISSION_FAILURE))


@benchmark_app.command("report-scorer-provenance")
def benchmark_report_scorer_provenance_command(
    context: typer.Context,
    run_id: Annotated[
        str,
        typer.Option("--run-id", help="Persisted completed human scoring-sheet run ID."),
    ],
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat,
        typer.Option("--format", help="Output format."),
    ] = OutputFormat.HUMAN,
) -> None:
    """Report the immutable human-scorer provenance for one completed sheet."""

    command = "benchmark report-scorer-provenance"
    writer = OutputWriter(output_format)
    try:
        result = build_human_scorer_provenance_report(path).get(run_id)
    except ConfigurationError:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "reason": "invalid_configuration"},
            "Scorer provenance report failed: invalid_configuration",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except BenchmarkScorerProvenanceReportPreconditionError as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": command,
                "status": "failed",
                "code": error.code,
                "corrective_action": str(error),
            },
            f"Scorer provenance report failed [{error.code}]: {error}",
        )
        raise typer.Exit(code=int(ExitCode.BENCHMARK_SCORER_PROVENANCE_REPORT_FAILURE)) from None
    except Exception:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "reason": "unexpected_failure"},
            "Scorer provenance report failed: unexpected_failure",
        )
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from None

    if isinstance(result, HumanScorerProvenanceFound):
        provenance = result.provenance
        scorer = provenance.scorer_identity
        writer.write(
            {
                "command": command,
                "status": "reported",
                "provenance": {
                    "format_identity": provenance.format_identity.model_dump(mode="json"),
                    "run_id": provenance.run_id,
                    "scorer_identity": scorer.model_dump(mode="json"),
                },
            },
            (
                f"Scorer provenance {provenance.format_identity.name} version "
                f"{provenance.format_identity.version} for run {provenance.run_id}: "
                f"{scorer.format_identity.name} version {scorer.format_identity.version}, "
                f"issuer {scorer.issuer_id}, principal {scorer.principal_id}."
            ),
        )
        return

    if isinstance(result, (HumanScorerProvenanceNotFound, HumanScorerProvenanceStorageFailure)):
        reason = (
            result.outcome.value
            if isinstance(result, HumanScorerProvenanceNotFound)
            else result.reason.value
        )
        writer.write(
            {
                "command": command,
                "status": "failed",
                "contract": result.format_identity.name,
                "outcome": result.outcome.value,
                "reason": reason,
                "run_id": run_id,
            },
            f"Scorer provenance report failed [{result.outcome.value}/{reason}] for run {run_id}.",
        )
        raise typer.Exit(code=int(ExitCode.BENCHMARK_SCORER_PROVENANCE_REPORT_FAILURE))
    raise RuntimeError("scorer provenance report returned an unsupported result")


@benchmark_app.command("submit-authenticated-scoring-sheet-contextual")
def benchmark_submit_authenticated_contextual_scoring_sheet_command(
    context: typer.Context,
    baseline: Annotated[
        BenchmarkBaselineIdentity,
        typer.Option("--baseline", help="Contextual baseline B, C, or D."),
    ],
    sheet: Annotated[Path, typer.Option("--sheet", help="Completed contextual sheet.")],
    authentication_proof: Annotated[
        Path,
        typer.Option("--authentication-proof", help="Local authentication proof path."),
    ],
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat, typer.Option("--format", help="Output format.")
    ] = OutputFormat.HUMAN,
) -> None:
    """Authenticate and atomically store one contextual sheet and provenance."""

    command = "benchmark submit-authenticated-scoring-sheet-contextual"
    writer = OutputWriter(output_format)
    try:
        root = path.resolve(strict=True)
        sheet_path = sheet if sheet.is_absolute() else root / sheet
        proof_path = (
            authentication_proof
            if authentication_proof.is_absolute()
            else (root / authentication_proof)
        )
        coordinator = build_contextual_authenticated_human_scoring_sheet_submission(root)
        result = coordinator.submit(
            baseline,
            proof_path,
            lambda: build_contextual_human_scoring_sheet_json_loader().load(sheet_path),
        )
    except (ConfigurationError, ValueError):
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "reason": "invalid_configuration"},
            "Contextual authenticated scoring submission failed: invalid_configuration",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except BenchmarkAuthenticatedScoringSheetSubmissionPreconditionError as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "code": error.code},
            f"Contextual authenticated scoring submission failed [{error.code}].",
        )
        raise typer.Exit(
            code=int(ExitCode.BENCHMARK_AUTHENTICATED_SCORING_SHEET_SUBMISSION_FAILURE)
        ) from None
    except Exception:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "reason": "unexpected_failure"},
            "Contextual authenticated scoring submission failed: unexpected_failure",
        )
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from None
    if isinstance(result, ContextualAuthenticatedSubmissionSuccess):
        completed = result.stored_result.completed_sheet
        writer.write(
            {
                "command": command,
                "status": "stored",
                "baseline": completed.baseline_identity.value,
                "run_id": completed.source_trace_document.evidence.run_id,
                "task_count": len(completed.task_scores),
            },
            (
                f"Contextual authenticated sheet stored for {completed.baseline_identity.value} "
                f"run {completed.source_trace_document.evidence.run_id} with "
                f"{len(completed.task_scores)} task score(s)."
            ),
        )
        return
    contract, outcome, reason = _safe_contextual_human_failure_fields(result)
    writer.write(
        {
            "command": command,
            "status": "failed",
            "baseline": baseline.value,
            "contract": contract,
            "outcome": outcome,
            "reason": reason,
        },
        f"Contextual authenticated scoring submission failed [{contract}/{reason}].",
    )
    raise typer.Exit(code=int(ExitCode.BENCHMARK_AUTHENTICATED_SCORING_SHEET_SUBMISSION_FAILURE))


@benchmark_app.command("report-scorer-provenance-contextual")
def benchmark_report_contextual_scorer_provenance_command(
    context: typer.Context,
    baseline: Annotated[
        BenchmarkBaselineIdentity,
        typer.Option("--baseline", help="Contextual baseline B, C, or D."),
    ],
    run_id: Annotated[str, typer.Option("--run-id", help="Stored contextual run ID.")],
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat, typer.Option("--format", help="Output format.")
    ] = OutputFormat.HUMAN,
) -> None:
    """Report baseline-aware immutable contextual scorer provenance."""

    command = "benchmark report-scorer-provenance-contextual"
    writer = OutputWriter(output_format)
    try:
        request = GetContextualCompletedHumanScoringSheetRequest(
            baseline_identity=baseline, run_id=run_id
        )
        result = build_contextual_human_scorer_provenance_report(path).get_provenance(request)
    except (ConfigurationError, ValueError):
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "reason": "invalid_configuration"},
            "Contextual scorer provenance report failed: invalid_configuration",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except BenchmarkScorerProvenanceReportPreconditionError as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "code": error.code},
            f"Contextual scorer provenance report failed [{error.code}].",
        )
        raise typer.Exit(code=int(ExitCode.BENCHMARK_SCORER_PROVENANCE_REPORT_FAILURE)) from None
    except Exception:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "reason": "unexpected_failure"},
            "Contextual scorer provenance report failed: unexpected_failure",
        )
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from None
    if isinstance(result, tuple):
        _, provenance = result
        scorer = provenance.scorer_identity
        writer.write(
            {
                "command": command,
                "status": "reported",
                "provenance": {
                    "format_identity": provenance.format_identity.model_dump(mode="json"),
                    "baseline_identity": provenance.baseline_identity.value,
                    "run_id": provenance.run_id,
                    "scorer_identity": scorer.model_dump(mode="json"),
                },
            },
            (
                f"Contextual scorer provenance for {provenance.baseline_identity.value} "
                f"run {provenance.run_id}: issuer {scorer.issuer_id}, "
                f"principal {scorer.principal_id}."
            ),
        )
        return
    contract, outcome, reason = _safe_contextual_human_failure_fields(result)
    writer.write(
        {
            "command": command,
            "status": "failed",
            "baseline": baseline.value,
            "run_id": run_id,
            "contract": contract,
            "outcome": outcome,
            "reason": reason,
        },
        f"Contextual scorer provenance report failed [{contract}/{reason}].",
    )
    raise typer.Exit(code=int(ExitCode.BENCHMARK_SCORER_PROVENANCE_REPORT_FAILURE))


@benchmark_app.command("report")
def benchmark_report_command(
    context: typer.Context,
    run_id: Annotated[
        str,
        typer.Option("--run-id", help="Persisted completed human scoring-sheet run ID."),
    ],
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat,
        typer.Option("--format", help="Output format."),
    ] = OutputFormat.HUMAN,
) -> None:
    """Report exact per-task human scores for one persisted completed sheet."""

    writer = OutputWriter(output_format)
    try:
        result = build_user_prompt_only_human_scoring_report(path).produce(run_id)
    except ConfigurationError:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "benchmark report",
                "status": "failed",
                "reason": "invalid_configuration",
            },
            "Human scoring report failed: invalid_configuration",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except BenchmarkHumanScoringReportPreconditionError as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "benchmark report",
                "status": "failed",
                "code": error.code,
                "corrective_action": str(error),
            },
            f"Human scoring report failed [{error.code}]: {error}",
        )
        raise typer.Exit(code=int(ExitCode.BENCHMARK_HUMAN_SCORING_REPORT_FAILURE)) from None
    except Exception:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "benchmark report",
                "status": "failed",
                "reason": "unexpected_failure",
            },
            "Human scoring report failed: unexpected_failure",
        )
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from None

    if isinstance(result, UserPromptOnlyHumanScoringReport):
        writer.write(
            {
                "command": "benchmark report",
                "status": "reported",
                "report": _human_scoring_report_payload(result),
            },
            _human_scoring_report_message(result),
        )
        return

    contract, outcome, reason = _benchmark_human_scoring_report_failure_fields(result)
    writer.write(
        {
            "command": "benchmark report",
            "status": "failed",
            "contract": contract,
            "outcome": outcome,
            "reason": reason,
            "run_id": run_id,
        },
        f"Human scoring report failed [{contract}/{outcome}/{reason}] for run {run_id}.",
    )
    raise typer.Exit(code=int(ExitCode.BENCHMARK_HUMAN_SCORING_REPORT_FAILURE))


@benchmark_app.command("report-human-scores-contextual")
def benchmark_report_contextual_human_scores_command(
    context: typer.Context,
    baseline: Annotated[
        BenchmarkBaselineIdentity,
        typer.Option("--baseline", help="Contextual baseline B, C, or D."),
    ],
    run_id: Annotated[str, typer.Option("--run-id", help="Stored contextual run ID.")],
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat, typer.Option("--format", help="Output format.")
    ] = OutputFormat.HUMAN,
) -> None:
    """Report exact task-level human scores for one contextual completed sheet."""

    command = "benchmark report-human-scores-contextual"
    writer = OutputWriter(output_format)
    try:
        result = build_contextual_human_scoring_report(path).produce(baseline, run_id)
    except (ConfigurationError, ValueError):
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "reason": "invalid_configuration"},
            "Contextual human scoring report failed: invalid_configuration",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except BenchmarkHumanScoringReportPreconditionError as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": command,
                "status": "failed",
                "code": error.code,
                "corrective_action": str(error),
            },
            f"Contextual human scoring report failed [{error.code}]: {error}",
        )
        raise typer.Exit(code=int(ExitCode.BENCHMARK_HUMAN_SCORING_REPORT_FAILURE)) from None
    except Exception:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "reason": "unexpected_failure"},
            "Contextual human scoring report failed: unexpected_failure",
        )
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from None
    if isinstance(result, ContextualHumanScoringReport):
        writer.write(
            {
                "command": command,
                "status": "reported",
                "report": _contextual_human_scoring_report_payload(result),
            },
            _contextual_human_scoring_report_message(result),
        )
        return
    contract, outcome, reason = _safe_contextual_human_failure_fields(result)
    writer.write(
        {
            "command": command,
            "status": "failed",
            "baseline": baseline.value,
            "contract": contract,
            "outcome": outcome,
            "reason": reason,
        },
        f"Contextual human scoring report failed [{contract}/{outcome}/{reason}].",
    )
    raise typer.Exit(code=int(ExitCode.BENCHMARK_HUMAN_SCORING_REPORT_FAILURE))


@benchmark_app.command("aggregate-human-scores-contextual")
def benchmark_aggregate_contextual_human_scores_command(
    context: typer.Context,
    baseline: Annotated[
        BenchmarkBaselineIdentity,
        typer.Option("--baseline", help="Contextual baseline B, C, or D."),
    ],
    run_id: Annotated[str, typer.Option("--run-id", help="Stored contextual run ID.")],
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat, typer.Option("--format", help="Output format.")
    ] = OutputFormat.HUMAN,
) -> None:
    """Aggregate exact scores for one contextual completed sheet."""

    command = "benchmark aggregate-human-scores-contextual"
    writer = OutputWriter(output_format)
    try:
        result = build_contextual_human_score_aggregation(path).aggregate(baseline, run_id)
    except (ConfigurationError, ValueError):
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "reason": "invalid_configuration"},
            "Contextual human-score aggregation failed: invalid_configuration",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except BenchmarkHumanScoreAggregationPreconditionError as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": command,
                "status": "failed",
                "code": error.code,
                "corrective_action": str(error),
            },
            f"Contextual human-score aggregation failed [{error.code}]: {error}",
        )
        raise typer.Exit(code=int(ExitCode.BENCHMARK_HUMAN_SCORE_AGGREGATION_FAILURE)) from None
    except Exception:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "reason": "unexpected_failure"},
            "Contextual human-score aggregation failed: unexpected_failure",
        )
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from None
    if isinstance(result, ContextualHumanScoreAggregation):
        writer.write(
            {
                "command": command,
                "status": "aggregated",
                "aggregation": _contextual_human_score_aggregation_payload(result),
            },
            _contextual_human_score_aggregation_message(result),
        )
        return
    contract, outcome, reason = _safe_contextual_human_failure_fields(result)
    writer.write(
        {
            "command": command,
            "status": "failed",
            "baseline": baseline.value,
            "contract": contract,
            "outcome": outcome,
            "reason": reason,
        },
        f"Contextual human-score aggregation failed [{contract}/{outcome}/{reason}].",
    )
    raise typer.Exit(code=int(ExitCode.BENCHMARK_HUMAN_SCORE_AGGREGATION_FAILURE))


@benchmark_app.command("aggregate-human-scores")
def benchmark_aggregate_human_scores_command(
    context: typer.Context,
    run_id: Annotated[
        str,
        typer.Option("--run-id", help="Persisted completed human scoring-sheet run ID."),
    ],
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat,
        typer.Option("--format", help="Output format."),
    ] = OutputFormat.HUMAN,
) -> None:
    """Aggregate exact human scores for one persisted completed sheet."""

    writer = OutputWriter(output_format)
    try:
        result = build_user_prompt_only_human_score_aggregation(path).aggregate(run_id)
    except ConfigurationError:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "benchmark aggregate-human-scores",
                "status": "failed",
                "reason": "invalid_configuration",
            },
            "Human-score aggregation failed: invalid_configuration",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except BenchmarkHumanScoreAggregationPreconditionError as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "benchmark aggregate-human-scores",
                "status": "failed",
                "code": error.code,
                "corrective_action": str(error),
            },
            f"Human-score aggregation failed [{error.code}]: {error}",
        )
        raise typer.Exit(code=int(ExitCode.BENCHMARK_HUMAN_SCORE_AGGREGATION_FAILURE)) from None
    except Exception:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "benchmark aggregate-human-scores",
                "status": "failed",
                "reason": "unexpected_failure",
            },
            "Human-score aggregation failed: unexpected_failure",
        )
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from None

    if isinstance(result, UserPromptOnlyHumanScoreAggregation):
        writer.write(
            {
                "command": "benchmark aggregate-human-scores",
                "status": "aggregated",
                "aggregation": _human_score_aggregation_payload(result),
            },
            _human_score_aggregation_message(result),
        )
        return

    contract, outcome, reason = _benchmark_human_score_aggregation_failure_fields(result)
    writer.write(
        {
            "command": "benchmark aggregate-human-scores",
            "status": "failed",
            "contract": contract,
            "outcome": outcome,
            "reason": reason,
            "run_id": run_id,
        },
        f"Human-score aggregation failed [{contract}/{outcome}/{reason}] for run {run_id}.",
    )
    raise typer.Exit(code=int(ExitCode.BENCHMARK_HUMAN_SCORE_AGGREGATION_FAILURE))


@benchmark_app.command("compare-human-scores-cross-baseline")
def benchmark_compare_cross_baseline_human_scores_command(
    context: typer.Context,
    reference_baseline: Annotated[BenchmarkBaselineIdentity, typer.Option("--reference-baseline")],
    reference_run_id: Annotated[str, typer.Option("--reference-run-id")],
    candidate_baseline: Annotated[BenchmarkBaselineIdentity, typer.Option("--candidate-baseline")],
    candidate_run_id: Annotated[str, typer.Option("--candidate-run-id")],
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat, typer.Option("--format", help="Output format.")
    ] = OutputFormat.HUMAN,
) -> None:
    """Compare exact human scores across distinct baseline namespaces."""

    command = "benchmark compare-human-scores-cross-baseline"
    writer = OutputWriter(output_format)
    try:
        result = build_cross_baseline_human_score_comparison(path).compare(
            reference_baseline,
            reference_run_id,
            candidate_baseline,
            candidate_run_id,
        )
    except ConfigurationError:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "reason": "invalid_configuration"},
            "Cross-baseline human-score comparison failed: invalid_configuration",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except BenchmarkHumanScoreComparisonPreconditionError as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": command,
                "status": "failed",
                "code": error.code,
                "corrective_action": str(error),
            },
            f"Cross-baseline human-score comparison failed [{error.code}]: {error}",
        )
        raise typer.Exit(code=int(ExitCode.BENCHMARK_HUMAN_SCORE_COMPARISON_FAILURE)) from None
    except Exception:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "reason": "unexpected_failure"},
            "Cross-baseline human-score comparison failed: unexpected_failure",
        )
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from None
    if isinstance(result, CrossBaselineHumanScoreComparison):
        writer.write(
            {
                "command": command,
                "status": "compared",
                "comparison": _cross_baseline_human_score_comparison_payload(result),
            },
            _cross_baseline_human_score_comparison_message(result),
        )
        return
    contract, outcome, reason = _safe_contextual_human_failure_fields(result)
    writer.write(
        {
            "command": command,
            "status": "failed",
            "reference_baseline": reference_baseline.value,
            "candidate_baseline": candidate_baseline.value,
            "contract": contract,
            "outcome": outcome,
            "reason": reason,
        },
        f"Cross-baseline human-score comparison failed [{contract}/{outcome}/{reason}].",
    )
    raise typer.Exit(code=int(ExitCode.BENCHMARK_HUMAN_SCORE_COMPARISON_FAILURE))


@benchmark_app.command("report-human-score-comparison-cross-baseline")
def benchmark_report_cross_baseline_human_score_comparison_command(
    context: typer.Context,
    reference_baseline: Annotated[BenchmarkBaselineIdentity, typer.Option("--reference-baseline")],
    reference_run_id: Annotated[str, typer.Option("--reference-run-id")],
    candidate_baseline: Annotated[BenchmarkBaselineIdentity, typer.Option("--candidate-baseline")],
    candidate_run_id: Annotated[str, typer.Option("--candidate-run-id")],
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat, typer.Option("--format", help="Output format.")
    ] = OutputFormat.HUMAN,
) -> None:
    """Report one exact comparison across distinct baseline namespaces."""

    command = "benchmark report-human-score-comparison-cross-baseline"
    writer = OutputWriter(output_format)
    try:
        result = build_cross_baseline_human_score_comparison_report(path).produce(
            reference_baseline,
            reference_run_id,
            candidate_baseline,
            candidate_run_id,
        )
    except ConfigurationError:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "reason": "invalid_configuration"},
            "Cross-baseline comparison report failed: invalid_configuration",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except BenchmarkHumanScoreComparisonReportPreconditionError as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": command,
                "status": "failed",
                "code": error.code,
                "corrective_action": str(error),
            },
            f"Cross-baseline comparison report failed [{error.code}]: {error}",
        )
        raise typer.Exit(
            code=int(ExitCode.BENCHMARK_HUMAN_SCORE_COMPARISON_REPORT_FAILURE)
        ) from None
    except Exception:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "reason": "unexpected_failure"},
            "Cross-baseline comparison report failed: unexpected_failure",
        )
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from None
    if isinstance(result, CrossBaselineHumanScoreComparisonReport):
        writer.write(
            {
                "command": command,
                "status": "reported",
                "report": _cross_baseline_human_score_comparison_report_payload(result),
            },
            _cross_baseline_human_score_comparison_report_message(result),
        )
        return
    contract, outcome, reason = _safe_contextual_human_failure_fields(result)
    writer.write(
        {
            "command": command,
            "status": "failed",
            "reference_baseline": reference_baseline.value,
            "candidate_baseline": candidate_baseline.value,
            "contract": contract,
            "outcome": outcome,
            "reason": reason,
        },
        f"Cross-baseline comparison report failed [{contract}/{outcome}/{reason}].",
    )
    raise typer.Exit(code=int(ExitCode.BENCHMARK_HUMAN_SCORE_COMPARISON_REPORT_FAILURE))


@benchmark_app.command("compare-metrics")
def benchmark_compare_metrics_command(
    context: typer.Context,
    reference_baseline: Annotated[BenchmarkBaselineIdentity, typer.Option("--reference-baseline")],
    reference_run_id: Annotated[str, typer.Option("--reference-run-id")],
    candidate_baseline: Annotated[BenchmarkBaselineIdentity, typer.Option("--candidate-baseline")],
    candidate_run_id: Annotated[str, typer.Option("--candidate-run-id")],
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat, typer.Option("--format", help="Output format.")
    ] = OutputFormat.HUMAN,
) -> None:
    """Compare exact automated measurements over the same complete benchmark suite."""

    writer = OutputWriter(output_format)
    command = "benchmark compare-metrics"
    try:
        result = build_benchmark_metrics_comparison(path).compare(
            reference_baseline, reference_run_id, candidate_baseline, candidate_run_id
        )
    except ConfigurationError:
        writer.write(
            {"command": command, "status": "failed", "reason": "invalid_configuration"},
            "Benchmark metrics comparison failed: invalid_configuration",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except BenchmarkHumanScoringReportPreconditionError as error:
        writer.write(
            {"command": command, "status": "failed", "reason": error.code},
            f"Benchmark metrics comparison failed: {error.code}",
        )
        raise typer.Exit(code=int(ExitCode.BENCHMARK_METRICS_REPORT_FAILURE)) from None
    except Exception:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "reason": "unexpected_failure"},
            "Benchmark metrics comparison failed: unexpected_failure",
        )
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from None
    if isinstance(result, BenchmarkMetricsComparisonFailure):
        writer.write(
            {"command": command, "status": "failed", **result.model_dump(mode="json")},
            f"Benchmark metrics comparison failed: {result.reason}",
        )
        raise typer.Exit(code=int(ExitCode.BENCHMARK_METRICS_REPORT_FAILURE))
    lines = [
        "Benchmark measurement comparison (candidate minus reference)",
        f"Reference: {result.reference.baseline_identity.value}/{result.reference.run_id}",
        f"Candidate: {result.candidate.baseline_identity.value}/{result.candidate.run_id}",
        f"Additional context UTF-8 bytes: {result.additional_context_utf8_bytes}",
    ]
    payload = result.model_dump(mode="json")
    for name in (
        "elapsed_time_ms",
        "prompt_tokens",
        "generated_tokens",
        "total_tokens",
        "context_estimated_tokens",
    ):
        difference = payload[name]
        value = difference["candidate_minus_reference"]
        lines.append(f"{name}: {value if value is not None else difference['unavailable_reason']}")
    for name in (
        "selected_file_precision",
        "required_artifact_recall",
        "forbidden_artifact_inclusion",
        "required_knowledge_inclusion",
        "approved_pattern_inclusion",
    ):
        ratio = payload[name]
        value = (
            f"{ratio['numerator']}/{ratio['denominator']}"
            if ratio["numerator"] is not None
            else ratio["unavailable_reason"]
        )
        lines.append(f"{name}: {value}")
    writer.write(
        {"command": command, "status": "compared", "comparison": payload}, "\n".join(lines)
    )


@benchmark_app.command("report-metrics")
def benchmark_report_metrics_command(
    context: typer.Context,
    baseline: Annotated[BenchmarkBaselineIdentity, typer.Option("--baseline")],
    run_id: Annotated[str, typer.Option("--run-id")],
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat, typer.Option("--format", help="Output format.")
    ] = OutputFormat.HUMAN,
) -> None:
    """Report stored runtime, context-size, and retrieval measurements for any baseline."""

    writer = OutputWriter(output_format)
    command = "benchmark report-metrics"
    try:
        result = build_benchmark_metrics_report(path).produce(baseline, run_id)
    except ConfigurationError:
        writer.write(
            {"command": command, "status": "failed", "reason": "invalid_configuration"},
            "Benchmark metrics report failed: invalid_configuration",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except BenchmarkHumanScoringReportPreconditionError as error:
        writer.write(
            {"command": command, "status": "failed", "reason": error.code},
            f"Benchmark metrics report failed: {error.code}",
        )
        raise typer.Exit(code=int(ExitCode.BENCHMARK_METRICS_REPORT_FAILURE)) from None
    except Exception:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "reason": "unexpected_failure"},
            "Benchmark metrics report failed: unexpected_failure",
        )
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from None
    if isinstance(result, BenchmarkMetricsReportFailure):
        writer.write(
            {"command": command, "status": "failed", "reason": result.reason},
            f"Benchmark metrics report failed: {result.reason}",
        )
        raise typer.Exit(code=int(ExitCode.BENCHMARK_METRICS_REPORT_FAILURE))
    summary = result.summary
    lines = [
        "Benchmark measurements",
        f"Baseline: {result.baseline_identity.value}",
        f"Run: {result.run_id}",
        f"Suite: {result.suite_id}",
        f"Tasks: {summary.task_count}; succeeded: {summary.succeeded_task_count}; "
        f"failed: {summary.failed_task_count}",
        f"Additional context UTF-8 bytes: {summary.additional_context_utf8_bytes}",
    ]
    for label, measurement in (
        ("Elapsed milliseconds", summary.elapsed_time_ms),
        ("API prompt tokens", summary.prompt_tokens),
        ("API generated tokens", summary.generated_tokens),
        ("API total tokens", summary.total_tokens),
        ("Estimated context tokens", summary.context_estimated_tokens),
    ):
        value = str(measurement.total) if measurement.total is not None else "unavailable"
        lines.append(
            f"{label}: {value} ({measurement.observed_task_count}/{summary.task_count} tasks)"
        )
    if summary.retrieval is None:
        lines.append("Retrieval measurements: unavailable (unstructured instruction input)")
    else:
        for name, ratio in summary.retrieval.model_dump().items():
            lines.append(f"{name}: {ratio['numerator_count']}/{ratio['denominator_count']}")
    writer.write(
        {"command": command, "status": "reported", "report": result.model_dump(mode="json")},
        "\n".join(lines),
    )


@benchmark_app.command("compare-human-scores")
def benchmark_compare_human_scores_command(
    context: typer.Context,
    reference_run_id: Annotated[
        str,
        typer.Option("--reference-run-id", help="Reference completed-sheet run ID."),
    ],
    candidate_run_id: Annotated[
        str,
        typer.Option("--candidate-run-id", help="Candidate completed-sheet run ID."),
    ],
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat,
        typer.Option("--format", help="Output format."),
    ] = OutputFormat.HUMAN,
) -> None:
    """Compare exact human scores for two persisted completed sheets."""

    writer = OutputWriter(output_format)
    try:
        result = build_user_prompt_only_human_score_comparison(path).compare(
            reference_run_id,
            candidate_run_id,
        )
    except ConfigurationError:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "benchmark compare-human-scores",
                "status": "failed",
                "reason": "invalid_configuration",
            },
            "Human-score comparison failed: invalid_configuration",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except BenchmarkHumanScoreComparisonPreconditionError as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "benchmark compare-human-scores",
                "status": "failed",
                "code": error.code,
                "corrective_action": str(error),
            },
            f"Human-score comparison failed [{error.code}]: {error}",
        )
        raise typer.Exit(code=int(ExitCode.BENCHMARK_HUMAN_SCORE_COMPARISON_FAILURE)) from None
    except Exception:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "benchmark compare-human-scores",
                "status": "failed",
                "reason": "unexpected_failure",
            },
            "Human-score comparison failed: unexpected_failure",
        )
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from None

    if isinstance(result, UserPromptOnlyHumanScoreComparison):
        writer.write(
            {
                "command": "benchmark compare-human-scores",
                "status": "compared",
                "comparison": _human_score_comparison_payload(result),
            },
            _human_score_comparison_message(result),
        )
        return

    contract, outcome, reason = _benchmark_human_score_comparison_failure_fields(result)
    writer.write(
        {
            "command": "benchmark compare-human-scores",
            "status": "failed",
            "contract": contract,
            "outcome": outcome,
            "reason": reason,
            "reference_run_id": reference_run_id,
            "candidate_run_id": candidate_run_id,
        },
        (
            f"Human-score comparison failed [{contract}/{outcome}/{reason}] for reference "
            f"{reference_run_id} and candidate {candidate_run_id}."
        ),
    )
    raise typer.Exit(code=int(ExitCode.BENCHMARK_HUMAN_SCORE_COMPARISON_FAILURE))


@benchmark_app.command("report-human-score-comparison")
def benchmark_report_human_score_comparison_command(
    context: typer.Context,
    reference_run_id: Annotated[
        str,
        typer.Option("--reference-run-id", help="Reference completed-sheet run ID."),
    ],
    candidate_run_id: Annotated[
        str,
        typer.Option("--candidate-run-id", help="Candidate completed-sheet run ID."),
    ],
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat,
        typer.Option("--format", help="Output format."),
    ] = OutputFormat.HUMAN,
) -> None:
    """Report the accepted exact comparison of two completed human scoring sheets."""

    writer = OutputWriter(output_format)
    command = "benchmark report-human-score-comparison"
    try:
        result = build_user_prompt_only_human_score_comparison_report(path).produce(
            reference_run_id,
            candidate_run_id,
        )
    except ConfigurationError:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "reason": "invalid_configuration"},
            "Human-score comparison report failed: invalid_configuration",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except BenchmarkHumanScoreComparisonReportPreconditionError as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": command,
                "status": "failed",
                "code": error.code,
                "corrective_action": str(error),
            },
            f"Human-score comparison report failed [{error.code}]: {error}",
        )
        raise typer.Exit(
            code=int(ExitCode.BENCHMARK_HUMAN_SCORE_COMPARISON_REPORT_FAILURE)
        ) from None
    except Exception:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {"command": command, "status": "failed", "reason": "unexpected_failure"},
            "Human-score comparison report failed: unexpected_failure",
        )
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from None

    if isinstance(result, UserPromptOnlyHumanScoreComparisonReport):
        writer.write(
            {
                "command": command,
                "status": "reported",
                "report": _human_score_comparison_report_payload(result),
            },
            _human_score_comparison_report_message(result),
        )
        return

    contract, outcome, reason = _benchmark_human_score_comparison_failure_fields(result)
    writer.write(
        {
            "command": command,
            "status": "failed",
            "contract": contract,
            "outcome": outcome,
            "reason": reason,
            "reference_run_id": reference_run_id,
            "candidate_run_id": candidate_run_id,
        },
        (
            f"Human-score comparison report failed [{contract}/{outcome}/{reason}] for "
            f"reference {reference_run_id} and candidate {candidate_run_id}."
        ),
    )
    raise typer.Exit(code=int(ExitCode.BENCHMARK_HUMAN_SCORE_COMPARISON_REPORT_FAILURE))


@knowledge_app.command("validate")
def knowledge_validate_command(
    context: typer.Context,
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat,
        typer.Option("--format", help="Output format."),
    ] = OutputFormat.HUMAN,
) -> None:
    writer = OutputWriter(output_format)
    try:
        result = build_validate_knowledge(path).execute()
    except ConfigurationError as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "knowledge validate",
                "status": "failed",
                "error": str(error),
                "issues": [],
            },
            f"Knowledge validation failed: {error}",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except KnowledgeValidationError as error:
        if context.obj and context.obj.get("debug"):
            raise
        issues = [
            {"path": issue.path, "code": issue.code, "message": issue.message}
            for issue in error.issues
        ]
        lines = ["Knowledge validation failed:"]
        lines.extend(f"- {issue.path} [{issue.code}]: {issue.message}" for issue in error.issues)
        writer.write(
            {
                "command": "knowledge validate",
                "status": "failed",
                "error": str(error),
                "issues": issues,
            },
            "\n".join(lines),
        )
        raise typer.Exit(code=int(ExitCode.KNOWLEDGE_VALIDATION_FAILURE)) from None
    except Exception as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "knowledge validate",
                "status": "failed",
                "error": str(error),
                "issues": [],
            },
            f"Knowledge validation failed: {error}",
        )
        raise typer.Exit(code=int(ExitCode.KNOWLEDGE_VALIDATION_FAILURE)) from None

    payload = {
        "command": "knowledge validate",
        "status": "valid",
        "item_count": len(result.items),
        "counts_by_kind": result.counts_by_kind,
        "counts_by_status": result.counts_by_status,
        "items": [
            {
                "id": item.id,
                "kind": item.kind.value,
                "priority": item.priority.value,
                "status": item.status.value,
                "source": item.source,
            }
            for item in result.items
        ],
    }
    writer.write(
        payload,
        (
            f"Knowledge is valid: {len(result.items)} item(s) loaded from "
            "company, project, and stack locations."
        ),
    )


@knowledge_app.command("list")
def knowledge_list_command(
    context: typer.Context,
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat,
        typer.Option("--format", help="Output format."),
    ] = OutputFormat.HUMAN,
) -> None:
    writer = OutputWriter(output_format)
    try:
        result = build_list_knowledge(path).execute()
    except ConfigurationError as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "knowledge list",
                "status": "failed",
                "error": str(error),
                "issues": [],
            },
            f"Knowledge listing failed: {error}",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except KnowledgeValidationError as error:
        if context.obj and context.obj.get("debug"):
            raise
        issues = [
            {"path": issue.path, "code": issue.code, "message": issue.message}
            for issue in error.issues
        ]
        lines = ["Knowledge listing failed:"]
        lines.extend(f"- {issue.path} [{issue.code}]: {issue.message}" for issue in error.issues)
        writer.write(
            {
                "command": "knowledge list",
                "status": "failed",
                "error": str(error),
                "issues": issues,
            },
            "\n".join(lines),
        )
        raise typer.Exit(code=int(ExitCode.KNOWLEDGE_VALIDATION_FAILURE)) from None
    except Exception as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "knowledge list",
                "status": "failed",
                "error": str(error),
                "issues": [],
            },
            f"Knowledge listing failed: {error}",
        )
        raise typer.Exit(code=int(ExitCode.KNOWLEDGE_VALIDATION_FAILURE)) from None

    payload = {
        "command": "knowledge list",
        "status": "success",
        "item_count": len(result.items),
        "counts_by_kind": result.counts_by_kind,
        "counts_by_status": result.counts_by_status,
        "items": [
            {
                "id": item.id,
                "kind": item.kind.value,
                "priority": item.priority.value,
                "status": item.status.value,
                "source": item.source,
            }
            for item in result.items
        ],
    }
    lines = [f"Knowledge items: {len(result.items)}"]
    lines.extend(
        f"- {item.id} ({item.status.value}): {item.kind.value}, "
        f"{item.priority.value} ({item.source})"
        for item in result.items
    )
    writer.write(payload, "\n".join(lines))


@patterns_app.command("validate")
def patterns_validate_command(
    context: typer.Context,
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat,
        typer.Option("--format", help="Output format."),
    ] = OutputFormat.HUMAN,
) -> None:
    writer = OutputWriter(output_format)
    try:
        result = build_validate_patterns(path).execute()
    except ConfigurationError as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "patterns validate",
                "status": "failed",
                "error": str(error),
                "issues": [],
            },
            f"Pattern validation failed: {error}",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except PatternValidationError as error:
        if context.obj and context.obj.get("debug"):
            raise
        issues = [
            {"path": issue.path, "code": issue.code, "message": issue.message}
            for issue in error.issues
        ]
        lines = ["Pattern validation failed:"]
        lines.extend(f"- {issue.path} [{issue.code}]: {issue.message}" for issue in error.issues)
        writer.write(
            {
                "command": "patterns validate",
                "status": "failed",
                "error": str(error),
                "issues": issues,
            },
            "\n".join(lines),
        )
        raise typer.Exit(code=int(ExitCode.KNOWLEDGE_VALIDATION_FAILURE)) from None
    except Exception as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "patterns validate",
                "status": "failed",
                "error": str(error),
                "issues": [],
            },
            f"Pattern validation failed: {error}",
        )
        raise typer.Exit(code=int(ExitCode.KNOWLEDGE_VALIDATION_FAILURE)) from None

    payload = {
        "command": "patterns validate",
        "status": "valid",
        "pattern_count": len(result.patterns),
        "counts_by_status": result.counts_by_status,
        "patterns": [
            {
                "id": pattern.id,
                "name": pattern.name,
                "status": pattern.status.value,
                "quality": pattern.quality.value,
                "metadata_path": pattern.metadata_path,
                "source_paths": list(pattern.source_paths),
            }
            for pattern in result.patterns
        ],
    }
    writer.write(
        payload,
        f"Patterns are valid: {len(result.patterns)} pattern(s) loaded.",
    )


@patterns_app.command("list")
def patterns_list_command(
    context: typer.Context,
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat,
        typer.Option("--format", help="Output format."),
    ] = OutputFormat.HUMAN,
) -> None:
    writer = OutputWriter(output_format)
    try:
        result = build_list_patterns(path).execute()
    except ConfigurationError as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "patterns list",
                "status": "failed",
                "error": str(error),
                "issues": [],
            },
            f"Pattern listing failed: {error}",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except PatternValidationError as error:
        if context.obj and context.obj.get("debug"):
            raise
        issues = [
            {"path": issue.path, "code": issue.code, "message": issue.message}
            for issue in error.issues
        ]
        lines = ["Pattern listing failed:"]
        lines.extend(f"- {issue.path} [{issue.code}]: {issue.message}" for issue in error.issues)
        writer.write(
            {
                "command": "patterns list",
                "status": "failed",
                "error": str(error),
                "issues": issues,
            },
            "\n".join(lines),
        )
        raise typer.Exit(code=int(ExitCode.KNOWLEDGE_VALIDATION_FAILURE)) from None
    except Exception as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "patterns list",
                "status": "failed",
                "error": str(error),
                "issues": [],
            },
            f"Pattern listing failed: {error}",
        )
        raise typer.Exit(code=int(ExitCode.KNOWLEDGE_VALIDATION_FAILURE)) from None

    payload = {
        "command": "patterns list",
        "status": "success",
        "pattern_count": len(result.patterns),
        "counts_by_status": result.counts_by_status,
        "patterns": [
            {
                "id": pattern.id,
                "name": pattern.name,
                "status": pattern.status.value,
                "quality": pattern.quality.value,
                "metadata_path": pattern.metadata_path,
                "source_paths": list(pattern.source_paths),
            }
            for pattern in result.patterns
        ],
    }
    lines = [f"Patterns: {len(result.patterns)}"]
    lines.extend(
        f"- {pattern.id} ({pattern.status.value}): {pattern.name} ({pattern.metadata_path})"
        for pattern in result.patterns
    )
    writer.write(payload, "\n".join(lines))


@patterns_app.command("propose")
def patterns_propose_command(
    context: typer.Context,
    source: Annotated[Path, typer.Argument(help="Repository-relative source file or directory.")],
    project: Annotated[
        Path,
        typer.Option("--project", help="Repository root."),
    ] = Path("."),
    identifier: Annotated[
        str,
        typer.Option("--id", help="Candidate pattern identifier."),
    ] = "",
    name: Annotated[
        str,
        typer.Option("--name", help="Human-readable pattern name."),
    ] = "",
    stack: Annotated[
        str,
        typer.Option("--stack", help="Primary stack as NAME=CONSTRAINT."),
    ] = "",
    intents: Annotated[
        list[str] | None,
        typer.Option("--intent", help="Repeatable symbolic intent."),
    ] = None,
    constraints: Annotated[
        list[str] | None,
        typer.Option("--constraint", help="Repeatable symbolic constraint."),
    ] = None,
    allowed_copy: Annotated[
        list[str] | None,
        typer.Option("--allow-copy", help="Repeatable permitted copy element."),
    ] = None,
    prohibited_copy: Annotated[
        list[str] | None,
        typer.Option(
            "--prohibit-copy",
            help="Repeatable additional prohibited copy element.",
        ),
    ] = None,
    output_format: Annotated[
        OutputFormat,
        typer.Option("--format", help="Output format."),
    ] = OutputFormat.HUMAN,
) -> None:
    writer = OutputWriter(output_format)
    try:
        stack_name, stack_constraint = _parse_stack_option(stack)
        result = build_propose_pattern(project).execute(
            ProposePatternRequest(
                source_path=source.as_posix(),
                identifier=identifier,
                name=name,
                stack_name=stack_name,
                stack_constraint=stack_constraint,
                intents=tuple(intents or ()),
                constraints=tuple(constraints or ()),
                allowed_copy=tuple(allowed_copy or ()),
                prohibited_copy=tuple(prohibited_copy or ()),
            )
        )
    except (ConfigurationError, PatternProposalInputError) as error:
        if context.obj and context.obj.get("debug"):
            raise
        code = getattr(error, "code", "invalid_configuration")
        writer.write(
            {
                "command": "patterns propose",
                "status": "failed",
                "code": code,
                "error": str(error),
                "issues": [],
            },
            f"Pattern proposal failed [{code}]: {error}",
        )
        raise typer.Exit(code=int(ExitCode.INVALID_CONFIGURATION)) from None
    except PatternProposalRepositoryError as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "patterns propose",
                "status": "failed",
                "code": error.code,
                "error": str(error),
                "issues": [],
            },
            f"Pattern proposal failed [{error.code}]: {error}",
        )
        raise typer.Exit(code=int(ExitCode.REPOSITORY_ANALYSIS_FAILURE)) from None
    except PatternValidationError as error:
        if context.obj and context.obj.get("debug"):
            raise
        issues = [
            {"path": issue.path, "code": issue.code, "message": issue.message}
            for issue in error.issues
        ]
        lines = ["Pattern proposal failed:"]
        lines.extend(f"- {issue.path} [{issue.code}]: {issue.message}" for issue in error.issues)
        writer.write(
            {
                "command": "patterns propose",
                "status": "failed",
                "code": "invalid_pattern_proposal",
                "error": str(error),
                "issues": issues,
            },
            "\n".join(lines),
        )
        raise typer.Exit(code=int(ExitCode.KNOWLEDGE_VALIDATION_FAILURE)) from None
    except Exception as error:
        if context.obj and context.obj.get("debug"):
            raise
        writer.write(
            {
                "command": "patterns propose",
                "status": "failed",
                "code": "unexpected_failure",
                "error": str(error),
                "issues": [],
            },
            f"Pattern proposal failed: {error}",
        )
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from None

    payload = {
        "command": "patterns propose",
        "status": "success",
        "mode": "preview",
        "input": result.input_path,
        "scan_id": result.scan_id,
        "destination": result.destination,
        "proposal": _pattern_metadata(result.pattern),
        "metadata_yaml": result.metadata_yaml,
        "source_files": [
            {"source": item.source, "destination": item.destination} for item in result.source_files
        ],
        "warnings": list(result.warnings),
    }
    lines = [
        "Pattern proposal preview (no files written)",
        f"Input: {result.input_path}",
        f"Scan: {result.scan_id}",
        f"Destination: {result.destination}",
        "Source copies:",
    ]
    lines.extend(f"- {item.source} -> {item.destination}" for item in result.source_files)
    lines.extend(("pattern.yaml:", result.metadata_yaml.rstrip()))
    writer.write(payload, "\n".join(lines))


def _parse_stack_option(value: str) -> tuple[str, str]:
    if "=" not in value:
        raise PatternProposalInputError(
            "invalid_stack_option",
            "--stack must use NAME=CONSTRAINT, for example angular=>=17",
        )
    name, constraint = value.split("=", maxsplit=1)
    if not name or not constraint:
        raise PatternProposalInputError(
            "invalid_stack_option",
            "--stack must contain a non-empty name and compatibility constraint",
        )
    return name, constraint


def _parse_project_stack_version(value: str) -> ProjectStackVersion:
    if "=" not in value:
        raise ValueError("--stack-version must use NAME=VERSION, for example angular=21")
    stack, version = value.split("=", maxsplit=1)
    return ProjectStackVersion(stack=stack, version=version)


def _project_relative_option(root: Path, value: Path) -> Path:
    return value if value.is_absolute() else root / value


def _project_relative_optional_option(root: Path, value: Path | None) -> Path | None:
    return None if value is None else _project_relative_option(root, value)


def _contextual_benchmark_run_failure_fields(
    result: object,
) -> tuple[str, str, str, str | None]:
    """Read only closed reporting vocabulary; never project retained source evidence."""

    contract = "canonical_contextual_benchmark_run"
    for attribute in ("format_identity", "loader_identity", "decoder_identity"):
        identity = getattr(result, attribute, None)
        name = getattr(identity, "name", None)
        if isinstance(name, str):
            contract = name
            break
    outcome_value = getattr(getattr(result, "outcome", None), "value", None)
    outcome = outcome_value if isinstance(outcome_value, str) else "failed"
    reason_value = getattr(getattr(result, "reason", None), "value", None)
    reason = reason_value if isinstance(reason_value, str) else "failed"
    task_id_value = getattr(result, "task_id", None)
    if not isinstance(task_id_value, str):
        task_id_value = getattr(result, "requested_task_id", None)
    task_id = task_id_value if isinstance(task_id_value, str) else None
    return contract, outcome, reason, task_id


def _benchmark_run_failure_fields(
    result: (
        BenchmarkSuiteJsonLoadFailure
        | BenchmarkSuiteJsonDecodingFailure
        | BenchmarkTaskPreparationFailure
        | UserPromptOnlyBaselineInputPreparationFailure
        | UserPromptOnlyRunSpecificationFailure
        | UserPromptOnlySuiteExecutionFailure
        | UserPromptOnlyTraceConstructionFailure
        | UserPromptOnlyTraceStorageFailure
    ),
) -> tuple[str, str, str, str | None]:
    """Project one closed non-stored outcome onto its sanitized reporting fields."""

    if isinstance(result, BenchmarkSuiteJsonLoadFailure):
        return result.loader_identity.name, result.outcome.value, result.reason.value, None
    if isinstance(result, BenchmarkSuiteJsonDecodingFailure):
        return result.decoder_identity.name, result.outcome.value, result.reason.value, None
    if isinstance(result, BenchmarkTaskPreparationFailure):
        return (
            result.format_identity.name,
            result.outcome.value,
            result.reason.value,
            result.requested_task_id,
        )
    if isinstance(result, UserPromptOnlySuiteExecutionFailure):
        return (
            result.format_identity.name,
            result.outcome.value,
            result.reason.value,
            result.task_id,
        )
    return result.format_identity.name, result.outcome.value, result.reason.value, None


def _benchmark_scoring_sheet_failure_fields(
    result: (
        UserPromptOnlyHumanScoringSheetProductionFailure
        | UserPromptOnlyTraceSetNotFound
        | UserPromptOnlyTraceStorageFailure
    ),
) -> tuple[str, str, str]:
    if isinstance(result, UserPromptOnlyTraceSetNotFound):
        return (
            result.format_identity.name,
            result.outcome.value,
            result.outcome.value,
        )
    return result.format_identity.name, result.outcome.value, result.reason.value


def _benchmark_scoring_sheet_submission_failure_fields(
    result: (
        UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailure
        | UserPromptOnlyHumanScoringSheetJsonDecodingFailure
        | UserPromptOnlyHumanScoringSheetIngestionFailure
        | UserPromptOnlyTraceSetNotFound
        | UserPromptOnlyTraceStorageFailure
        | UserPromptOnlyCompletedHumanScoringSheetStorageFailure
    ),
) -> tuple[str, str, str, str | None]:
    if isinstance(result, UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailure):
        return result.loader_identity.name, result.outcome.value, result.reason.value, None
    if isinstance(result, UserPromptOnlyHumanScoringSheetJsonDecodingFailure):
        return result.decoder_identity.name, result.outcome.value, result.reason.value, None
    if isinstance(result, UserPromptOnlyTraceSetNotFound):
        return (
            result.format_identity.name,
            result.outcome.value,
            result.outcome.value,
            result.run_id,
        )
    return (
        result.format_identity.name,
        result.outcome.value,
        result.reason.value,
        result.run_id,
    )


def _safe_contextual_human_failure_fields(result: object) -> tuple[str, str, str]:
    """Project only closed identities from a contextual human-evaluation failure."""

    identity = getattr(result, "format_identity", None)
    if identity is None:
        identity = getattr(result, "decoder_identity", None)
    if identity is None:
        identity = getattr(result, "loader_identity", None)
    contract = getattr(identity, "name", type(result).__name__)
    outcome_value = getattr(result, "outcome", "failed")
    outcome = getattr(outcome_value, "value", str(outcome_value))
    reason_value = getattr(result, "reason", outcome)
    reason = getattr(reason_value, "value", str(reason_value))
    return str(contract), outcome, reason


def _benchmark_human_scoring_report_failure_fields(
    result: (
        UserPromptOnlyHumanScoringReportFailure
        | UserPromptOnlyCompletedHumanScoringSheetNotFound
        | UserPromptOnlyCompletedHumanScoringSheetStorageFailure
    ),
) -> tuple[str, str, str]:
    if isinstance(result, UserPromptOnlyCompletedHumanScoringSheetNotFound):
        return result.format_identity.name, result.outcome.value, result.outcome.value
    return result.format_identity.name, result.outcome.value, result.reason.value


def _human_scoring_report_payload(
    report: UserPromptOnlyHumanScoringReport,
) -> dict[str, object]:
    return {
        "format_identity": report.format_identity.model_dump(mode="json"),
        "run_id": report.run_id,
        "suite_id": report.suite_id,
        "baseline_identity": report.baseline_identity,
        "model_checkpoint": report.model_checkpoint.model_dump(mode="json"),
        "task_scores": [
            {
                "task_id": item.task_id,
                "category": item.category.value,
                "scores": item.scores.model_dump(mode="json"),
            }
            for item in report.task_scores
        ],
    }


def _human_scoring_report_message(report: UserPromptOnlyHumanScoringReport) -> str:
    lines = [
        "Human-only scoring report",
        f"Identity: {report.format_identity.name} v{report.format_identity.version}",
        f"Run: {report.run_id}",
        f"Suite: {report.suite_id}",
        f"Baseline: {report.baseline_identity}",
        f"Model repository: {report.model_checkpoint.repository_id}",
        f"Model revision: {report.model_checkpoint.revision}",
        "Task scores:",
    ]
    for item in report.task_scores:
        lines.append(f"- {item.task_id} ({item.category.value})")
        lines.extend(
            f"  {name}={value}" for name, value in item.scores.model_dump(mode="json").items()
        )
    return "\n".join(lines)


def _contextual_human_scoring_report_payload(
    report: ContextualHumanScoringReport,
) -> dict[str, object]:
    return {
        "format_identity": report.format_identity.model_dump(mode="json"),
        "baseline_identity": report.baseline_identity.value,
        "run_id": report.run_id,
        "suite_id": report.suite_id,
        "model_checkpoint": report.model_checkpoint.model_dump(mode="json"),
        "task_scores": [
            {
                "task_id": item.task_id,
                "category": item.category.value,
                "scores": item.scores.model_dump(mode="json"),
            }
            for item in report.task_scores
        ],
    }


def _contextual_human_scoring_report_message(report: ContextualHumanScoringReport) -> str:
    lines = [
        "Contextual human-only scoring report",
        f"Identity: {report.format_identity.name} v{report.format_identity.version}",
        f"Baseline: {report.baseline_identity.value}",
        f"Run: {report.run_id}",
        f"Suite: {report.suite_id}",
        f"Model repository: {report.model_checkpoint.repository_id}",
        f"Model revision: {report.model_checkpoint.revision}",
        "Task scores:",
    ]
    for item in report.task_scores:
        lines.append(f"- {item.task_id} ({item.category.value})")
        lines.extend(
            f"  {name}={value}" for name, value in item.scores.model_dump(mode="json").items()
        )
    return "\n".join(lines)


def _benchmark_human_score_aggregation_failure_fields(
    result: (
        UserPromptOnlyHumanScoreAggregationFailure
        | UserPromptOnlyCompletedHumanScoringSheetNotFound
        | UserPromptOnlyCompletedHumanScoringSheetStorageFailure
    ),
) -> tuple[str, str, str]:
    if isinstance(result, UserPromptOnlyCompletedHumanScoringSheetNotFound):
        return result.format_identity.name, result.outcome.value, result.outcome.value
    return result.format_identity.name, result.outcome.value, result.reason.value


def _human_score_aggregation_payload(
    aggregation: UserPromptOnlyHumanScoreAggregation,
) -> dict[str, object]:
    return {
        "format_identity": aggregation.format_identity.model_dump(mode="json"),
        "run_id": aggregation.run_id,
        "suite_id": aggregation.suite_id,
        "baseline_identity": aggregation.baseline_identity,
        "model_checkpoint": aggregation.model_checkpoint.model_dump(mode="json"),
        "task_count": aggregation.task_count,
        "rubric_aggregations": [
            item.model_dump(mode="json") for item in aggregation.rubric_aggregations
        ],
        "cross_rubric_aggregation": aggregation.cross_rubric_aggregation.model_dump(mode="json"),
    }


def _human_score_aggregation_message(
    aggregation: UserPromptOnlyHumanScoreAggregation,
) -> str:
    lines = [
        "Human-score aggregation",
        f"Identity: {aggregation.format_identity.name} v{aggregation.format_identity.version}",
        f"Run: {aggregation.run_id}",
        f"Suite: {aggregation.suite_id}",
        f"Baseline: {aggregation.baseline_identity}",
        f"Model repository: {aggregation.model_checkpoint.repository_id}",
        f"Model revision: {aggregation.model_checkpoint.revision}",
        f"Task count: {aggregation.task_count}",
        "Rubric aggregations:",
    ]
    lines.extend(
        f"- {item.rubric.value}={item.earned_score}/{item.possible_score}"
        for item in aggregation.rubric_aggregations
    )
    cross = aggregation.cross_rubric_aggregation
    lines.append(f"Cross-rubric aggregation: {cross.earned_score}/{cross.possible_score}")
    return "\n".join(lines)


def _contextual_human_score_aggregation_payload(
    aggregation: ContextualHumanScoreAggregation,
) -> dict[str, object]:
    return {
        "format_identity": aggregation.format_identity.model_dump(mode="json"),
        "baseline_identity": aggregation.baseline_identity.value,
        "run_id": aggregation.run_id,
        "suite_id": aggregation.suite_id,
        "model_checkpoint": aggregation.model_checkpoint.model_dump(mode="json"),
        "task_count": aggregation.task_count,
        "rubric_aggregations": [
            item.model_dump(mode="json") for item in aggregation.rubric_aggregations
        ],
        "cross_rubric_aggregation": aggregation.cross_rubric_aggregation.model_dump(mode="json"),
    }


def _contextual_human_score_aggregation_message(
    aggregation: ContextualHumanScoreAggregation,
) -> str:
    lines = [
        "Contextual human-score aggregation",
        f"Identity: {aggregation.format_identity.name} v{aggregation.format_identity.version}",
        f"Baseline: {aggregation.baseline_identity.value}",
        f"Run: {aggregation.run_id}",
        f"Suite: {aggregation.suite_id}",
        f"Model repository: {aggregation.model_checkpoint.repository_id}",
        f"Model revision: {aggregation.model_checkpoint.revision}",
        f"Task count: {aggregation.task_count}",
        "Rubric aggregations:",
    ]
    lines.extend(
        f"- {item.rubric.value}={item.earned_score}/{item.possible_score}"
        for item in aggregation.rubric_aggregations
    )
    cross = aggregation.cross_rubric_aggregation
    lines.append(f"Cross-rubric aggregation: {cross.earned_score}/{cross.possible_score}")
    return "\n".join(lines)


def _benchmark_human_score_comparison_failure_fields(
    result: (
        UserPromptOnlyHumanScoreComparisonFailure
        | UserPromptOnlyCompletedHumanScoringSheetNotFound
        | UserPromptOnlyCompletedHumanScoringSheetStorageFailure
    ),
) -> tuple[str, str, str]:
    if isinstance(result, UserPromptOnlyCompletedHumanScoringSheetNotFound):
        return result.format_identity.name, result.outcome.value, result.outcome.value
    return result.format_identity.name, result.outcome.value, result.reason.value


def _human_score_comparison_payload(
    comparison: UserPromptOnlyHumanScoreComparison,
) -> dict[str, object]:
    return {
        "format_identity": comparison.format_identity.model_dump(mode="json"),
        "reference_run_id": comparison.reference_run_id,
        "candidate_run_id": comparison.candidate_run_id,
        "suite_id": comparison.suite_id,
        "baseline_identity": comparison.baseline_identity,
        "model_checkpoint": comparison.model_checkpoint.model_dump(mode="json"),
        "task_count": comparison.task_count,
        "rubric_comparisons": [
            item.model_dump(mode="json") for item in comparison.rubric_comparisons
        ],
        "cross_rubric_comparison": comparison.cross_rubric_comparison.model_dump(mode="json"),
    }


def _human_score_comparison_message(
    comparison: UserPromptOnlyHumanScoreComparison,
) -> str:
    lines = [
        "Human-score comparison",
        f"Identity: {comparison.format_identity.name} v{comparison.format_identity.version}",
        f"Reference run: {comparison.reference_run_id}",
        f"Candidate run: {comparison.candidate_run_id}",
        f"Suite: {comparison.suite_id}",
        f"Baseline: {comparison.baseline_identity}",
        f"Model repository: {comparison.model_checkpoint.repository_id}",
        f"Model revision: {comparison.model_checkpoint.revision}",
        f"Task count: {comparison.task_count}",
        "Rubric comparisons:",
    ]
    lines.extend(
        (
            f"- {item.rubric.value}: "
            f"reference={item.reference.earned_score}/{item.reference.possible_score} "
            f"candidate={item.candidate.earned_score}/{item.candidate.possible_score} "
            f"difference={item.difference.numerator:+d}/{item.difference.denominator}"
        )
        for item in comparison.rubric_comparisons
    )
    cross = comparison.cross_rubric_comparison
    lines.append(
        "Cross-rubric comparison: "
        f"reference={cross.reference.earned_score}/{cross.reference.possible_score} "
        f"candidate={cross.candidate.earned_score}/{cross.candidate.possible_score} "
        f"difference={cross.difference.numerator:+d}/{cross.difference.denominator}"
    )
    return "\n".join(lines)


def _human_score_comparison_report_payload(
    report: UserPromptOnlyHumanScoreComparisonReport,
) -> dict[str, object]:
    return {
        "format_identity": report.format_identity.model_dump(mode="json"),
        "comparison": _human_score_comparison_payload(report.comparison),
    }


def _human_score_comparison_report_message(
    report: UserPromptOnlyHumanScoreComparisonReport,
) -> str:
    comparison_lines = _human_score_comparison_message(report.comparison).splitlines()
    return "\n".join(
        [
            "Human-score comparison report",
            f"Identity: {report.format_identity.name} v{report.format_identity.version}",
            f"Comparison identity: {report.comparison.format_identity.name} "
            f"v{report.comparison.format_identity.version}",
            *comparison_lines[2:],
        ]
    )


def _cross_baseline_human_score_comparison_payload(
    comparison: CrossBaselineHumanScoreComparison,
) -> dict[str, object]:
    return {
        "format_identity": comparison.format_identity.model_dump(mode="json"),
        "reference_source": comparison.reference_source.model_dump(mode="json"),
        "candidate_source": comparison.candidate_source.model_dump(mode="json"),
        "suite_id": comparison.suite_id,
        "model_checkpoint": comparison.model_checkpoint.model_dump(mode="json"),
        "task_count": comparison.task_count,
        "rubric_comparisons": [
            item.model_dump(mode="json") for item in comparison.rubric_comparisons
        ],
        "cross_rubric_comparison": comparison.cross_rubric_comparison.model_dump(mode="json"),
    }


def _cross_baseline_human_score_comparison_message(
    comparison: CrossBaselineHumanScoreComparison,
) -> str:
    reference = comparison.reference_source
    candidate = comparison.candidate_source
    lines = [
        "Cross-baseline human-score comparison",
        f"Identity: {comparison.format_identity.name} v{comparison.format_identity.version}",
        f"Reference: {reference.baseline_identity.value}/{reference.run_id}",
        f"Candidate: {candidate.baseline_identity.value}/{candidate.run_id}",
        f"Suite: {comparison.suite_id}",
        f"Model repository: {comparison.model_checkpoint.repository_id}",
        f"Model revision: {comparison.model_checkpoint.revision}",
        f"Task count: {comparison.task_count}",
        "Rubric comparisons:",
    ]
    lines.extend(
        (
            f"- {item.rubric.value}: "
            f"reference={item.reference.earned_score}/{item.reference.possible_score} "
            f"candidate={item.candidate.earned_score}/{item.candidate.possible_score} "
            f"difference={item.difference.numerator:+d}/{item.difference.denominator}"
        )
        for item in comparison.rubric_comparisons
    )
    cross = comparison.cross_rubric_comparison
    lines.append(
        "Cross-rubric comparison: "
        f"reference={cross.reference.earned_score}/{cross.reference.possible_score} "
        f"candidate={cross.candidate.earned_score}/{cross.candidate.possible_score} "
        f"difference={cross.difference.numerator:+d}/{cross.difference.denominator}"
    )
    return "\n".join(lines)


def _cross_baseline_human_score_comparison_report_payload(
    report: CrossBaselineHumanScoreComparisonReport,
) -> dict[str, object]:
    return {
        "format_identity": report.format_identity.model_dump(mode="json"),
        "comparison": _cross_baseline_human_score_comparison_payload(report.comparison),
    }


def _cross_baseline_human_score_comparison_report_message(
    report: CrossBaselineHumanScoreComparisonReport,
) -> str:
    comparison_lines = _cross_baseline_human_score_comparison_message(
        report.comparison
    ).splitlines()
    return "\n".join(
        [
            "Cross-baseline human-score comparison report",
            f"Identity: {report.format_identity.name} v{report.format_identity.version}",
            f"Comparison identity: {report.comparison.format_identity.name} "
            f"v{report.comparison.format_identity.version}",
            *comparison_lines[2:],
        ]
    )


def _context_failure_message(
    result: (
        ContextJsonBudgetExceededFailure
        | ContextJsonTokenEstimationFailure
        | RepositoryCandidateRetrievalFailure
        | RepositoryContextInputLoadingFailure
        | RepositoryContextTokenEstimationFailure
    ),
) -> str:
    if isinstance(result, ContextJsonBudgetExceededFailure):
        accounting = result.source_accounting
        return (
            "Context production failed: rendered JSON exceeds budget "
            f"by {accounting.excess_tokens} tokens "
            f"({accounting.estimated_tokens}/{accounting.maximum_context_tokens})"
        )
    if isinstance(result, RepositoryCandidateRetrievalFailure):
        return f"Context production failed [{result.failure.value}]: {result.explanation}"
    return f"Context production failed [{result.failure.value}]"


def _pattern_metadata(pattern: Pattern) -> dict[str, object]:
    return {
        "id": pattern.id,
        "name": pattern.name,
        "status": pattern.status.value,
        "quality": pattern.quality.value,
        "intents": list(pattern.intents),
        "stack": dict(pattern.stack),
        "source": {
            "repository": pattern.source.repository,
            "commit": pattern.source.commit,
        },
        "allowed_copy": list(pattern.allowed_copy),
        "prohibited_copy": list(pattern.prohibited_copy),
        "constraints": list(pattern.constraints),
    }
