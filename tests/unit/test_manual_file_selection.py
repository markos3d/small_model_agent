from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from smc.adapters.filesystem.benchmark_suite_json_loader import (
    ExplicitPathBenchmarkSuiteJsonLoader,
)
from smc.adapters.filesystem.manual_file_selection_manifest_loader import (
    ExplicitPathManualFileSelectionManifestLoader,
)
from smc.application.decode_manual_file_selection_manifest import (
    DeterministicManualFileSelectionManifestDecoder,
)
from smc.application.ports.manual_selected_file_source import (
    ManualSelectedFileSourceContent,
)
from smc.application.prepare_benchmark_task import DeterministicBenchmarkTaskPreparer
from smc.application.prepare_manual_files_baseline_input import (
    DeterministicManualFilesBaselineInputPreparer,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationSuccess
from smc.domain.manual_file_selection import (
    MANUAL_SELECTED_FILE_MAX_SIZE_BYTES,
    ManualFilesBaselineInputPreparationFailure,
    ManualFilesBaselineInputPreparationFailureReason,
    ManualFilesBaselineInputPreparationSuccess,
    ManualFileSelectionManifestDecodingFailure,
    ManualFileSelectionManifestDecodingFailureReason,
    ManualFileSelectionManifestDecodingSuccess,
    ManualFileSelectionManifestLoadSuccess,
)

FIXTURE = Path(__file__).parents[1] / "fixtures/expected/phase5-benchmark-suite-json-v1.json"
REVISION = "a" * 40


class _Source:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def read(self, path: str) -> ManualSelectedFileSourceContent:
        self.calls.append(path)
        text = {"src/A.java": "class A {}\n", "src/B.ts": "export const b = 1;\n"}[path]
        return ManualSelectedFileSourceContent(
            relative_path=path,
            maximum_size_bytes=MANUAL_SELECTED_FILE_MAX_SIZE_BYTES,
            document_bytes=text.encode(),
            text=text,
        )


def _suite_and_preparation(
    tmp_path: Path,
) -> tuple[BenchmarkSuiteJsonLoadSuccess, BenchmarkTaskPreparationSuccess]:
    value = json.loads(FIXTURE.read_text(encoding="utf-8"))
    for task in value["tasks"]:
        task["repository_version"] = REVISION
    path = tmp_path / "suite.json"
    path.write_text(
        json.dumps(value, ensure_ascii=True, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="",
    )
    loaded = ExplicitPathBenchmarkSuiteJsonLoader().load(path)
    assert isinstance(loaded, BenchmarkSuiteJsonLoadSuccess)
    preparation = DeterministicBenchmarkTaskPreparer().prepare(
        loaded, "customer-filtering", BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES
    )
    assert isinstance(preparation, BenchmarkTaskPreparationSuccess)
    return loaded, preparation


def _manifest_bytes() -> bytes:
    return (
        json.dumps(
            {
                "format_identity": {
                    "name": "canonical_manual_file_selection_manifest",
                    "version": 1,
                },
                "suite_id": "phase5-core",
                "tasks": [
                    {
                        "task_id": "customer-filtering",
                        "repository_version": REVISION,
                        "selected_file_paths": ["src/B.ts", "src/A.java"],
                    },
                    {
                        "task_id": "invoice-query",
                        "repository_version": REVISION,
                        "selected_file_paths": ["src/A.java"],
                    },
                ],
            },
            ensure_ascii=True,
            separators=(",", ":"),
        )
        + "\n"
    ).encode()


def _manifest_load(tmp_path: Path) -> ManualFileSelectionManifestLoadSuccess:
    path = tmp_path / "selection.json"
    path.write_bytes(_manifest_bytes())
    result = ExplicitPathManualFileSelectionManifestLoader().load(path.resolve())
    assert isinstance(result, ManualFileSelectionManifestLoadSuccess)
    return result


def test_decoder_accepts_only_exact_canonical_manifest() -> None:
    decoder = DeterministicManualFileSelectionManifestDecoder()
    success = decoder.decode(_manifest_bytes())
    assert isinstance(success, ManualFileSelectionManifestDecodingSuccess)
    assert success.manifest.tasks[0].selected_file_paths == ("src/B.ts", "src/A.java")

    noncanonical = decoder.decode(_manifest_bytes().replace(b'"suite_id"', b' "suite_id"'))
    assert isinstance(noncanonical, ManualFileSelectionManifestDecodingFailure)
    assert noncanonical.reason is (
        ManualFileSelectionManifestDecodingFailureReason.NONCANONICAL_DOCUMENT
    )

    duplicate = decoder.decode(
        _manifest_bytes().replace(b'"suite_id":', b'"suite_id":"x","suite_id":')
    )
    assert isinstance(duplicate, ManualFileSelectionManifestDecodingFailure)
    assert duplicate.reason is (
        ManualFileSelectionManifestDecodingFailureReason.DUPLICATE_JSON_OBJECT_KEY
    )


def test_preparation_preserves_curator_order_and_exact_content(tmp_path: Path) -> None:
    _, preparation = _suite_and_preparation(tmp_path)
    source = _Source()

    result = DeterministicManualFilesBaselineInputPreparer(source).prepare(
        preparation, _manifest_load(tmp_path), REVISION
    )

    assert isinstance(result, ManualFilesBaselineInputPreparationSuccess)
    assert result.source_preparation is preparation
    assert source.calls == ["src/B.ts", "src/A.java"]
    assert tuple(item.relative_path for item in result.selected_files) == (
        "src/B.ts",
        "src/A.java",
    )
    assert result.baseline_input == (
        '{"selected_files":[{"path":"src/B.ts","content":"export const b = 1;\\n"},'
        '{"path":"src/A.java","content":"class A {}\\n"}]}\n'
    )


def test_revision_and_inconsistent_source_fail_before_success(tmp_path: Path) -> None:
    _, preparation = _suite_and_preparation(tmp_path)
    source = _Source()
    preparer = DeterministicManualFilesBaselineInputPreparer(source)

    mismatch = preparer.prepare(preparation, _manifest_load(tmp_path), "b" * 40)
    assert isinstance(mismatch, ManualFilesBaselineInputPreparationFailure)
    assert mismatch.reason is (
        ManualFilesBaselineInputPreparationFailureReason.REPOSITORY_REVISION_MISMATCH
    )
    assert source.calls == []

    bad_source = _Source()
    original = bad_source.read

    def inconsistent(path: str) -> ManualSelectedFileSourceContent:
        return replace(original(path), text="changed")

    bad_source.read = inconsistent  # type: ignore[method-assign]
    failure = DeterministicManualFilesBaselineInputPreparer(bad_source).prepare(
        preparation, _manifest_load(tmp_path), REVISION
    )
    assert isinstance(failure, ManualFilesBaselineInputPreparationFailure)
    assert failure.reason is (
        ManualFilesBaselineInputPreparationFailureReason.INCONSISTENT_SOURCE_EVIDENCE
    )
