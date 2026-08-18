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


class PatternProposalInputError(SmcError):
    """A pattern proposal request is syntactically or structurally invalid."""

    def __init__(self, code: str, message: str) -> None:
        if not code or not message:
            raise ValueError("pattern proposal input errors require a code and message")
        self.code = code
        super().__init__(message)


class PatternProposalRepositoryError(SmcError):
    """Repository state cannot support a reproducible pattern proposal."""

    def __init__(self, code: str, message: str) -> None:
        if not code or not message:
            raise ValueError("pattern proposal repository errors require a code and message")
        self.code = code
        super().__init__(message)


class BenchmarkRunPreconditionError(SmcError):
    """Workspace state cannot support one production benchmark suite run."""

    def __init__(self, code: str, message: str) -> None:
        if not code or not message:
            raise ValueError("benchmark run precondition errors require a code and message")
        self.code = code
        super().__init__(message)


class BenchmarkScoringSheetPreconditionError(SmcError):
    """Workspace state cannot support one read-only human scoring sheet."""

    def __init__(self, code: str, message: str) -> None:
        if not code or not message:
            raise ValueError("benchmark scoring sheet preconditions require a code and message")
        self.code = code
        super().__init__(message)


class BenchmarkScoringSheetSubmissionPreconditionError(SmcError):
    """Workspace state cannot support one completed scoring-sheet submission."""

    def __init__(self, code: str, message: str) -> None:
        if not code or not message:
            raise ValueError("benchmark scoring sheet submission requires a code and message")
        self.code = code
        super().__init__(message)


class BenchmarkAuthenticatedScoringSheetSubmissionPreconditionError(SmcError):
    """Workspace state cannot support authenticated scoring-sheet submission."""

    def __init__(self, code: str, message: str) -> None:
        if not code or not message:
            raise ValueError("authenticated scoring sheet submission requires a code and message")
        self.code = code
        super().__init__(message)


class BenchmarkScorerProvenanceReportPreconditionError(SmcError):
    """Workspace state cannot support a read-only scorer provenance report."""

    def __init__(self, code: str, message: str) -> None:
        if not code or not message:
            raise ValueError("scorer provenance report requires a code and message")
        self.code = code
        super().__init__(message)


class BenchmarkHumanScoringReportPreconditionError(SmcError):
    """Workspace state cannot support one read-only human scoring report."""

    def __init__(self, code: str, message: str) -> None:
        if not code or not message:
            raise ValueError("benchmark human scoring report requires a code and message")
        self.code = code
        super().__init__(message)


class BenchmarkHumanScoreAggregationPreconditionError(SmcError):
    """Workspace state cannot support read-only human-score aggregation."""

    def __init__(self, code: str, message: str) -> None:
        if not code or not message:
            raise ValueError("benchmark human-score aggregation requires a code and message")
        self.code = code
        super().__init__(message)


class BenchmarkHumanScoreComparisonPreconditionError(SmcError):
    """Workspace state cannot support read-only human-score comparison."""

    def __init__(self, code: str, message: str) -> None:
        if not code or not message:
            raise ValueError("benchmark human-score comparison requires a code and message")
        self.code = code
        super().__init__(message)


class BenchmarkHumanScoreComparisonReportPreconditionError(SmcError):
    """Workspace state cannot support a human-score comparison report."""

    def __init__(self, code: str, message: str) -> None:
        if not code or not message:
            raise ValueError("benchmark human-score comparison report requires a code and message")
        self.code = code
        super().__init__(message)
