from __future__ import annotations

import hashlib
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from smc.domain.artifact import _validate_repository_relative_path


class ParsedArtifactKind(StrEnum):
    SOURCE_FILE = "source_file"
    TYPESCRIPT_SOURCE = "typescript_source"
    ANGULAR_COMPONENT = "angular_component"
    ANGULAR_NG_MODULE = "angular_ng_module"
    ANGULAR_TEMPLATE = "angular_template"
    STYLESHEET = "stylesheet"
    JAVA_SOURCE = "java_source"
    SPRING_CONTROLLER = "spring_controller"
    SPRING_SERVICE = "spring_service"
    SPRING_REPOSITORY = "spring_repository"
    JPA_ENTITY = "jpa_entity"


class ImportBinding(BaseModel):
    model_config = ConfigDict(frozen=True)

    imported_name: str = Field(min_length=1)
    local_name: str = Field(min_length=1)
    type_only: bool = False


class SourceImport(BaseModel):
    model_config = ConfigDict(frozen=True)

    path: str = Field(min_length=1)
    module: str = Field(min_length=1)
    bindings: tuple[ImportBinding, ...] = ()
    resolved_path: str | None = None
    static: bool = False

    @model_validator(mode="after")
    def validate_paths_and_order(self) -> SourceImport:
        _validate_repository_relative_path(self.path, label="import source path")
        if self.resolved_path is not None:
            _validate_repository_relative_path(self.resolved_path, label="resolved import path")
        if tuple(sorted(set(self.bindings), key=_binding_key)) != self.bindings:
            raise ValueError("import bindings must be unique and deterministically ordered")
        return self


class AngularArtifactMetadata(BaseModel):
    model_config = ConfigDict(frozen=True)

    selector: str | None = Field(default=None, min_length=1)
    standalone: bool | None = None
    inline_template: bool = False
    inline_style_count: int = Field(default=0, ge=0)
    declared_symbols: tuple[str, ...] = ()

    @model_validator(mode="after")
    def validate_declared_symbols(self) -> AngularArtifactMetadata:
        if tuple(sorted(set(self.declared_symbols))) != self.declared_symbols:
            raise ValueError("declared symbols must be unique and deterministically ordered")
        return self


class JavaInjectionCandidate(BaseModel):
    model_config = ConfigDict(frozen=True)

    type_name: str = Field(min_length=1)
    line: int = Field(ge=1)
    column: int = Field(ge=1)


class JavaArtifactMetadata(BaseModel):
    model_config = ConfigDict(frozen=True)

    package: str | None = Field(default=None, min_length=1)
    injection_candidates: tuple[JavaInjectionCandidate, ...] = ()

    @model_validator(mode="after")
    def validate_injection_candidates(self) -> JavaArtifactMetadata:
        if (
            tuple(sorted(set(self.injection_candidates), key=_java_injection_key))
            != self.injection_candidates
        ):
            raise ValueError(
                "Java injection candidates must be unique and deterministically ordered"
            )
        return self


class ParsedArtifact(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str = Field(min_length=1)
    path: str = Field(min_length=1)
    kind: ParsedArtifactKind
    language: str | None = Field(default=None, min_length=1)
    symbol: str | None = Field(default=None, min_length=1)
    symbols: tuple[str, ...] = ()
    angular: AngularArtifactMetadata | None = None
    java: JavaArtifactMetadata | None = None

    @model_validator(mode="after")
    def validate_identity_and_shape(self) -> ParsedArtifact:
        _validate_repository_relative_path(self.path, label="parsed artifact path")
        if self.id != stable_artifact_id(self.path, self.kind, self.symbol):
            raise ValueError("parsed artifact id is inconsistent with its stable identity")
        if tuple(sorted(set(self.symbols))) != self.symbols:
            raise ValueError("artifact symbols must be unique and deterministically ordered")
        angular_kind = self.kind in {
            ParsedArtifactKind.ANGULAR_COMPONENT,
            ParsedArtifactKind.ANGULAR_NG_MODULE,
        }
        if angular_kind is not (self.angular is not None):
            raise ValueError("Angular metadata must exist exactly for Angular artifacts")
        if angular_kind and self.symbol is None:
            raise ValueError("Angular artifacts require a declared symbol")
        java_kind = self.kind in {
            ParsedArtifactKind.JAVA_SOURCE,
            ParsedArtifactKind.SPRING_CONTROLLER,
            ParsedArtifactKind.SPRING_SERVICE,
            ParsedArtifactKind.SPRING_REPOSITORY,
            ParsedArtifactKind.JPA_ENTITY,
        }
        if java_kind is not (self.java is not None):
            raise ValueError("Java metadata must exist exactly for Java artifacts")
        if (
            self.kind
            in {
                ParsedArtifactKind.SPRING_CONTROLLER,
                ParsedArtifactKind.SPRING_SERVICE,
                ParsedArtifactKind.SPRING_REPOSITORY,
                ParsedArtifactKind.JPA_ENTITY,
            }
            and self.symbol is None
        ):
            raise ValueError("Spring and JPA artifacts require a declared symbol")
        return self


class ParserWarning(BaseModel):
    model_config = ConfigDict(frozen=True)

    path: str = Field(min_length=1)
    code: str = Field(min_length=1)
    message: str = Field(min_length=1)
    line: int | None = Field(default=None, ge=1)
    column: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def validate_path(self) -> ParserWarning:
        _validate_repository_relative_path(self.path, label="parser warning path")
        return self


def stable_artifact_id(
    path: str,
    kind: ParsedArtifactKind,
    symbol: str | None = None,
) -> str:
    _validate_repository_relative_path(path, label="artifact identity path")
    if symbol == "":
        raise ValueError("artifact identity symbol must not be empty")
    identity = "\0".join((path, kind.value, symbol or ""))
    return f"artifact_{hashlib.sha256(identity.encode('utf-8')).hexdigest()}"


def _binding_key(binding: ImportBinding) -> tuple[str, str, bool]:
    return (binding.imported_name, binding.local_name, binding.type_only)


def _java_injection_key(candidate: JavaInjectionCandidate) -> tuple[str, int, int]:
    return (candidate.type_name, candidate.line, candidate.column)
