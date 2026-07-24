class SmcError(Exception):
    """Base class for expected SMC failures."""


class ConfigurationError(SmcError):
    """Configuration could not be loaded or validated."""


class InitializationError(SmcError):
    """Project initialization failed."""
