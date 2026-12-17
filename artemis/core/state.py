from enum import StrEnum

from artemis.core.exceptions import InvalidStateTransition


class AgentState(StrEnum):
    IDLE = "idle"
    BUSY = "busy"
    DISABLED = "disabled"


class TaskState(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


AGENT_TRANSITIONS: dict[AgentState, set[AgentState]] = {
    AgentState.IDLE: {
        AgentState.BUSY,
        AgentState.DISABLED,
    },
    AgentState.BUSY: {
        AgentState.IDLE,
    },
    AgentState.DISABLED: {AgentState.IDLE},
}

TASK_TRANSITIONS: dict[TaskState, set[TaskState]] = {
    TaskState.PENDING: {
        TaskState.RUNNING,
        TaskState.CANCELLED,
    },
    TaskState.RUNNING: {
        TaskState.COMPLETED,
        TaskState.FAILED,
        TaskState.CANCELLED,
    },
    TaskState.FAILED: set(),
    TaskState.COMPLETED: set(),
    TaskState.CANCELLED: set(),
}


def is_valid_agent_transition(
    current: AgentState,
    target: AgentState,
) -> bool:
    return target in AGENT_TRANSITIONS[current]


def validate_agent_transition(
    current: AgentState,
    target: AgentState,
) -> None:
    if not is_valid_agent_transition(current, target):
        raise InvalidStateTransition(
            f"Invalid agent state transition: {current} - > {target}"
        )


def is_valid_task_transition(
    current: TaskState,
    target: TaskState,
) -> bool:
    return target in TASK_TRANSITIONS[current]


def validate_task_transition(
    current: TaskState,
    target: TaskState,
) -> None:
    if not is_valid_task_transition(current, target):
        raise InvalidStateTransition(
            f"Invalid task state transition: {current} -> {target}"
        )
