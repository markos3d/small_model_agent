"""Experimental source admission, reusing indexed fingerprint reads and ignore policy."""

import stat
from pathlib import Path

from smc.adapters.filesystem.ignore_rules import RepositoryIgnoreRules
from smc.adapters.filesystem.planning_source import IndexedPlanningSource
from smc.application.plan_repository_task import PlanningFailure


class GuardedPlanningSource(IndexedPlanningSource):
    """Reject links (including internal junctions) and newly excluded indexed paths."""

    def _path(self, relative: str) -> Path:
        if (
            "\\" in relative
            or ":" in relative
            or any(part in ("", ".", "..") for part in relative.split("/"))
        ):
            raise PlanningFailure("source_unavailable")
        candidate = self._root
        for part in relative.split("/"):
            candidate /= part
            if candidate.is_symlink() or candidate.is_junction():
                raise PlanningFailure("source_unavailable")
        if not candidate.resolve(strict=True).is_relative_to(self._root):
            raise PlanningFailure("source_unavailable")
        if not stat.S_ISREG(candidate.stat().st_mode):
            raise PlanningFailure("source_unavailable")
        return candidate

    def _rules(self, path: str) -> RepositoryIgnoreRules:
        parents = list(reversed(Path(path).parents))
        for relative in (
            ".smcignore",
            *(str(p / ".gitignore").replace("\\", "/") for p in parents),
        ):
            candidate = self._root / relative
            if candidate.exists() or candidate.is_symlink() or candidate.is_junction():
                self._path(relative)
                # The shared loader must not silently accept unreadable/oversized rules.
                self._read(relative, 131072)
        rules = RepositoryIgnoreRules(self._root)
        for parent in parents:
            if str(parent) == ".":
                continue
            relative = parent.as_posix()
            if rules.decision(relative, is_directory=True):
                raise PlanningFailure("source_unavailable")
            rules = rules.with_gitignore(self._root / parent, relative)
        return rules

    def read(self, path: str) -> str:
        try:
            self._path(path)
            if self._rules(path).decision(path, is_directory=False):
                raise PlanningFailure("source_unavailable")
            result = super().read(path)
            self._path(path)
            return result
        except (OSError, RuntimeError, KeyError) as error:
            raise PlanningFailure("source_unavailable") from error
