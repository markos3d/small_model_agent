"""Runtime session review and governed repository tools."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

import typer

from smc.application.tool_governor import ToolPolicyFailure
from smc.bootstrap import build_runtime_sessions, build_runtime_tools
from smc.cli.output import OutputFormat, OutputWriter
from smc.domain.tool_policy import ToolPhase

sessions_app = typer.Typer(help="Inspect and expire task-scoped runtime sessions.")
tools_app = typer.Typer(help="Inspect and call phase-governed read-only tools.")


def _failed(context: typer.Context, writer: OutputWriter, command: str) -> None:
    if context.obj and context.obj.get("debug"):
        raise
    writer.write(
        {"command": command, "status": "failed", "reason": "runtime_unavailable"},
        "Check project configuration, scan and session storage; use --debug for details.",
    )
    raise typer.Exit(1) from None


@sessions_app.command("list")
def list_sessions(
    context: typer.Context,
    project: Annotated[Path, typer.Option("--project")] = Path("."),
    output_format: Annotated[OutputFormat, typer.Option("--format")] = OutputFormat.HUMAN,
) -> None:
    writer = OutputWriter(output_format)
    try:
        sessions = build_runtime_sessions(project).list()
    except Exception:
        _failed(context, writer, "sessions list")
        return
    summaries = [item.model_dump(mode="json", exclude={"artifact"}) for item in sessions]
    writer.write(
        {"command": "sessions list", "status": "completed", "sessions": summaries},
        "\n".join(f"{item.id} {item.phase} {item.task}" for item in sessions)
        or "No runtime sessions.",
        literal=True,
    )


@sessions_app.command("clean")
def clean_sessions(
    context: typer.Context,
    project: Annotated[Path, typer.Option("--project")] = Path("."),
    output_format: Annotated[OutputFormat, typer.Option("--format")] = OutputFormat.HUMAN,
) -> None:
    writer = OutputWriter(output_format)
    try:
        count = build_runtime_sessions(project).expire(datetime.now(UTC))
    except Exception:
        _failed(context, writer, "sessions clean")
        return
    writer.write(
        {"command": "sessions clean", "status": "completed", "expired_count": count},
        f"Removed {count} expired session(s).",
    )


def review_session(
    context: typer.Context,
    session_id: str,
    project: Annotated[Path, typer.Option("--project")] = Path("."),
    output_format: Annotated[OutputFormat, typer.Option("--format")] = OutputFormat.HUMAN,
) -> None:
    writer = OutputWriter(output_format)
    try:
        session = build_runtime_sessions(project).get(session_id)
    except Exception:
        _failed(context, writer, "review")
        return
    if session is None:
        writer.write({"command": "review", "status": "not_found"}, "Session not found.")
        raise typer.Exit(1)
    writer.write(
        {"command": "review", "status": "completed", "session": session.model_dump(mode="json")},
        f"Session {session.id}: {session.phase}\n"
        + (
            f"Patch state: {session.artifact['state']}\n{session.artifact['diff']}\n"
            f"Verification: {json.dumps(session.artifact.get('tests', []), ensure_ascii=False)}\n"
            if session.artifact.get("kind") == "controlled_patch"
            else ""
        )
        + str(
            session.artifact.get("answer")
            or session.artifact.get("reason")
            or "Inspect JSON for retained evidence."
        ),
        literal=True,
    )


@tools_app.command("list")
def list_tools(
    context: typer.Context,
    project: Annotated[Path, typer.Option("--project")] = Path("."),
    phase: Annotated[ToolPhase, typer.Option("--phase")] = ToolPhase.ANALYZE,
    output_format: Annotated[OutputFormat, typer.Option("--format")] = OutputFormat.HUMAN,
) -> None:
    writer = OutputWriter(output_format)
    try:
        visible = build_runtime_tools(project, phase).visible_tools()
    except Exception:
        _failed(context, writer, "tools list")
        return
    writer.write(
        {"command": "tools list", "status": "completed", "phase": phase.value, "tools": visible},
        "\n".join(str(item["name"]) for item in visible) or "No tools enabled in this phase.",
    )


@tools_app.command("call")
def call_tool(
    context: typer.Context,
    name: str,
    arguments: Annotated[str, typer.Option("--arguments", help="JSON object of tool arguments.")],
    project: Annotated[Path, typer.Option("--project")] = Path("."),
    phase: Annotated[ToolPhase, typer.Option("--phase")] = ToolPhase.ANALYZE,
    output_format: Annotated[OutputFormat, typer.Option("--format")] = OutputFormat.HUMAN,
) -> None:
    writer = OutputWriter(output_format)
    try:
        value = json.loads(arguments)
        if not isinstance(value, dict):
            raise ValueError("arguments must be an object")
        governor = build_runtime_tools(project, phase)
        result = governor.call(name, value)
    except ToolPolicyFailure as error:
        writer.write(
            {
                "command": "tools call",
                "status": "failed",
                "reason": str(error),
                "tool_calls": governor.traces,
            },
            f"Tool call stopped: {error}.",
        )
        raise typer.Exit(6) from None
    except Exception:
        _failed(context, writer, "tools call")
        return
    writer.write(
        {
            "command": "tools call",
            "status": "completed",
            "result": result,
            "tool_calls": governor.traces,
        },
        json.dumps(result, ensure_ascii=False, indent=2),
        literal=True,
    )
