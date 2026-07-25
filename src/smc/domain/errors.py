from dataclasses import dataclass


class SmcError(Exception):
    """Base class for expected SMC failures."""


class ConfigurationError(SmcError):
    """Configuration could not be loaded or validated."""


class InitializationError(SmcError):
    """Project initialization failed."""


@dataclass(frozen=True, order=True)
class KnowledgeValidationIssue:
    path: str
    code: str
    message: str


class KnowledgeValidationError(SmcError):
    """One or more Markdown knowledge items could not be loaded safely."""

    def __init__(self, issues: tuple[KnowledgeValidationIssue, ...]) -> None:
        if not issues:
            raise ValueError("knowledge validation errors require at least one issue")
        self.issues = tuple(sorted(issues))
        summary = "; ".join(
            f"{issue.path} [{issue.code}]: {issue.message}" for issue in self.issues
        )
        super().__init__(f"knowledge validation failed: {summary}")


@dataclass(frozen=True, order=True)
class PatternValidationIssue:
    path: str
    code: str
    message: str


class PatternValidationError(SmcError):
    """One or more pattern metadata files could not be loaded safely."""

    def __init__(self, issues: tuple[PatternValidationIssue, ...]) -> None:
        if not issues:
            raise ValueError("pattern validation errors require at least one issue")
        self.issues = tuple(sorted(issues))
        summary = "; ".join(
            f"{issue.path} [{issue.code}]: {issue.message}" for issue in self.issues
        )
        super().__init__(f"pattern validation failed: {summary}")
