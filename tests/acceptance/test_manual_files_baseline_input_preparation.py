from __future__ import annotations

import json
from pathlib import Path

from smc.adapters.filesystem.benchmark_suite_json_loader import (
    ExplicitPathBenchmarkSuiteJsonLoader,
)
from smc.adapters.filesystem.manual_file_selection_manifest_loader import (
    ExplicitPathManualFileSelectionManifestLoader,
)
from smc.adapters.filesystem.manual_selected_file_source import (
    FilesystemManualSelectedFileSource,
)
from smc.application.prepare_benchmark_task import DeterministicBenchmarkTaskPreparer
from smc.application.prepare_manual_files_baseline_input import (
    DeterministicManualFilesBaselineInputPreparer,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationSuccess
from smc.domain.manual_file_selection import (
    ManualFilesBaselineInputPreparationSuccess,
    ManualFileSelectionManifestLoadSuccess,
)

FIXTURE = Path(__file__).parents[1] / "fixtures/expected/phase5-benchmark-suite-json-v1.json"
REVISION = "2" * 40


def test_explicit_manifest_and_files_form_one_pinned_manual_input(tmp_path: Path) -> None:
    suite = json.loads(FIXTURE.read_text(encoding="utf-8"))
    for task in suite["tasks"]:
        task["repository_version"] = REVISION
    suite_path = tmp_path / "suite.json"
    suite_path.write_text(
        json.dumps(suite, ensure_ascii=True, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="",
    )
    repository = tmp_path / "repository"
    (repository / "src").mkdir(parents=True)
    (repository / "src/first.ts").write_bytes(b"first\n")
    (repository / "src/second.ts").write_bytes(b"second\n")
    manifest = {
        "format_identity": {
            "name": "canonical_manual_file_selection_manifest",
            "version": 1,
        },
        "suite_id": "phase5-core",
        "tasks": [
            {
                "task_id": "customer-filtering",
                "repository_version": REVISION,
                "selected_file_paths": ["src/second.ts", "src/first.ts"],
            },
            {
                "task_id": "invoice-query",
                "repository_version": REVISION,
                "selected_file_paths": ["src/first.ts"],
            },
        ],
    }
    manifest_path = tmp_path / "manual.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=True, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="",
    )
    loaded = ExplicitPathBenchmarkSuiteJsonLoader().load(suite_path.resolve())
    manual_loaded = ExplicitPathManualFileSelectionManifestLoader().load(manifest_path.resolve())
    assert isinstance(loaded, BenchmarkSuiteJsonLoadSuccess)
    assert isinstance(manual_loaded, ManualFileSelectionManifestLoadSuccess)
    preparation = DeterministicBenchmarkTaskPreparer().prepare(
        loaded, "customer-filtering", BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES
    )
    assert isinstance(preparation, BenchmarkTaskPreparationSuccess)

    result = DeterministicManualFilesBaselineInputPreparer(
        FilesystemManualSelectedFileSource(repository)
    ).prepare(preparation, manual_loaded, REVISION)

    assert isinstance(result, ManualFilesBaselineInputPreparationSuccess)
    assert result.source_preparation is preparation
    assert result.source_manifest_load is manual_loaded
    assert [item.relative_path for item in result.selected_files] == [
        "src/second.ts",
        "src/first.ts",
    ]
    assert result.baseline_input == (
        '{"selected_files":[{"path":"src/second.ts","content":"second\\n"},'
        '{"path":"src/first.ts","content":"first\\n"}]}\n'
    )
