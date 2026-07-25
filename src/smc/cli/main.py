import logging
from pathlib import Path
from typing import Annotated

import typer

from smc import __version__
from smc.application.dto import DiagnosticFailureKind, DiagnosticStatus
from smc.bootstrap import (
    build_analyze_repository,
    build_diagnose_project,
    build_initialize_project,
    build_list_knowledge,
    build_list_patterns,
    build_validate_knowledge,
    build_validate_patterns,
)
from smc.cli.errors import ExitCode
from smc.cli.output import OutputFormat, OutputWriter
from smc.domain.errors import (
    ConfigurationError,
    KnowledgeValidationError,
    PatternValidationError,
)
from smc.domain.stack import StackDetectionStatus

app = typer.Typer(
    name="smc",
    help="Small Model Coding Runtime",
    no_args_is_help=True,
    pretty_exceptions_enable=False,
)
knowledge_app = typer.Typer(help="Validate repository knowledge.", no_args_is_help=True)
patterns_app = typer.Typer(help="Inspect and validate repository patterns.", no_args_is_help=True)
app.add_typer(knowledge_app, name="knowledge")
app.add_typer(patterns_app, name="patterns")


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
        if check.status is DiagnosticStatus.FAILED:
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
