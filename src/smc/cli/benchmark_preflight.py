"""Read-only four-baseline preparation diagnostics."""

from dataclasses import asdict
from pathlib import Path
from typing import Annotated

import typer

from smc.bootstrap import build_benchmark_preflight, build_benchmark_suite_json_loader
from smc.cli.output import OutputFormat, OutputWriter


def benchmark_preflight_command(
    suite: Annotated[Path, typer.Option("--suite", help="Canonical benchmark suite JSON.")],
    manifest: Annotated[Path, typer.Option("--manifest", help="Canonical manual selection JSON.")],
    plan: Annotated[Path, typer.Option("--plan", help="Canonical SMC plan JSON.")],
    path: Annotated[Path, typer.Argument(help="Repository root.")] = Path("."),
    tokenizer: Annotated[
        Path | None, typer.Option("--tokenizer", help="Pinned tokenizer.json; absence blocks D.")
    ] = None,
    repetitions: Annotated[
        int, typer.Option("--repetitions", min=1, max=5, help="Fresh offline preparations.")
    ] = 2,
    output_format: Annotated[OutputFormat, typer.Option("--format")] = OutputFormat.HUMAN,
) -> None:
    """Prepare every A–D input offline; report failures and repeated-input stability."""
    writer = OutputWriter(output_format)
    try:
        root = path.resolve(strict=True)

        def local(value: Path) -> Path:
            return value if value.is_absolute() else root / value

        preflight = build_benchmark_preflight(
            root,
            manifest_path=local(manifest),
            plan_path=local(plan),
            tokenizer_path=local(tokenizer) if tokenizer is not None else None,
        )
        report = preflight.execute(
            build_benchmark_suite_json_loader().load(local(suite)), repetitions
        )
    except Exception:
        writer.write(
            {"command": "benchmark preflight", "ready": False, "reason": "preflight_unavailable"},
            "Benchmark preflight unavailable; check local configuration and inputs.",
        )
        raise typer.Exit(15) from None
    lines = [
        "Offline benchmark inputs ready." if report.ready else "Offline benchmark inputs blocked.",
        f"Repeated input stability: {report.stable}.",
    ]
    if report.reason:
        lines.append(f"Reason: {report.reason}.")
    lines.extend(
        f"{check.repetition} {check.baseline.value} {check.task_id}: {check.reason or 'prepared'}"
        + (
            f" (context tokens: {check.context_estimated_tokens}/{check.maximum_context_tokens})"
            if check.context_estimated_tokens is not None
            else ""
        )
        for check in report.checks
    )
    lines.append("No model calls or human scores; this does not establish empirical readiness.")
    writer.write({"command": "benchmark preflight", **asdict(report)}, "\n".join(lines))
    if not report.ready:
        raise typer.Exit(15)
