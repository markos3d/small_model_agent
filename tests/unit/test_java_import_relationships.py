from pathlib import Path

from smc.adapters.parsers.java_parser import JavaSpringParser
from smc.application.incremental_fingerprints import IncrementalFingerprintPlanner
from smc.application.parse_sources import IncrementalSourceParser
from smc.application.ports.source_repository import SourceDocument, SourceEntry, SourceScanResult
from smc.application.prepare_linked_repository_context import prepare_linked_repository_context
from smc.domain.artifact import RepositoryArtifact
from smc.domain.relationship import RelationshipKind


def parse(files):
    documents = tuple(
        SourceDocument(SourceEntry(path, Path(path), len(text.encode())), text)
        for path, text in files.items()
    )
    plan = IncrementalFingerprintPlanner().plan(SourceScanResult(documents, ()))
    return IncrementalSourceParser().run(plan, (JavaSpringParser(files),))


def test_explicit_import_connects_repository_to_service_and_static_owner():
    parsed = parse(
        {
            "data/Reading.java": "package app.data; public class Reading {}",
            "service/Audit.java": "package app.service; import app.data.Reading; "
            "public class Audit { Reading repository; }",
            "web/Page.java": "package app.web; import static app.service.Audit.run; "
            "public class Page {}",
        }
    )
    paths = {a.id: a.path for a in parsed.artifacts}
    edges = {
        (paths[r.source_id], paths[r.target_id])
        for r in parsed.relationships
        if r.kind is RelationshipKind.IMPORTS
    }
    assert edges == {
        ("service/Audit.java", "data/Reading.java"),
        ("web/Page.java", "service/Audit.java"),
    }


def test_ambiguous_and_wildcard_imports_do_not_invent_edges():
    parsed = parse(
        {
            "one/Reading.java": "package app.data; public class Reading {}",
            "two/Reading.java": "package app.data; public class Reading {}",
            "Audit.java": "import app.data.Reading; import app.other.*; public class Audit {}",
        }
    )
    assert not [r for r in parsed.relationships if r.kind is RelationshipKind.IMPORTS]


def test_parsed_backend_import_chain_reaches_context_without_manual_edges():
    files = {
        "data/Invoice.java": "package app.data; public class Invoice {}",
        "service/Processor.java": "package app.service; import app.data.Invoice; "
        "public class Processor { Invoice data; }",
        "web/Handler.java": "package app.web; import app.service.Processor; "
        "public class Handler { Processor caller; }",
    }
    parsed = parse(files)
    artifacts = tuple(
        RepositoryArtifact.model_validate(
            {
                "id": a.id,
                "path": a.path,
                "artifact_type": a.kind.value,
                "symbols": a.symbols,
                "classification": {
                    "role": "production",
                    "quality": "neutral",
                    "confidence": 1,
                    "reasons": [{"code": "fixture", "path": a.path, "detail": "test"}],
                },
            }
        )
        for a in parsed.artifacts
    )

    class Source:
        def read(self, path):
            return files[path]

    result = prepare_linked_repository_context(
        "Investigate invoice",
        artifacts,
        parsed.relationships,
        Source(),
        lambda t: len(t) // 4,
        maximum_files=3,
        maximum_tokens=10000,
        output_reserve=1000,
    )
    assert set(result.paths) == set(files)


def test_import_edges_are_recomputed_when_cached_target_disappears():
    from smc.application.incremental_fingerprints import IncrementalScanPlan
    from smc.domain.fingerprint import fingerprint_source_text

    files = {
        "A.java": "package app; public class A {}",
        "B.java": "import app.A; public class B {}",
    }
    previous = parse(files)
    current = IncrementalSourceParser().run(
        IncrementalScanPlan(
            (fingerprint_source_text("B.java", files["B.java"], size_bytes=len(files["B.java"])),),
            (),
            (),
            (),
        ),
        (),
        previous.file_results,
    )
    assert not [r for r in current.relationships if r.kind is RelationshipKind.IMPORTS]
