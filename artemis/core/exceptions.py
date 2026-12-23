class ArtemisError(Exception):
    """Base exception for Artemis framework errors."""


class InvalidStateTransition(ArtemisError):
    """Raised when an invalid state transition is attempted."""


class InvalidAgentConfiguration(ArtemisError):
    """Raised when an invalid agent configuration is made."""


class InvalidTaskConfiguration(ArtemisError):
    """Raised when an invalid task configuration is made."""


class AgentRegistryError(ArtemisError):
    """Base exception for agent registry operations."""


class DuplicateAgentError(AgentRegistryError):
    """Existing agent is registered."""


class AgentNotFoundError(AgentRegistryError):
    """Agent is not found in the registry"""


class InvalidAgentRegistration(AgentRegistryError):
    """Invalid Agent object."""


class AgentRemovalError(AgentRegistryError):
    """Agent cannot be removed from registry."""


class TaskRegistryError(ArtemisError):
    """Base exception for task registry operations."""


class DuplicateTaskError(TaskRegistryError):
    """Duplicate task UUID."""


class TaskNotFoundError(TaskRegistryError):
    """Requested task does not exist."""


class InvalidTaskRegistration(TaskRegistryError):
    """Invalid object supplied for registration."""


class TaskRemovalError(TaskRegistryError):
    """Task cannot safely be removed."""


class SchedulerError(ArtemisError):
    """Base exception for scheduler operations."""


class InvalidSchedulerConfiguration(SchedulerError):
    """Raised when the scheduler receives an invalid configuration"""


class TaskExecutionError(ArtemisError):
    """Base exception for task execution operations."""


class InvalidExecutorConfiguration(TaskExecutionError):
    """Invalid execution engine configuration."""


class InvalidHandlerRegistration(TaskExecutionError):
    """Invalid execution handler supplied for registration."""


class DuplicateHandlerError(TaskExecutionError):
    """An execution handler is already registered."""


class HandlerNotFoundError(TaskExecutionError):
    """No execution handler exists for the requested operation."""
