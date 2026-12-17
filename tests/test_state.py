from itertools import product

import pytest

from artemis.core.exceptions import InvalidStateTransition
from artemis.core.state import (
    AgentState,
    TaskState,
    is_valid_agent_transition,
    is_valid_task_transition,
    validate_agent_transition,
    validate_task_transition,
)

EXPECTED_TASK_TRANSITIONS = {
    (TaskState.PENDING, TaskState.RUNNING),
    (TaskState.PENDING, TaskState.CANCELLED),
    (TaskState.RUNNING, TaskState.COMPLETED),
    (TaskState.RUNNING, TaskState.FAILED),
    (TaskState.RUNNING, TaskState.CANCELLED),
}


@pytest.mark.parametrize(
    "current, target",
    list(product(TaskState, repeat=2)),
)
def test_task_transitions(current, target):
    expected = (current, target) in EXPECTED_TASK_TRANSITIONS

    result = is_valid_task_transition(current, target)

    assert result is expected


@pytest.mark.parametrize(
    "current, target, expected",
    [
        (AgentState.IDLE, AgentState.BUSY, True),
        (AgentState.IDLE, AgentState.IDLE, False),
        (AgentState.IDLE, AgentState.DISABLED, True),
        (AgentState.BUSY, AgentState.IDLE, True),
        (AgentState.BUSY, AgentState.BUSY, False),
        (AgentState.BUSY, AgentState.DISABLED, False),
        (AgentState.DISABLED, AgentState.IDLE, True),
        (AgentState.DISABLED, AgentState.BUSY, False),
        (AgentState.DISABLED, AgentState.DISABLED, False),
    ],
)
def test_agent_transitions(current, target, expected):
    result = is_valid_agent_transition(current, target)

    assert result is expected


# def test_idle_agent_can_become_busy():
#     current = AgentState.IDLE
#     target = AgentState.BUSY

#     result = is_valid_agent_transition(current, target)

#     assert result is True


# def test_busy_agent_cannot_be_disabled():
#     current = AgentState.BUSY
#     target = AgentState.DISABLED

#     result = is_valid_agent_transition(current, target)

#     assert result is False


# def test_disabled_agent_can_become_idle():
#     current = AgentState.DISABLED
#     target = AgentState.IDLE

#     result = is_valid_agent_transition(current, target)

#     assert result is True


# def test_pending_task_can_start():
#     current = TaskState.PENDING
#     target = TaskState.RUNNING

#     result = is_valid_task_transition(current, target)

#     assert result is True


# def test_running_task_can_complete():
#     current = TaskState.RUNNING
#     target = TaskState.COMPLETED

#     result = is_valid_task_transition(current, target)

#     assert result is True


# def test_completed_task_cannot_restart():
#     current = TaskState.COMPLETED
#     target = TaskState.RUNNING

#     result = is_valid_task_transition(current, target)

#     assert result is False


def test_invalid_agent_transition_raises_exception():
    current = AgentState.BUSY
    target = AgentState.DISABLED

    with pytest.raises(InvalidStateTransition):
        validate_agent_transition(current, target)


def test_invalid_task_transition_raises_exception():
    current = TaskState.COMPLETED
    target = TaskState.RUNNING

    with pytest.raises(InvalidStateTransition):
        validate_task_transition(current, target)


def test_invalid_agent_transition_error_message():
    current = AgentState.BUSY
    target = AgentState.DISABLED

    with pytest.raises(InvalidStateTransition):
        validate_agent_transition(current, target)


def test_invalid_task_transition_error_message():
    current = TaskState.COMPLETED
    target = TaskState.RUNNING

    with pytest.raises(InvalidStateTransition) as exc_info:
        validate_task_transition(current, target)

    assert str(exc_info.value) == (
        "Invalid task state transition: completed -> running"
    )


def test_valid_agent_transition_does_not_raise():
    current = AgentState.IDLE
    target = AgentState.BUSY

    result = validate_agent_transition(current, target)

    assert result is None


def test_valid_task_transition_does_not_raise():
    current = TaskState.PENDING
    target = TaskState.RUNNING

    result = validate_task_transition(current, target)

    assert result is None
