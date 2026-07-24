import subprocess
from pathlib import Path

from smc.adapters.git.repository_metadata import GitRepositoryMetadata


def test_repository_metadata_records_real_head_without_disclosing_root() -> None:
    root = Path(__file__).parents[2]
    expected = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--verify", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout.strip()

    descriptor = GitRepositoryMetadata().describe(root)

    assert descriptor.commit_sha == expected
    assert descriptor.id.startswith("repo_")
    assert len(descriptor.id) == len("repo_") + 64
    assert str(root.resolve()) not in descriptor.id
