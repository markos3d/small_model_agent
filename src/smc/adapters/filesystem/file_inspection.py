from __future__ import annotations

import stat
from dataclasses import dataclass
from pathlib import Path

from smc.application.ports.source_repository import SourceSkipReason

_BINARY_SUFFIXES = frozenset(
    {
        ".7z",
        ".a",
        ".avi",
        ".bin",
        ".bmp",
        ".class",
        ".dll",
        ".doc",
        ".docx",
        ".eot",
        ".exe",
        ".gif",
        ".gz",
        ".ico",
        ".jar",
        ".jpeg",
        ".jpg",
        ".mov",
        ".mp3",
        ".mp4",
        ".o",
        ".otf",
        ".pdf",
        ".png",
        ".pyc",
        ".so",
        ".tar",
        ".ttf",
        ".war",
        ".webp",
        ".woff",
        ".woff2",
        ".xls",
        ".xlsx",
        ".zip",
    }
)
_ALLOWED_CONTROL_BYTES = frozenset({8, 9, 10, 12, 13})


@dataclass(frozen=True)
class InspectionFailure:
    reason: SourceSkipReason
    detail: str


def inspect_text_file(
    path: Path,
    *,
    max_size_bytes: int,
) -> tuple[str | None, InspectionFailure | None]:
    try:
        file_stat = path.stat()
    except OSError as exc:
        return None, InspectionFailure(SourceSkipReason.UNREADABLE, str(exc))

    if not stat.S_ISREG(file_stat.st_mode):
        return None, InspectionFailure(
            SourceSkipReason.UNREADABLE,
            "source is not a regular file",
        )

    size_bytes = file_stat.st_size
    if size_bytes > max_size_bytes:
        return None, InspectionFailure(
            SourceSkipReason.FILE_TOO_LARGE,
            f"file size {size_bytes} exceeds maximum {max_size_bytes} bytes",
        )

    if path.suffix.lower() in _BINARY_SUFFIXES:
        return None, InspectionFailure(
            SourceSkipReason.BINARY_FILE,
            f"file extension {path.suffix.lower()} is treated as binary",
        )

    try:
        with path.open("rb") as stream:
            content = stream.read(max_size_bytes + 1)
    except OSError as exc:
        return None, InspectionFailure(SourceSkipReason.UNREADABLE, str(exc))

    if len(content) > max_size_bytes:
        return None, InspectionFailure(
            SourceSkipReason.FILE_TOO_LARGE,
            f"file content exceeds maximum {max_size_bytes} bytes",
        )

    if _looks_binary(content):
        return None, InspectionFailure(
            SourceSkipReason.BINARY_FILE,
            "file content is detected as binary",
        )
    try:
        return content.decode("utf-8-sig"), None
    except UnicodeDecodeError as exc:
        return None, InspectionFailure(
            SourceSkipReason.INVALID_UTF8,
            f"UTF-8 decoding failed at byte {exc.start}",
        )


def _looks_binary(content: bytes) -> bool:
    if not content:
        return False
    if b"\x00" in content:
        return True
    control_count = sum(byte < 32 and byte not in _ALLOWED_CONTROL_BYTES for byte in content)
    return control_count / len(content) > 0.30
