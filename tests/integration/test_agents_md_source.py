from __future__ import annotations

from pathlib import Path

import pytest

from smc.adapters.filesystem.agents_md_source import FilesystemAgentsMdSource
from smc.application.ports.agents_md_source import AgentsMdSourceContent, AgentsMdSourceFailure
from smc.domain.agents_md_baseline_input_preparation import (
    CANONICAL_AGENTS_MD_MAX_SIZE_BYTES,
    AgentsMdBaselineInputPreparationFailureReason,
)


def test_reads_exact_root_agents_md_bytes_and_text(tmp_path: Path) -> None:
    content = "Prati pravila.\n"
    (tmp_path / "AGENTS.md").write_bytes(content.encode())

    result = FilesystemAgentsMdSource(tmp_path).read()

    assert isinstance(result, AgentsMdSourceContent)
    assert result.document_bytes == content.encode()
    assert result.text == content


@pytest.mark.parametrize(
    ("name", "expected"),
    (
        ("missing", AgentsMdBaselineInputPreparationFailureReason.MISSING_INPUT),
        ("directory", AgentsMdBaselineInputPreparationFailureReason.NON_REGULAR_INPUT),
        ("invalid", AgentsMdBaselineInputPreparationFailureReason.INVALID_UTF8),
        ("large", AgentsMdBaselineInputPreparationFailureReason.INPUT_TOO_LARGE),
    ),
)
def test_closes_unsafe_or_unavailable_inputs(
    tmp_path: Path, name: str, expected: AgentsMdBaselineInputPreparationFailureReason
) -> None:
    target = tmp_path / "AGENTS.md"
    if name == "directory":
        target.mkdir()
    elif name == "invalid":
        target.write_bytes(b"\xff")
    elif name == "large":
        target.write_bytes(b"x" * (CANONICAL_AGENTS_MD_MAX_SIZE_BYTES + 1))

    result = FilesystemAgentsMdSource(tmp_path).read()

    assert isinstance(result, AgentsMdSourceFailure)
    assert result.reason is expected


@pytest.mark.skipif(not hasattr(Path, "symlink_to"), reason="symlinks are unavailable")
def test_rejects_symlink_even_when_target_is_inside_repository(tmp_path: Path) -> None:
    target = tmp_path / "instructions.txt"
    target.write_text("rules", encoding="utf-8")
    try:
        (tmp_path / "AGENTS.md").symlink_to(target)
    except OSError as error:
        pytest.skip(f"symlink creation unavailable: {error}")

    result = FilesystemAgentsMdSource(tmp_path).read()

    assert isinstance(result, AgentsMdSourceFailure)
    assert result.reason is AgentsMdBaselineInputPreparationFailureReason.NON_REGULAR_INPUT
