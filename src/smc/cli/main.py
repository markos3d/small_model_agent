import logging
from pathlib import Path
from typing import Annotated

import typer

from smc import __version__
from smc.bootstrap import build_diagnose_project, build_initialize_project
from smc.cli.errors import ExitCode
from smc.cli.output import OutputFormat, OutputWriter

app = typer.Typer(
    name="smc",
    help="Small Model Coding Runtime",
    no_args_is_help=True,
    pretty_exceptions_enable=False,
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(__version__)
        raise typer.Exit()


@app.callback()
def root(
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
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    output_format: Annotated[
        OutputFormat,
        typer.Option("--format", help="Output format."),
    ] = OutputFormat.HUMAN,
) -> None:
    report = build_diagnose_project().execute(path)
    payload = {
        "command": "doctor",
        "root": str(report.root),
        "healthy": report.healthy,
        "checks": [
            {
                "name": check.name,
                "status": check.status,
                "message": check.message,
                "corrective_action": check.corrective_action,
            }
            for check in report.checks
        ],
    }
    lines = [f"SMC doctor: {'healthy' if report.healthy else 'failed'}"]
    lines.extend(f"- {check.name}: {check.status} — {check.message}" for check in report.checks)
    OutputWriter(output_format).write(payload, "\n".join(lines))
    if not report.healthy:
        configuration_failed = any(
            check.name == "configuration" and check.status == "failed" for check in report.checks
        )
        code = ExitCode.INVALID_CONFIGURATION if configuration_failed else ExitCode.GENERAL_FAILURE
        raise typer.Exit(code=int(code))
