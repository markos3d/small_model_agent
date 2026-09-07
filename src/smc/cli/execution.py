"""Explicit preview/apply/recovery commands; model output cannot invoke this interface."""

from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer

from smc.application.controlled_execution import PatchFailure
from smc.application.plan_repository_task import PlanningFailure
from smc.application.runtime_sessions import RuntimeSession
from smc.bootstrap import build_controlled_execution, prepare_execution
from smc.cli.output import OutputFormat, OutputWriter

patches_app = typer.Typer(help="Apply, roll back or finalize a reviewed experimental patch.")


class PatchAction(StrEnum):
    APPLY = "apply"
    ROLLBACK = "rollback"
    FINALIZE = "finalize"


def _failed(context: typer.Context, writer: OutputWriter, error: Exception) -> None:
    if context.obj and context.obj.get("debug"):
        raise error
    reason = (
        str(error)
        if isinstance(error, (PatchFailure, PlanningFailure))
        else "execution_unavailable"
    )
    writer.write({"status": "failed", "reason": reason}, f"Patch operation stopped: {reason}.")
    raise typer.Exit(6) from None


def _show(writer: OutputWriter, session: RuntimeSession) -> None:
    state = str(session.artifact["state"])
    writer.write(
        {"status": state, "session": session.model_dump(mode="json")},
        f"Session {session.id}: {state}\n"
        f"Verification: {session.artifact.get('verification', 'not_run')}\n"
        + str(session.artifact["diff"]),
        literal=True,
    )
    if session.phase == "failed" or session.artifact.get("reason") == "verification_failed":
        raise typer.Exit(6)


def execute_task(
    context: typer.Context,
    task: str,
    allow_path: Annotated[
        list[str],
        typer.Option("--allow-path", help="Exact tracked path; repeat for each allowed file."),
    ],
    project: Annotated[Path, typer.Option("--project")] = Path("."),
    proposal: Annotated[
        Path | None,
        typer.Option("--proposal", help="Import proposal JSON without calling a model."),
    ] = None,
    maximum_tokens: Annotated[int, typer.Option("--maximum-tokens", min=2, max=131072)] = 32768,
    maximum_output: Annotated[int, typer.Option("--maximum-output", min=1, max=131071)] = 8192,
    output_format: Annotated[OutputFormat, typer.Option("--format")] = OutputFormat.HUMAN,
) -> None:
    """Generate and retain a patch preview. Applying it requires a separate explicit command."""
    writer = OutputWriter(output_format)
    try:
        session = prepare_execution(
            project,
            task,
            tuple(allow_path),
            proposal_path=proposal,
            maximum_tokens=maximum_tokens,
            maximum_output=maximum_output,
        )
    except Exception as error:
        _failed(context, writer, error)
        return
    _show(writer, session)


@patches_app.command("apply")
def apply_patch(
    context: typer.Context,
    session_id: str,
    project: Annotated[Path, typer.Option("--project")] = Path("."),
    output_format: Annotated[OutputFormat, typer.Option("--format")] = OutputFormat.HUMAN,
) -> None:
    """Apply a prepared patch and run all configured verification commands."""
    _operate(context, session_id, project, output_format, PatchAction.APPLY)


@patches_app.command("rollback")
def rollback_patch(
    context: typer.Context,
    session_id: str,
    project: Annotated[Path, typer.Option("--project")] = Path("."),
    output_format: Annotated[OutputFormat, typer.Option("--format")] = OutputFormat.HUMAN,
) -> None:
    """Restore exact preimages, refusing conflicts with later source changes."""
    _operate(context, session_id, project, output_format, PatchAction.ROLLBACK)


@patches_app.command("finalize")
def finalize_patch(
    context: typer.Context,
    session_id: str,
    project: Annotated[Path, typer.Option("--project")] = Path("."),
    output_format: Annotated[OutputFormat, typer.Option("--format")] = OutputFormat.HUMAN,
) -> None:
    """Keep the patch and release its recovery retention; no Git commit is created."""
    _operate(context, session_id, project, output_format, PatchAction.FINALIZE)


def _operate(
    context: typer.Context,
    session_id: str,
    project: Path,
    output_format: OutputFormat,
    action: PatchAction,
) -> None:
    writer = OutputWriter(output_format)
    try:
        execution = build_controlled_execution(project)
        if action == PatchAction.APPLY:
            session = execution.apply(session_id)
        elif action == PatchAction.ROLLBACK:
            session = execution.rollback(session_id)
        else:
            session = execution.finalize(session_id)
    except Exception as error:
        _failed(context, writer, error)
        return
    _show(writer, session)
