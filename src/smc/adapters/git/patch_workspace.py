"""Exact UTF-8 edits of clean, tracked files, serialized by an OS-owned project lock."""

import os
import stat
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from smc.adapters.configuration.model import ExecutionConfig
from smc.adapters.git.repository_metadata import GitRepositoryMetadata
from smc.adapters.runners.patch_verification import run_verification
from smc.application.controlled_execution import PatchFailure
from smc.domain.controlled_patch import ControlledPatch, validate_patch_path


class GitPatchWorkspace:
    def __init__(self, root: Path, policy: ExecutionConfig | None = None) -> None:
        self._root = root.resolve(strict=True)
        self._policy = policy or ExecutionConfig()

    def _git(self, *arguments: str) -> bytes:
        result = subprocess.run(
            ["git", "-C", str(self._root), *arguments],
            capture_output=True,
            timeout=5,
            check=False,
        )
        if result.returncode:
            raise PatchFailure("git_unavailable")
        return result.stdout

    def identity(self) -> tuple[str, str]:
        top = Path(self._git("rev-parse", "--show-toplevel").decode("utf-8").strip()).resolve()
        if top != self._root:
            raise PatchFailure("git_root_required")
        repository = GitRepositoryMetadata().describe(self._root)
        if repository.commit_sha is None:
            raise PatchFailure("git_commit_required")
        return repository.id, repository.commit_sha

    def _path(self, relative: str) -> Path:
        validate_patch_path(relative)
        candidate = self._root
        for part in relative.split("/"):
            candidate = candidate / part
            if candidate.is_symlink() or candidate.is_junction():
                raise PatchFailure("linked_patch_path")
        if not candidate.resolve(strict=True).is_relative_to(self._root):
            raise PatchFailure("patch_path_outside_repository")
        info = candidate.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise PatchFailure("regular_patch_file_required")
        entries = self._git("ls-files", "--stage", "-z", "--", ":(literal)" + relative).split(
            b"\x00"
        )
        if len(entries) != 2 or not entries[0]:
            raise PatchFailure("tracked_patch_file_required")
        metadata, path = entries[0].split(b"\t", 1)
        mode, _, stage = metadata.split(b" ")
        if mode not in (b"100644", b"100755") or stage != b"0" or path.decode("utf-8") != relative:
            raise PatchFailure("tracked_patch_file_required")
        return candidate

    def read(self, path: str) -> str:
        candidate = self._path(path)
        with candidate.open("rb") as stream:
            data = stream.read(800001)
        if len(data) > 800000 or b"\x00" in data:
            raise PatchFailure("unsupported_patch_content")
        content = data.decode("utf-8")
        if len(content) > 200000:
            raise PatchFailure("unsupported_patch_content")
        return content

    def check(self, patch: ControlledPatch, *, rollback: bool = False) -> None:
        if self.identity() != (patch.repository_id, patch.commit_sha):
            raise PatchFailure("repository_changed")
        if not rollback and GitRepositoryMetadata.working_tree_is_clean(self._root) is not True:
            raise PatchFailure("clean_worktree_required")
        for item in patch.files:
            allowed = (item.before, item.after) if rollback else (item.before,)
            if self.read(item.path) not in allowed:
                raise PatchFailure("source_changed")
            if "\x00" in item.after:
                raise PatchFailure("unsupported_patch_content")

    def replace(self, path: str, expected: str, content: str) -> None:
        candidate = self._path(path)
        if self.read(path) != expected:
            raise PatchFailure("source_changed")
        mode = candidate.stat().st_mode
        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                dir=candidate.parent, prefix=".smc-patch-", delete=False
            ) as stream:
                temporary = Path(stream.name)
                stream.write(content.encode("utf-8"))
                stream.flush()
                os.fsync(stream.fileno())
            os.chmod(temporary, stat.S_IMODE(mode))
            if self.read(path) != expected:
                raise PatchFailure("source_changed")
            os.replace(temporary, self._path(path))
        finally:
            if temporary is not None and temporary.exists():
                temporary.unlink()

    @contextmanager
    def exclusive(self) -> Iterator[None]:
        metadata = self._root / ".smc"
        if metadata.is_symlink() or metadata.is_junction():
            raise PatchFailure("invalid_execution_store_path")
        metadata.mkdir(exist_ok=True)
        lock = metadata / "execution.lock"
        if lock.is_symlink() or lock.is_junction():
            raise PatchFailure("invalid_execution_store_path")
        with lock.open("a+b") as stream:
            if lock.stat().st_nlink != 1:
                raise PatchFailure("invalid_execution_store_path")
            if lock.stat().st_size == 0:
                stream.write(b"\x00")
                stream.flush()
            stream.seek(0)
            if sys.platform == "win32":
                import msvcrt

                try:
                    msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                except OSError as error:
                    raise PatchFailure("execution_busy") from error
            else:
                import fcntl

                try:
                    fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                except OSError as error:
                    raise PatchFailure("execution_busy") from error
            try:
                yield
            finally:
                stream.seek(0)
                if sys.platform == "win32":
                    msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(stream.fileno(), fcntl.LOCK_UN)

    def verify(self) -> list[dict[str, object]]:
        before = self._changed_paths()
        index_before = self._git("diff", "--cached", "--name-only", "-z")
        results = run_verification(self._root, self._policy)
        outside = sorted(self._changed_paths() - before)
        if outside:
            results.append(
                {"status": "failed", "reason": "verification_outside_scope", "paths": outside}
            )
        if self._git("diff", "--cached", "--name-only", "-z") != index_before:
            results.append({"status": "failed", "reason": "verification_changed_index"})
        return results

    def has_changes(self) -> bool:
        return GitRepositoryMetadata.working_tree_is_clean(self._root) is not True

    def _changed_paths(self) -> set[str]:
        changed = self._git(
            "ls-files",
            "--modified",
            "--deleted",
            "--others",
            "--exclude-standard",
            "-z",
            "--",
            ".",
            ":(exclude).smc",
            ":(exclude).smc/**",
        )
        return {path.decode("utf-8") for path in changed.split(b"\x00") if path}
