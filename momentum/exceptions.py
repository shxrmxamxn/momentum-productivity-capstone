"""Custom exception hierarchy for the Momentum application.

Catching ``MomentumError`` at the user-interface boundary guarantees that an
expected failure becomes a readable message instead of a traceback.
"""


class MomentumError(Exception):
    """Base class for all application-level errors."""


class ValidationError(MomentumError):
    """Raised when user-supplied data fails a domain rule."""


class TaskNotFoundError(MomentumError):
    """Raised when a task ID does not exist."""


class DuplicateTaskError(MomentumError):
    """Raised when a task ID or an equivalent task already exists."""


class StorageError(MomentumError):
    """Raised when a read/write/import/export operation cannot be completed."""


class AnalyticsError(MomentumError):
    """Raised when analytics cannot be produced from the available data."""
