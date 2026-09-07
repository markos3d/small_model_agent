"""Bounded full-file edits with exact preimages and an explicit operator-owned scope."""

import hashlib
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def patch_digest(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def validate_patch_path(value: str) -> str:
    parts = value.split("/")
    if (
        not value
        or "\\" in value
        or ":" in value
        or any(part in ("", ".", "..") for part in parts)
        or any(ord(character) < 32 for character in value)
        or any(part.lower() in (".git", ".smc") for part in parts)
        or any(part.endswith((".", " ")) for part in parts)
    ):
        raise ValueError("invalid_patch_path")
    return value


class PatchFile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    path: str = Field(max_length=500)
    before: str = Field(max_length=200000)
    after: str = Field(max_length=200000)
    before_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    after_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")

    _path = field_validator("path")(validate_patch_path)

    @model_validator(mode="after")
    def validate_digests(self) -> "PatchFile":
        if (
            self.before == self.after
            or self.before_sha256 != patch_digest(self.before)
            or self.after_sha256 != patch_digest(self.after)
        ):
            raise ValueError("invalid_patch_evidence")
        return self


class ControlledPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: Literal["controlled_patch_v1"] = "controlled_patch_v1"
    repository_id: str
    commit_sha: str = Field(pattern=r"^[a-f0-9]{40}$")
    task: str = Field(min_length=1, max_length=20000)
    rationale: str = Field(min_length=8, max_length=4000)
    files: tuple[PatchFile, ...] = Field(min_length=1, max_length=8)

    @model_validator(mode="after")
    def validate_paths(self) -> "ControlledPatch":
        if not self.task.strip() or not self.rationale.strip():
            raise ValueError("blank_patch_description")
        paths = [item.path.casefold() for item in self.files]
        if len(set(paths)) != len(paths):
            raise ValueError("duplicate_patch_path")
        return self


class ProposedFile(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    path: str
    content: str = Field(max_length=200000)


class ModelPatchProposal(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    rationale: str = Field(min_length=8, max_length=4000)
    files: list[ProposedFile] = Field(min_length=1, max_length=8)
