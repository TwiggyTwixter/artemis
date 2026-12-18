class ArtemisError(Exception):
    """Base exception for Artemis framework errors."""


class InvalidStateTransition(ArtemisError):
    """Raised when an invalid state transition is attempted."""


class InvalidAgentConfiguration(ArtemisError):
    """Raised when an invalid configuration is made."""
