import json
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.canonicalize_benchmark import canonicalize
from smc.application.decode_benchmark_suite_json import DeterministicBenchmarkSuiteJsonDecoder
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingSuccess

SUITE = Path(__file__).parents[1] / "fixtures/expected/phase5-benchmark-suite-json-v1.json"
SCRIPT = Path(__file__).parents[2] / "scripts/canonicalize_benchmark.py"


def test_pretty_suite_becomes_byte_exact_accepted_document() -> None:
    pretty = json.dumps(json.loads(SUITE.read_bytes()), indent=2).encode()
    canonical = canonicalize("suite", pretty)
    assert canonical == SUITE.read_bytes().replace(b"\r\n", b"\n")
    assert isinstance(
        DeterministicBenchmarkSuiteJsonDecoder().decode(canonical),
        BenchmarkSuiteJsonDecodingSuccess,
    )


@pytest.mark.parametrize(
    "kind,identity,entry",
    [
        (
            "manual",
            "canonical_manual_file_selection_manifest",
            {"selected_file_paths": ["src/z.ts", "src/a.ts"]},
        ),
        (
            "smc-plan",
            "canonical_smc_context_baseline_plan",
            {
                "task_intents": ["filtering"],
                "project_stack_versions": [{"stack": "angular", "version": "20.0"}],
                "known_feature_modules": [],
                "maximum_included_candidates": 5,
                "maximum_tokens": 10000,
                "model_output_reserve_tokens": 3000,
            },
        ),
    ],
)
def test_authority_documents_keep_task_parameters_and_manual_order(kind, identity, entry) -> None:
    value = {
        "format_identity": {"name": identity, "version": 1},
        "suite_id": "real-work",
        "tasks": [{"task_id": "first", "repository_version": "a" * 40, **entry}],
    }
    canonical = canonicalize(kind, json.dumps(value, indent=2).encode())
    assert json.loads(canonical) == value
    assert canonical.endswith(b"\n")
    assert canonicalize(kind, canonical) == canonical


def test_duplicate_keys_are_rejected() -> None:
    with pytest.raises(ValueError, match="duplicate"):
        canonicalize("suite", b'{"suite_id":"one","suite_id":"two"}')


def test_script_refuses_overwrite_and_validates_before_creating_output(tmp_path: Path) -> None:
    destination = tmp_path / "suite.json"
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "suite", str(SUITE), str(destination)], capture_output=True
    )
    assert result.returncode == 0, result.stderr
    expected = destination.read_bytes()
    refused = subprocess.run(
        [sys.executable, str(SCRIPT), "suite", str(SUITE), str(destination)], capture_output=True
    )
    assert refused.returncode == 2
    assert destination.read_bytes() == expected
    source = tmp_path / "invalid.json"
    source.write_text('{"private":"invalid-content"}', encoding="utf-8")
    absent = tmp_path / "absent.json"
    invalid = subprocess.run(
        [sys.executable, str(SCRIPT), "suite", str(source), str(absent)], capture_output=True
    )
    assert invalid.returncode == 2
    assert not absent.exists()
    assert b"invalid-content" not in invalid.stderr
