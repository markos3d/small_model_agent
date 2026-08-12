from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

import smc.cli.main as cli_module
from smc.domain.context_json import RenderedContextJson
from smc.domain.context_json_accounting import (
    CANONICAL_CONTEXT_JSON_ACCOUNTING_V1,
    ContextJsonBudgetOutcomeCode,
    ContextJsonTokenAccounting,
    ContextJsonTokenEstimatorIdentity,
)
from smc.domain.context_json_budget_response import ContextJsonBudgetExceededFailure

runner = CliRunner()
TEST_ESTIMATOR = ContextJsonTokenEstimatorIdentity(name="test_context_cli", version=1)


def _accounting(estimated_tokens: int) -> ContextJsonTokenAccounting:
    rendering = RenderedContextJson.model_construct(
        text='{"task":{"text":"Add filtering"}}\n',
        source_context_sections=SimpleNamespace(),
    )
    return ContextJsonTokenAccounting.model_construct(
        source_rendered_context=rendering,
        accounting_identity=CANONICAL_CONTEXT_JSON_ACCOUNTING_V1,
        estimator_identity=TEST_ESTIMATOR,
        maximum_context_tokens=7_000,
        estimated_tokens=estimated_tokens,
        budget_outcome=(
            ContextJsonBudgetOutcomeCode.WITHIN_BUDGET
            if estimated_tokens <= 7_000
            else ContextJsonBudgetOutcomeCode.EXCEEDS_BUDGET
        ),
        remaining_tokens=7_000 - estimated_tokens if estimated_tokens <= 7_000 else None,
        excess_tokens=estimated_tokens - 7_000 if estimated_tokens > 7_000 else None,
    )


def test_context_help_exposes_explicit_transient_runtime_inputs() -> None:
    result = runner.invoke(cli_module.app, ["context", "--help"])

    assert result.exit_code == 0
    assert "smc context" in result.stdout.lower()
    assert "--tokenizer" in result.stdout
    assert "--intent" in result.stdout
    assert "--stack-version" in result.stdout
    assert "--format" not in result.stdout


def test_context_writes_exact_existing_canonical_json_without_persistence(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected = _accounting(100)
    calls: list[tuple[Path, dict[str, object]]] = []

    def run(root: Path, **kwargs: object) -> ContextJsonTokenAccounting:
        calls.append((root, kwargs))
        return expected

    monkeypatch.setattr(cli_module, "run_context_json_use_case", run)
    tokenizer = tmp_path / "tokenizer.json"
    result = runner.invoke(
        cli_module.app,
        [
            "context",
            "Add filtering",
            "--project",
            str(tmp_path),
            "--tokenizer",
            "tokenizer.json",
            "--intent",
            "add_filtering",
            "--stack-version",
            "angular=21",
            "--feature-module",
            "customer",
        ],
    )

    assert result.exit_code == 0
    assert result.stdout == expected.source_rendered_context.text
    assert calls == [
        (
            tmp_path,
            {
                "task_text": "Add filtering",
                "tokenizer_json_path": tokenizer.resolve(),
                "task_intents": ("add_filtering",),
                "project_stack_versions": (
                    cli_module.ProjectStackVersion(stack="angular", version="21"),
                ),
                "maximum_included_candidates": 5,
                "maximum_tokens": 10_000,
                "model_output_reserve_tokens": 3_000,
                "known_feature_modules": ("customer",),
            },
        )
    ]


def test_context_exits_without_rendered_output_for_fail_closed_budget_result(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    failure = ContextJsonBudgetExceededFailure.model_construct(source_accounting=_accounting(7_001))
    monkeypatch.setattr(cli_module, "run_context_json_use_case", lambda *args, **kwargs: failure)

    result = runner.invoke(
        cli_module.app,
        [
            "context",
            "Add filtering",
            "--project",
            str(tmp_path),
            "--tokenizer",
            "tokenizer.json",
            "--intent",
            "add_filtering",
            "--stack-version",
            "angular=21",
        ],
    )

    assert result.exit_code == 1
    assert result.stdout == ""
    assert "rendered JSON exceeds budget by 1 tokens (7001/7000)" in result.stderr


def test_context_requires_explicit_intent_and_stack_version(tmp_path: Path) -> None:
    result = runner.invoke(
        cli_module.app,
        ["context", "Add filtering", "--project", str(tmp_path), "--tokenizer", "tokenizer.json"],
    )

    assert result.exit_code == 2
    assert result.stdout == ""
    assert "at least one --intent is required" in result.stderr
