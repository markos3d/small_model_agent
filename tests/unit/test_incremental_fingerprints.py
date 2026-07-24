from pathlib import Path

import pytest
from pydantic import ValidationError

from smc.application.incremental_fingerprints import IncrementalFingerprintPlanner
from smc.application.ports.source_repository import (
    SkippedSource,
    SourceDocument,
    SourceEntry,
    SourceScanResult,
    SourceSkipReason,
)
from smc.domain.fingerprint import (
    FINGERPRINT_ALGORITHM_VERSION,
    FINGERPRINT_SCHEMA_VERSION,
    FingerprintAlgorithm,
    IncrementalDecisionKind,
    IncrementalReason,
    SourceFingerprint,
    fingerprint_source_text,
)


def _document(path: str, text: str) -> SourceDocument:
    return SourceDocument(
        entry=SourceEntry(
            relative_path=path,
            absolute_path=Path("repository") / Path(path),
            size_bytes=len(text.encode("utf-8")),
        ),
        text=text,
    )


def test_source_fingerprint_uses_versioned_sha256() -> None:
    fingerprint = fingerprint_source_text("src/example.ts", "abc", size_bytes=3)

    assert fingerprint.schema_version == FINGERPRINT_SCHEMA_VERSION
    assert fingerprint.algorithm is FingerprintAlgorithm.SHA256
    assert fingerprint.algorithm_version == FINGERPRINT_ALGORITHM_VERSION
    assert fingerprint.digest == (
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )


@pytest.mark.parametrize(
    "path",
    ["/absolute.ts", "../outside.ts", "src\\windows.ts", "src//empty.ts", "./local.ts"],
)
def test_fingerprint_rejects_non_normalized_paths(path: str) -> None:
    with pytest.raises(ValidationError, match="normalized repository-relative"):
        SourceFingerprint(
            schema_version=1,
            path=path,
            algorithm=FingerprintAlgorithm.SHA256,
            algorithm_version=1,
            digest="0" * 64,
            size_bytes=0,
        )


def test_planner_marks_new_changed_unchanged_and_deleted_sources() -> None:
    previous = (
        fingerprint_source_text("changed.ts", "old", size_bytes=3),
        fingerprint_source_text("deleted.ts", "gone", size_bytes=4),
        fingerprint_source_text("unchanged.ts", "same", size_bytes=4),
    )
    scan = SourceScanResult(
        documents=(
            _document("unchanged.ts", "same"),
            _document("new.ts", "new"),
            _document("changed.ts", "updated"),
        ),
        skipped=(),
    )

    plan = IncrementalFingerprintPlanner().plan(scan, previous)

    decisions = {decision.path: decision for decision in plan.decisions}
    assert decisions["new.ts"].decision is IncrementalDecisionKind.NEW
    assert decisions["changed.ts"].decision is IncrementalDecisionKind.CHANGED
    assert decisions["unchanged.ts"].decision is IncrementalDecisionKind.UNCHANGED
    assert decisions["deleted.ts"].decision is IncrementalDecisionKind.DELETED
    assert decisions["deleted.ts"].current is None
    assert decisions["deleted.ts"].previous == previous[1]
    assert [document.relative_path for document in plan.documents_to_parse] == [
        "changed.ts",
        "new.ts",
    ]


def test_fingerprint_version_change_requires_parsing_with_explicit_reason() -> None:
    current_document = _document("source.ts", "same")
    previous = fingerprint_source_text("source.ts", "same", size_bytes=4).model_copy(
        update={"algorithm_version": 2}
    )

    plan = IncrementalFingerprintPlanner().plan(
        SourceScanResult((current_document,), ()),
        (previous,),
    )

    assert plan.decisions[0].decision is IncrementalDecisionKind.CHANGED
    assert plan.decisions[0].reason is IncrementalReason.FINGERPRINT_VERSION_CHANGED
    assert plan.documents_to_parse == (current_document,)


def test_repeated_unchanged_plans_are_identical_and_have_no_parse_work() -> None:
    scan = SourceScanResult((_document("b.ts", "b"), _document("a.ts", "a")), ())
    initial = IncrementalFingerprintPlanner().plan(scan)

    first_unchanged = IncrementalFingerprintPlanner().plan(scan, initial.fingerprints)
    second_unchanged = IncrementalFingerprintPlanner().plan(scan, initial.fingerprints)

    assert first_unchanged == second_unchanged
    assert first_unchanged.documents_to_parse == ()
    assert all(
        decision.decision is IncrementalDecisionKind.UNCHANGED
        for decision in first_unchanged.decisions
    )


def test_skipped_sources_never_receive_active_fingerprints() -> None:
    skipped = tuple(
        SkippedSource(f"skipped/{reason.value}", reason, "protected by source scan")
        for reason in (
            SourceSkipReason.GITIGNORE,
            SourceSkipReason.BINARY_FILE,
            SourceSkipReason.FILE_TOO_LARGE,
            SourceSkipReason.INVALID_UTF8,
            SourceSkipReason.SYMLINK_OUTSIDE_ROOT,
        )
    )

    plan = IncrementalFingerprintPlanner().plan(SourceScanResult((), skipped))

    assert plan.fingerprints == ()
    assert plan.documents_to_parse == ()
    assert plan.decisions == ()
    assert plan.skipped == skipped
