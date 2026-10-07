import hashlib
import json
from dataclasses import asdict
from pathlib import Path

import pytest

from smc.adapters.filesystem.benchmark_suite_json_loader import ExplicitPathBenchmarkSuiteJsonLoader
from smc.adapters.filesystem.manual_file_selection_manifest_loader import (
    ExplicitPathManualFileSelectionManifestLoader,
)
from smc.application.contextual_baseline_input_providers import (
    AgentsMdBaselineInputProvider,
    ManualFilesBaselineInputProvider,
    SmcContextBaselineInputProvider,
)
from smc.application.ports.context_json_token_estimator import ContextJsonTokenEstimate
from smc.application.preflight_benchmark import BenchmarkPreflight, PreflightInputUnavailable
from smc.application.prepare_agents_md_baseline_input import (
    DeterministicAgentsMdBaselineInputPreparer,
)
from smc.application.prepare_manual_files_baseline_input import (
    DeterministicManualFilesBaselineInputPreparer,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity as Baseline
from tests.acceptance.test_context_json_use_case import AcceptanceContextJsonTokenEstimator
from tests.unit.test_manual_file_selection import _manifest_bytes
from tests.unit.test_manual_file_selection import _Source as ManualSource
from tests.unit.test_prepare_agents_md_baseline_input import _content
from tests.unit.test_prepare_agents_md_baseline_input import _Source as AgentsSource
from tests.unit.test_prepare_smc_context_baseline_input import REVISION, _evidence, _preparer


def test_context_budget_failure_reports_exact_counts_without_exposing_context(
    tmp_path, monkeypatch
):
    loaded, providers, _ = _inputs(tmp_path)
    monkeypatch.setattr(
        AcceptanceContextJsonTokenEstimator,
        "estimate",
        lambda self, request: ContextJsonTokenEstimate(
            self.identity, request.source_rendered_context, 10001
        ),
    )
    report = BenchmarkPreflight(providers.__getitem__, lambda: REVISION, lambda: True).execute(
        loaded
    )
    rows = [row for row in report.checks if row.baseline is Baseline.SMC_CONTEXT_PACKET]
    assert not report.ready and len(rows) == 4
    assert all(row.reason == "context_budget_exceeded" for row in rows)
    assert all(row.context_estimated_tokens == 10001 for row in rows)
    assert all(row.maximum_context_tokens == 9000 for row in rows)
    assert all(row.messages_sha256 is None for row in rows)


def _inputs(tmp_path):
    preparation, plan, repository, snapshot, knowledge, patterns = _evidence(tmp_path)
    manual_path = tmp_path / "manual.json"
    manual_path.write_bytes(_manifest_bytes().replace(b"a" * 40, REVISION.encode()))
    agents_source = AgentsSource(_content("Private rules with Unicode: č.\n"))
    providers = {
        Baseline.AGENTS_MD: AgentsMdBaselineInputProvider(
            DeterministicAgentsMdBaselineInputPreparer(agents_source), REVISION
        ),
        Baseline.MANUALLY_SELECTED_FILES: ManualFilesBaselineInputProvider(
            DeterministicManualFilesBaselineInputPreparer(ManualSource()),
            ExplicitPathManualFileSelectionManifestLoader().load(manual_path),
            REVISION,
        ),
        Baseline.SMC_CONTEXT_PACKET: SmcContextBaselineInputProvider(
            _preparer(),
            plan,
            repository,
            snapshot,
            knowledge,
            patterns,
        ),
    }
    return preparation.source_load_result, providers, agents_source


def test_all_four_inputs_reconcile_and_repeat_without_exposing_source(tmp_path: Path) -> None:
    loaded, providers, _ = _inputs(tmp_path)
    created = []

    def factory(baseline):
        created.append(baseline)
        return providers[baseline]

    report = BenchmarkPreflight(factory, lambda: REVISION, lambda: True).execute(loaded)
    assert report.ready and report.stable is True
    assert len(report.checks) == 16
    assert created == list(providers) * 2
    assert report.suite_sha256 == hashlib.sha256(loaded.document_bytes).hexdigest()
    assert all(check.messages_sha256 for check in report.checks)
    assert all(
        check.system_input_utf8_bytes == 0
        for check in report.checks
        if check.baseline is Baseline.USER_PROMPT_ONLY
    )
    output = json.dumps(asdict(report))
    assert "Private rules" not in output and str(tmp_path) not in output
    assert loaded.decoding_result.suite.tasks[0].prompt not in output


def test_later_task_failure_keeps_complete_other_baseline_diagnostics(tmp_path: Path) -> None:
    loaded, providers, _ = _inputs(tmp_path)
    delegate = providers[Baseline.MANUALLY_SELECTED_FILES]

    class BrokenSecondTask:
        def prepare(self, preparation):
            if preparation.selected_task.task_id == "invoice-query":
                raise OSError("private path and credentials")
            return delegate.prepare(preparation)

    providers[Baseline.MANUALLY_SELECTED_FILES] = BrokenSecondTask()
    report = BenchmarkPreflight(providers.__getitem__, lambda: REVISION, lambda: True).execute(
        loaded
    )
    assert not report.ready and report.stable is None
    assert len(report.checks) == 16
    failed = [c for c in report.checks if c.reason]
    assert len(failed) == 2
    assert all(c.task_id == "invoice-query" and c.messages_sha256 is None for c in failed)
    assert "private path" not in str(report)


def test_changed_input_between_fresh_preparations_is_not_stable(tmp_path: Path) -> None:
    loaded, providers, source = _inputs(tmp_path)
    calls = 0

    def factory(baseline):
        nonlocal calls
        if baseline is Baseline.AGENTS_MD:
            calls += 1
            source.result = _content(f"Rules revision {calls}.\n")
        return providers[baseline]

    report = BenchmarkPreflight(factory, lambda: REVISION, lambda: True).execute(loaded)
    assert not report.ready and report.stable is False
    assert report.reason == "inputs_changed"


@pytest.mark.parametrize("clean", [False, None])
def test_dirty_or_unknown_checkout_blocks_before_reading_inputs(tmp_path: Path, clean) -> None:
    loaded, _, _ = _inputs(tmp_path)

    def forbidden(_):
        pytest.fail("no contextual read allowed")

    report = BenchmarkPreflight(forbidden, lambda: REVISION, lambda: clean).execute(loaded)
    assert report.reason == "repository_not_clean" and not report.checks


def test_revision_mismatch_and_mid_preparation_head_change_fail_closed(tmp_path: Path) -> None:
    loaded, providers, _ = _inputs(tmp_path)
    mismatch = BenchmarkPreflight(providers.__getitem__, lambda: "d" * 40, lambda: True).execute(
        loaded
    )
    assert mismatch.reason == "repository_revision_mismatch" and not mismatch.checks
    revisions = iter([REVISION, "d" * 40])
    changed = BenchmarkPreflight(
        providers.__getitem__, lambda: next(revisions), lambda: True
    ).execute(loaded)
    assert changed.reason == "repository_changed" and not changed.ready
    assert len(changed.checks) == 8


def test_unavailable_baseline_does_not_become_zero_context_success(tmp_path: Path) -> None:
    loaded, providers, _ = _inputs(tmp_path)
    providers[Baseline.SMC_CONTEXT_PACKET] = PreflightInputUnavailable("tokenizer_required")
    report = BenchmarkPreflight(providers.__getitem__, lambda: REVISION, lambda: True).execute(
        loaded
    )
    missing = [c for c in report.checks if c.baseline is Baseline.SMC_CONTEXT_PACKET]
    assert all(
        c.reason == "tokenizer_required" and c.system_input_utf8_bytes is None for c in missing
    )
    assert not report.ready and report.stable is None


def test_single_preparation_makes_no_stability_claim(tmp_path: Path) -> None:
    loaded, providers, _ = _inputs(tmp_path)
    report = BenchmarkPreflight(providers.__getitem__, lambda: REVISION, lambda: True).execute(
        loaded, 1
    )
    assert report.ready and report.stable is None


@pytest.mark.parametrize("document", [b"bad JSON", b'{"private":"source"}'])
def test_invalid_suite_is_rejected_before_input_or_repository_access(
    tmp_path: Path, document
) -> None:
    path = tmp_path / "invalid.json"
    path.write_bytes(document)

    def forbidden(*_):
        pytest.fail("no access before suite decoding")

    report = BenchmarkPreflight(forbidden, forbidden, forbidden).execute(
        ExplicitPathBenchmarkSuiteJsonLoader().load(path)
    )
    assert report.reason == "suite_decode_failed" and not report.checks
