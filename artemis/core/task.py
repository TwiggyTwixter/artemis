from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from artemis.core.exceptions import InvalidStateTransition, InvalidTaskConfiguration
from artemis.core.state import TaskState, validate_task_transition


@dataclass
class Task:
    title: str
    description: str
    id: UUID = field(default_factory=uuid4)
    _assigned_agent_id: UUID | None = field(default=None, init=False, repr=False)
    _state: TaskState = field(
        default=TaskState.PENDING,
        init=False,
        repr=False,
    )
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    required_capabilities: set[str] = field(default_factory=set)
    _started_at: datetime | None = field(default=None, init=False, repr=False)
    _completed_at: datetime | None = field(default=None, init=False, repr=False)
    _result: str | None = field(default=None, init=False, repr=False)
    _error: str | None = field(default=None, init=False, repr=False)

    @property
    def assigned_agent_id(self) -> UUID | None:
        return self._assigned_agent_id

    @property
    def state(self) -> TaskState:
        return self._state

    @property
    def started_at(self) -> datetime | None:
        return self._started_at

    @property
    def completed_at(self) -> datetime | None:
        return self._completed_at

    @property
    def result(self) -> str | None:
        return self._result

    @property
    def error(self) -> str | None:
        return self._error

    def __post_init__(self) -> None:
        if not isinstance(self.title, str) or not self.title.strip():
            raise InvalidTaskConfiguration("Task title must be a non-empty string")
        if not isinstance(self.description, str) or not self.description.strip():
            raise InvalidTaskConfiguration(
                "Task description must be a non-empty string"
            )
        if not isinstance(self.id, UUID):
            raise InvalidTaskConfiguration("Task id must be a UUID")
        if not isinstance(self.created_at, datetime):
            raise InvalidTaskConfiguration(
                "Task creation timestamp must be a datetime object"
            )
        if self.created_at.utcoffset() != timedelta(0):
            raise InvalidTaskConfiguration("Task creation timestamp must be in UTC")
        if not isinstance(self.required_capabilities, set):
            raise InvalidTaskConfiguration("Task required capabilities must be a set")
        for capability in self.required_capabilities:
            if not isinstance(capability, str) or not capability.strip():
                raise InvalidTaskConfiguration(
                    "Task required capabilities must contain only non-empty strings"
                )

    def assign(self, agent_id: UUID) -> None:
        if not isinstance(agent_id, UUID):
            raise InvalidTaskConfiguration("Assigned agent id must be a UUID")
        if self.state != TaskState.PENDING:
            raise InvalidStateTransition("Only pending tasks can be assigned")

        self._assigned_agent_id = agent_id

    def start(self) -> None:
        current_state = self.state
        new_state = TaskState.RUNNING

        validate_task_transition(current_state, new_state)

        if self.assigned_agent_id is None:
            raise InvalidTaskConfiguration(
                "Cannot start a task without an assigned agent"
            )

        self._started_at = datetime.now(UTC)
        self._state = new_state

    def complete(self, result: str) -> None:
        validate_task_transition(self.state, TaskState.COMPLETED)

        if not isinstance(result, str) or not result.strip():
            raise InvalidTaskConfiguration("Task result must be a non-empty string")

        self._result = result
        self._completed_at = datetime.now(UTC)
        self._state = TaskState.COMPLETED

    def fail(self, error: str) -> None:
        validate_task_transition(self.state, TaskState.FAILED)

        if not isinstance(error, str) or not error.strip():
            raise InvalidTaskConfiguration("Task error must be a non-empty string")

        self._error = error
        self._state = TaskState.FAILED

    def cancel(self) -> None:
        validate_task_transition(self.state, TaskState.CANCELLED)

        self._state = TaskState.CANCELLED
