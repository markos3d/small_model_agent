"""Resolve explicit Java imports using protected, indexed package/symbol metadata."""

from smc.domain.parser import ParsedArtifact, ParsedArtifactKind, SourceImport
from smc.domain.relationship import ArtifactRelationship, RelationshipKind


def java_import_relationships(
    artifacts: tuple[ParsedArtifact, ...], imports: tuple[SourceImport, ...]
) -> tuple[ArtifactRelationship, ...]:
    sources = {a.path: a for a in artifacts if a.kind is ParsedArtifactKind.JAVA_SOURCE}
    names: dict[str, list[ParsedArtifact]] = {}
    for source in sources.values():
        assert source.java is not None
        for symbol in source.symbols:
            name = f"{source.java.package}.{symbol}" if source.java.package else symbol
            names.setdefault(name, []).append(source)
    edges: dict[tuple[str, str], ArtifactRelationship] = {}
    for item in sorted(imports, key=lambda i: (i.path, i.module, i.static)):
        importing_source = sources.get(item.path)
        if importing_source is None or item.module.endswith(".*"):
            continue
        # An explicitly imported nested type/static member belongs to its outer source.
        name = item.module
        while name not in names and "." in name:
            name = name.rsplit(".", 1)[0]
        matches = names.get(name, [])
        if len(matches) != 1 or matches[0].id == importing_source.id:
            continue
        target = matches[0]
        edges.setdefault(
            (importing_source.id, target.id),
            ArtifactRelationship(
                source_id=importing_source.id,
                target_id=target.id,
                kind=RelationshipKind.IMPORTS,
                confidence=1.0,
                reason=f"Explicit Java import {item.module} resolves to {target.path}",
            ),
        )
    return tuple(edges[key] for key in sorted(edges))
