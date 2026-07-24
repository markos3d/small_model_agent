from __future__ import annotations

from dataclasses import dataclass

from smc.application.ports.source_repository import (
    SkippedSource,
    SourceDocument,
    SourceScanResult,
)
from smc.domain.fingerprint import (
    IncrementalDecisionKind,
    IncrementalReason,
    IncrementalScanDecision,
    SourceFingerprint,
    fingerprint_source_text,
)


@dataclass(frozen=True)
class IncrementalScanPlan:
    fingerprints: tuple[SourceFingerprint, ...]
    decisions: tuple[IncrementalScanDecision, ...]
    documents_to_parse: tuple[SourceDocument, ...]
    skipped: tuple[SkippedSource, ...]


class IncrementalFingerprintPlanner:
    """Create parser work and explainable decisions from a protected source scan."""

    def plan(
        self,
        source_scan: SourceScanResult,
        previous_fingerprints: tuple[SourceFingerprint, ...] = (),
    ) -> IncrementalScanPlan:
        previous_by_path = _unique_by_path(previous_fingerprints, "previous fingerprints")
        documents_by_path = _unique_documents(source_scan.documents)
        current_by_path = {
            path: fingerprint_source_text(
                path,
                document.text,
                size_bytes=document.entry.size_bytes,
            )
            for path, document in documents_by_path.items()
        }

        decisions: list[IncrementalScanDecision] = []
        documents_to_parse: list[SourceDocument] = []
        for path in sorted(current_by_path):
            current = current_by_path[path]
            previous = previous_by_path.get(path)
            decision = _current_source_decision(current, previous)
            decisions.append(decision)
            if decision.requires_parsing:
                documents_to_parse.append(documents_by_path[path])

        for path in sorted(previous_by_path.keys() - current_by_path.keys()):
            decisions.append(
                IncrementalScanDecision(
                    path=path,
                    decision=IncrementalDecisionKind.DELETED,
                    reason=IncrementalReason.SOURCE_MISSING_FROM_SCAN,
                    requires_parsing=False,
                    previous=previous_by_path[path],
                )
            )

        decisions.sort(key=lambda item: item.path)
        return IncrementalScanPlan(
            fingerprints=tuple(current_by_path[path] for path in sorted(current_by_path)),
            decisions=tuple(decisions),
            documents_to_parse=tuple(documents_to_parse),
            skipped=source_scan.skipped,
        )


def _current_source_decision(
    current: SourceFingerprint,
    previous: SourceFingerprint | None,
) -> IncrementalScanDecision:
    if previous is None:
        return IncrementalScanDecision(
            path=current.path,
            decision=IncrementalDecisionKind.NEW,
            reason=IncrementalReason.NO_PREVIOUS_FINGERPRINT,
            requires_parsing=True,
            current=current,
        )

    version_changed = (
        current.schema_version != previous.schema_version
        or current.algorithm != previous.algorithm
        or current.algorithm_version != previous.algorithm_version
    )
    if version_changed:
        kind = IncrementalDecisionKind.CHANGED
        reason = IncrementalReason.FINGERPRINT_VERSION_CHANGED
    elif current.digest != previous.digest or current.size_bytes != previous.size_bytes:
        kind = IncrementalDecisionKind.CHANGED
        reason = IncrementalReason.CONTENT_FINGERPRINT_CHANGED
    else:
        kind = IncrementalDecisionKind.UNCHANGED
        reason = IncrementalReason.FINGERPRINT_MATCHES

    return IncrementalScanDecision(
        path=current.path,
        decision=kind,
        reason=reason,
        requires_parsing=kind is IncrementalDecisionKind.CHANGED,
        current=current,
        previous=previous,
    )


def _unique_by_path(
    fingerprints: tuple[SourceFingerprint, ...],
    label: str,
) -> dict[str, SourceFingerprint]:
    result: dict[str, SourceFingerprint] = {}
    for fingerprint in fingerprints:
        if fingerprint.path in result:
            raise ValueError(f"duplicate path in {label}: {fingerprint.path}")
        result[fingerprint.path] = fingerprint
    return result


def _unique_documents(documents: tuple[SourceDocument, ...]) -> dict[str, SourceDocument]:
    result: dict[str, SourceDocument] = {}
    for document in documents:
        if document.relative_path in result:
            raise ValueError(f"duplicate path in source scan: {document.relative_path}")
        result[document.relative_path] = document
    return result
