from enum import IntEnum


class ExitCode(IntEnum):
    SUCCESS = 0
    GENERAL_FAILURE = 1
    INVALID_CONFIGURATION = 2
    REPOSITORY_ANALYSIS_FAILURE = 3
