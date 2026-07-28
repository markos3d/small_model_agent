from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

from smc.domain.repository import RepositoryDescriptor


class GitRepositoryMetadata:
    """Create a non-disclosing stable repository identity and optional Git SHA."""

    def describe(self, root: Path) -> RepositoryDescriptor:
        resolved = root.resolve(strict=True)
        identity_input = str(resolved).casefold() if _is_windows_path(resolved) else str(resolved)
        repository_id = f"repo_{hashlib.sha256(identity_input.encode('utf-8')).hexdigest()}"
        return RepositoryDescriptor(
            id=repository_id,
            root=resolved,
            commit_sha=self._commit_sha(resolved),
        )

    @staticmethod
    def working_tree_is_clean(root: Path) -> bool | None:
        """Return repository cleanliness while excluding generated `.smc` state."""

        try:
            completed = subprocess.run(
                [
                    "git",
                    "-C",
                    str(root.resolve(strict=True)),
                    "status",
                    "--porcelain=v1",
                    "--untracked-files=all",
                    "--",
                    ".",
                    ":(exclude).smc",
                    ":(exclude).smc/**",
                ],
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=5,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        if completed.returncode != 0:
            return None
        return not completed.stdout.strip()

    @staticmethod
    def _commit_sha(root: Path) -> str | None:
        try:
            completed = subprocess.run(
                ["git", "-C", str(root), "rev-parse", "--verify", "HEAD"],
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=5,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        candidate = completed.stdout.strip()
        if completed.returncode != 0 or len(candidate) != 40:
            return None
        if any(character not in "0123456789abcdefABCDEF" for character in candidate):
            return None
        return candidate.lower()


def _is_windows_path(path: Path) -> bool:
    return path.drive != ""
