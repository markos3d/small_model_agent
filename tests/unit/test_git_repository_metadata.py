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


def test_working_tree_status_excludes_generated_smc_state(tmp_path: Path) -> None:
    subprocess.run(["git", "-C", str(tmp_path), "init", "--quiet"], check=True)
    subprocess.run(
        ["git", "-C", str(tmp_path), "config", "user.name", "SMC Tests"],
        check=True,
    )
    subprocess.run(
        [
            "git",
            "-C",
            str(tmp_path),
            "config",
            "user.email",
            "smc-tests@example.invalid",
        ],
        check=True,
    )
    source = tmp_path / "source.ts"
    source.write_text("export const value = 1;\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True)
    subprocess.run(
        ["git", "-C", str(tmp_path), "commit", "--quiet", "-m", "fixture"],
        check=True,
    )
    metadata = GitRepositoryMetadata()

    assert metadata.working_tree_is_clean(tmp_path) is True
    runtime = tmp_path / ".smc/cache"
    runtime.mkdir(parents=True)
    (runtime / "state.json").write_text("{}\n", encoding="utf-8")
    assert metadata.working_tree_is_clean(tmp_path) is True
    source.write_text("export const value = 2;\n", encoding="utf-8")
    assert metadata.working_tree_is_clean(tmp_path) is False
