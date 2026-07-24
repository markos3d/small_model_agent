from __future__ import annotations

import json
import re
import xml.etree.ElementTree as element_tree
from dataclasses import dataclass

from smc.application.ports.source_repository import SourceDocument, SourceScanResult
from smc.domain.stack import (
    StackDetection,
    StackDetectionStatus,
    StackEvidence,
    StackEvidenceKind,
    StackIdentity,
)

_SPRING_ANNOTATION_PATTERN = re.compile(
    r"^\s*@(RestController|Service|Repository|SpringBootApplication)\b",
    re.MULTILINE,
)
_ANGULAR_IMPORT_PATTERN = re.compile(
    r"""^\s*import\b[^\n;]*\bfrom\s+['"]@angular/core(?:/[^'"]*)?['"]""",
    re.MULTILINE,
)
_ANGULAR_METADATA_PATTERN = re.compile(
    r"^\s*@(Component|Directive|Injectable|NgModule|Pipe)\s*\(",
    re.MULTILINE,
)
_POSTGRESQL_CONFIGURATION_PATTERN = re.compile(
    r"jdbc:postgresql://|org\.postgresql\.Driver\b",
    re.IGNORECASE,
)
_POSTGRESQL_SQL_PATTERN = re.compile(
    r"\b(?:bigserial|serial|jsonb|timestamptz|plpgsql)\b"
    r"|::\s*(?:jsonb?|uuid|timestamptz)\b"
    r"|\bcreate\s+extension\b"
    r"|\bon\s+conflict\b",
    re.IGNORECASE,
)
_SQL_DDL_PATTERN = re.compile(
    r"\b(?:create|alter)\s+(?:table|index|schema|view)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class _StackAssessment:
    detected: bool
    reason: str


class RepositoryStackDetector:
    """Detect supported stacks from the filesystem adapter's protected scan result."""

    def detect(self, source_scan: SourceScanResult) -> tuple[StackDetection, ...]:
        documents = tuple(sorted(source_scan.documents, key=lambda item: item.relative_path))
        evidence_by_stack: dict[StackIdentity, list[StackEvidence]] = {
            stack: [] for stack in StackIdentity
        }

        for document in documents:
            self._inspect_document(document, evidence_by_stack)

        assessments = {
            StackIdentity.ANGULAR: self._assess_angular(evidence_by_stack[StackIdentity.ANGULAR]),
            StackIdentity.SPRING: self._assess_spring(evidence_by_stack[StackIdentity.SPRING]),
            StackIdentity.POSTGRESQL: self._assess_postgresql(
                evidence_by_stack[StackIdentity.POSTGRESQL]
            ),
        }
        return tuple(
            self._result(stack, evidence_by_stack[stack], assessments[stack])
            for stack in StackIdentity
        )

    def _inspect_document(
        self,
        document: SourceDocument,
        evidence_by_stack: dict[StackIdentity, list[StackEvidence]],
    ) -> None:
        path = document.relative_path
        name = path.rsplit("/", maxsplit=1)[-1]
        text = document.text

        if name == "angular.json" and _is_json_object(text):
            self._add(
                evidence_by_stack,
                StackIdentity.ANGULAR,
                StackEvidenceKind.MANIFEST,
                "angular_workspace_manifest",
                path,
                "valid angular.json workspace manifest",
            )
        if name == "package.json":
            dependencies = _package_dependencies(text)
            if "@angular/core" in dependencies:
                self._add(
                    evidence_by_stack,
                    StackIdentity.ANGULAR,
                    StackEvidenceKind.DEPENDENCY,
                    "angular_core_dependency",
                    path,
                    "package dependency @angular/core",
                )

        if path.endswith(".component.ts"):
            self._add(
                evidence_by_stack,
                StackIdentity.ANGULAR,
                StackEvidenceKind.SOURCE_CONVENTION,
                "angular_component_source",
                path,
                "Angular .component.ts source convention",
            )
        uncommented_source = _without_c_style_comments(text)
        if path.endswith((".ts", ".tsx")) and _ANGULAR_IMPORT_PATTERN.search(uncommented_source):
            self._add(
                evidence_by_stack,
                StackIdentity.ANGULAR,
                StackEvidenceKind.IMPORT,
                "angular_core_import",
                path,
                "source imports @angular/core",
            )
        if path.endswith((".ts", ".tsx")) and _ANGULAR_METADATA_PATTERN.search(uncommented_source):
            self._add(
                evidence_by_stack,
                StackIdentity.ANGULAR,
                StackEvidenceKind.METADATA,
                "angular_metadata",
                path,
                "source contains Angular decorator metadata",
            )

        is_build_manifest = name in {"pom.xml", "build.gradle", "build.gradle.kts"}
        if is_build_manifest:
            self._add(
                evidence_by_stack,
                StackIdentity.SPRING,
                StackEvidenceKind.MANIFEST,
                "jvm_build_manifest",
                path,
                f"recognized JVM build manifest {name}",
            )
            spring_boot, postgresql_driver = _build_dependencies(name, text)
            if spring_boot:
                self._add(
                    evidence_by_stack,
                    StackIdentity.SPRING,
                    StackEvidenceKind.DEPENDENCY,
                    "spring_boot_dependency_or_plugin",
                    path,
                    "build declares a Spring Boot dependency or plugin",
                )
            if postgresql_driver:
                self._add(
                    evidence_by_stack,
                    StackIdentity.POSTGRESQL,
                    StackEvidenceKind.DEPENDENCY,
                    "postgresql_driver_dependency",
                    path,
                    "build declares the PostgreSQL JDBC driver",
                )

        if path.endswith(".java"):
            annotations = sorted(
                set(_SPRING_ANNOTATION_PATTERN.findall(_without_c_style_comments(text)))
            )
            for annotation in annotations:
                self._add(
                    evidence_by_stack,
                    StackIdentity.SPRING,
                    StackEvidenceKind.ANNOTATION,
                    "spring_annotation",
                    path,
                    f"source contains @{annotation}",
                )

        if _is_configuration_path(path) and _POSTGRESQL_CONFIGURATION_PATTERN.search(
            _without_configuration_comments(text)
        ):
            self._add(
                evidence_by_stack,
                StackIdentity.POSTGRESQL,
                StackEvidenceKind.CONFIGURATION,
                "postgresql_connection_configuration",
                path,
                "configuration contains a PostgreSQL JDBC URL or driver class",
            )

        if _is_migration_sql_path(path):
            uncommented_sql = _without_sql_comments(text)
            self._add(
                evidence_by_stack,
                StackIdentity.POSTGRESQL,
                StackEvidenceKind.MIGRATION,
                "database_migration_sql",
                path,
                "SQL file is located in a Flyway or Liquibase migration path",
            )
            if _POSTGRESQL_SQL_PATTERN.search(uncommented_sql):
                self._add(
                    evidence_by_stack,
                    StackIdentity.POSTGRESQL,
                    StackEvidenceKind.SQL,
                    "postgresql_specific_sql",
                    path,
                    "migration contains PostgreSQL-specific SQL syntax or types",
                )
            elif _SQL_DDL_PATTERN.search(uncommented_sql):
                self._add(
                    evidence_by_stack,
                    StackIdentity.POSTGRESQL,
                    StackEvidenceKind.SQL,
                    "migration_ddl",
                    path,
                    "migration contains deterministic SQL DDL evidence",
                )

    @staticmethod
    def _add(
        evidence_by_stack: dict[StackIdentity, list[StackEvidence]],
        stack: StackIdentity,
        kind: StackEvidenceKind,
        code: str,
        path: str,
        detail: str,
    ) -> None:
        evidence_by_stack[stack].append(
            StackEvidence(kind=kind, code=code, path=path, detail=detail)
        )

    @staticmethod
    def _assess_angular(evidence: list[StackEvidence]) -> _StackAssessment:
        codes = {item.code for item in evidence}
        primary = {
            "angular_workspace_manifest",
            "angular_core_dependency",
            "angular_core_import",
            "angular_metadata",
        }
        categories = codes & primary
        detected = len(categories) >= 2 and bool(
            categories
            & {
                "angular_core_dependency",
                "angular_core_import",
                "angular_metadata",
            }
        )
        if detected:
            return _StackAssessment(
                True,
                "at least two independent Angular indicators include dependency or source evidence",
            )
        return _StackAssessment(
            False,
            "requires at least two independent Angular indicators, including dependency or "
            "source evidence",
        )

    @staticmethod
    def _assess_spring(evidence: list[StackEvidence]) -> _StackAssessment:
        codes = {item.code for item in evidence}
        detected = (
            "spring_boot_dependency_or_plugin" in codes
            or {
                "jvm_build_manifest",
                "spring_annotation",
            }
            <= codes
        )
        if detected:
            return _StackAssessment(
                True,
                "Spring Boot build evidence or a JVM build manifest plus Spring annotation exists",
            )
        return _StackAssessment(
            False,
            "requires Spring Boot build evidence or a JVM build manifest plus a Spring annotation",
        )

    @staticmethod
    def _assess_postgresql(evidence: list[StackEvidence]) -> _StackAssessment:
        codes = {item.code for item in evidence}
        detected = (
            "postgresql_driver_dependency" in codes
            or "postgresql_connection_configuration" in codes
            or {"database_migration_sql", "postgresql_specific_sql"} <= codes
        )
        if detected:
            return _StackAssessment(
                True,
                "PostgreSQL driver/configuration evidence or PostgreSQL-specific migration "
                "SQL exists",
            )
        return _StackAssessment(
            False,
            "requires a PostgreSQL driver, PostgreSQL connection configuration, or "
            "PostgreSQL-specific SQL in a migration path",
        )

    @staticmethod
    def _result(
        stack: StackIdentity,
        evidence: list[StackEvidence],
        assessment: _StackAssessment,
    ) -> StackDetection:
        ordered_evidence = tuple(
            sorted(
                set(evidence),
                key=lambda item: (item.path, item.kind.value, item.code, item.detail),
            )
        )
        return StackDetection(
            stack=stack,
            status=(
                StackDetectionStatus.DETECTED
                if assessment.detected
                else StackDetectionStatus.INSUFFICIENT_EVIDENCE
            ),
            evidence=ordered_evidence,
            reason=assessment.reason,
        )


def _is_json_object(text: str) -> bool:
    try:
        return isinstance(json.loads(text), dict)
    except (json.JSONDecodeError, UnicodeError):
        return False


def _package_dependencies(text: str) -> frozenset[str]:
    try:
        package = json.loads(text)
    except (json.JSONDecodeError, UnicodeError):
        return frozenset()
    if not isinstance(package, dict):
        return frozenset()
    names: set[str] = set()
    for key in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
        values = package.get(key)
        if isinstance(values, dict):
            names.update(name for name in values if isinstance(name, str))
    return frozenset(names)


def _build_dependencies(name: str, text: str) -> tuple[bool, bool]:
    if name == "pom.xml":
        coordinates = _maven_coordinates(text)
        spring = any(
            group == "org.springframework.boot"
            and (artifact.startswith("spring-boot") or artifact == "spring-boot-maven-plugin")
            for group, artifact in coordinates
        )
        postgresql = ("org.postgresql", "postgresql") in coordinates
        return spring, postgresql

    gradle_code = _without_c_style_comments(text)
    spring = bool(
        re.search(
            r"""['"]org\.springframework\.boot(?::spring-boot[^'"]*)?['"]""",
            gradle_code,
        )
        or re.search(
            r"\bid\s*\(?\s*['\"]org\.springframework\.boot['\"]",
            gradle_code,
        )
    )
    postgresql = bool(re.search(r"""['"]org\.postgresql:postgresql(?::[^'"]*)?['"]""", gradle_code))
    return spring, postgresql


def _maven_coordinates(text: str) -> frozenset[tuple[str, str]]:
    try:
        root = element_tree.fromstring(text)
    except element_tree.ParseError:
        return frozenset()
    coordinates: set[tuple[str, str]] = set()
    for element in root.iter():
        if _local_name(element.tag) not in {"dependency", "plugin"}:
            continue
        children = {_local_name(child.tag): (child.text or "").strip() for child in element}
        group = children.get("groupId")
        artifact = children.get("artifactId")
        if group and artifact:
            coordinates.add((group, artifact))
    return frozenset(coordinates)


def _local_name(tag: str) -> str:
    return tag.rsplit("}", maxsplit=1)[-1]


def _is_configuration_path(path: str) -> bool:
    name = path.rsplit("/", maxsplit=1)[-1].lower()
    return name.startswith("application.") or name in {
        ".env",
        "docker-compose.yml",
        "docker-compose.yaml",
        "compose.yml",
        "compose.yaml",
    }


def _is_migration_sql_path(path: str) -> bool:
    lowered = path.lower()
    return lowered.endswith(".sql") and (
        "/db/migration/" in f"/{lowered}"
        or "/db/changelog/" in f"/{lowered}"
        or "/liquibase/" in f"/{lowered}"
    )


def _without_c_style_comments(text: str) -> str:
    without_blocks = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    return re.sub(r"(?m)^\s*//.*$", "", without_blocks)


def _without_sql_comments(text: str) -> str:
    without_blocks = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    return re.sub(r"(?m)^\s*--.*$", "", without_blocks)


def _without_configuration_comments(text: str) -> str:
    return "\n".join(
        line for line in text.splitlines() if not line.lstrip().startswith(("#", ";", "//"))
    )
