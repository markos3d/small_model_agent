"""Validate a human-authored benchmark document and write its canonical encoding."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from smc.domain.benchmark_suite import BenchmarkSuite
from smc.domain.benchmark_suite_json import canonical_benchmark_suite_json_text
from smc.domain.manual_file_selection import (
    ManualFileSelectionManifest,
    canonical_manual_file_selection_manifest_json_text,
)
from smc.domain.smc_context_baseline_plan import (
    SmcContextBaselinePlan,
    canonical_smc_context_baseline_plan_json_text,
)


def _unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result


def canonicalize(kind: str, document: bytes) -> bytes:
    value = json.loads(document.decode("utf-8"), object_pairs_hook=_unique_keys)
    if kind == "suite":
        text = canonical_benchmark_suite_json_text(BenchmarkSuite.model_validate(value))
    elif kind == "manual":
        text = canonical_manual_file_selection_manifest_json_text(
            ManualFileSelectionManifest.model_validate(value)
        )
    elif kind == "smc-plan":
        text = canonical_smc_context_baseline_plan_json_text(
            SmcContextBaselinePlan.model_validate(value)
        )
    else:
        raise ValueError("unsupported document kind")
    return text.encode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("suite", "manual", "smc-plan"))
    parser.add_argument("source", type=Path)
    parser.add_argument(
        "destination", type=Path, help="New file; existing files are never replaced."
    )
    args = parser.parse_args()
    try:
        document = canonicalize(args.kind, args.source.read_bytes())
    except (OSError, ValueError, TypeError, RecursionError):
        parser.exit(
            2, "Invalid or unreadable benchmark document; check its schema and JSON keys.\n"
        )
    try:
        with args.destination.open("xb") as output:
            output.write(document)
    except FileExistsError:
        parser.exit(2, "Destination already exists; choose a new filename.\n")
    except OSError:
        parser.exit(2, "Cannot write the canonical benchmark document.\n")
    print(f"Canonical {args.kind} document written ({len(document)} UTF-8 bytes).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
