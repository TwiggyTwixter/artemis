from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest

from artemis.core.exceptions import InvalidStateTransition, InvalidTaskConfiguration
from artemis.core.state import TaskState
from artemis.core.task import Task


def test_task_default_initialization():
    title = "DNS Issue"
    description = "Investigate DNS"

    task = Task(title, description)

    assert task.title == title
    assert task.description == description
    assert isinstance(task.id, UUID)
    assert task.state == TaskState.PENDING
    assert task.assigned_agent_id is None
    assert task.completed_at is None
    assert task.result is None
    assert task.started_at is None
    assert task.error is None
    assert isinstance(task.created_at, datetime)
    assert task.created_at.utcoffset() == timedelta()
    assert task.required_capabilities == set()


def test_task_custom_initialization():
    title = "Network Outage"
    description = "Investigate connectivity failure"
    task_id = uuid4()
    created_at = datetime.now(UTC)
    required_capabilities = {"dns", "routing"}

    task = Task(
        title=title,
        description=description,
        id=task_id,
        created_at=created_at,
        required_capabilities=required_capabilities,
    )

    assert task.title == title
    assert task.description == description
    assert task.id == task_id
    assert task.created_at == created_at
    assert task.state == TaskState.PENDING
    assert task.assigned_agent_id is None
    assert task.required_capabilities == required_capabilities


def test_task_required_capabilities_are_independent() -> None:
    task1 = Task("DNS", "Investigate")
    task2 = Task("Intrusion Detected", "Investigate")

    task1.required_capabilities.add("dns")

    assert task1.required_capabilities == {"dns"}
    assert task2.required_capabilities == set()


@pytest.mark.parametrize(
    "invalid_capabilities", [None, [], {}, "dns", 123, ("dns", "routing")]
)
def test_task_rejects_invalid_required_capabilities_type(
    invalid_capabilities: object,
) -> None:
    with pytest.raises(InvalidTaskConfiguration) as exc_info:
        Task(
            "DNS Issue",
            "Investigate and Resolve",
            required_capabilities=invalid_capabilities,
        )

    assert str(exc_info.value) == "Task required capabilities must be a set"


@pytest.mark.parametrize(
    "invalid_capabilities",
    [{""}, {"  "}, {123}, {None}, {True}, {"dns", 123}, {"dns", ""}, {"dns", "  "}],
)
def test_task_rejects_invalid_required_capability_contents(
    invalid_capabilities: set[object],
) -> None:
    with pytest.raises(InvalidTaskConfiguration) as exc_info:
        Task("DNS", "Investigate", required_capabilities=invalid_capabilities)

    assert (
        str(exc_info.value)
        == "Task required capabilities must contain only non-empty strings"
    )


def test_task_unique_ids():
    title = "DNS Issue"
    description = "Investigate DNS failures"

    task1 = Task(title=title, description=description)
    task2 = Task(title=title, description=description)

    assert isinstance(task1.id, UUID)
    assert isinstance(task2.id, UUID)
    assert task1.id != task2.id


def test_task_creation_timestamp():
    title = "DNS Issue"
    description = "Investigate DNS failures"

    before = datetime.now(UTC)

    task = Task(title, description)

    after = datetime.now(UTC)

    assert before <= task.created_at <= after
    assert task.created_at.utcoffset() == timedelta(0)


@pytest.mark.parametrize("invalid_title", ["", "   ", None, 123, True, []])
def test_task_invalid_title(invalid_title):
    description = "Investigate"

    with pytest.raises(InvalidTaskConfiguration) as exc_info:
        Task(invalid_title, description)

    assert str(exc_info.value) == "Task title must be a non-empty string"


@pytest.mark.parametrize("invalid_description", ["", "  ", None, 123, True, []])
def test_task_invalid_description(invalid_description):
    title = "DNS Issue"

    with pytest.raises(InvalidTaskConfiguration) as exc_info:
        Task(title, invalid_description)

    assert str(exc_info.value) == "Task description must be a non-empty string"


@pytest.mark.parametrize("invalid_id", ["invalid", str(uuid4()), 123, None, True, []])
def test_task_invalid_id(invalid_id):
    title = "DNS"
    description = "Investigate"

    with pytest.raises(InvalidTaskConfiguration) as exc_info:
        Task(title, description, id=invalid_id)

    assert str(exc_info.value) == "Task id must be a UUID"


@pytest.mark.parametrize(
    "invalid_timestamp", ["invalid", "2026-01-01T12:00:00+00:00", None, 123, True, []]
)
def test_task_invalid_timestamp_type(invalid_timestamp):
    title = "DNS"
    description = "Investigate"

    with pytest.raises(InvalidTaskConfiguration) as exc_info:
        Task(title, description, created_at=invalid_timestamp)

    assert str(exc_info.value) == "Task creation timestamp must be a datetime object"


@pytest.mark.parametrize(
    "invalid_timestamp",
    [
        datetime(2026, 12, 18, 12, 0),
        datetime(2026, 12, 18, 12, 0, tzinfo=timezone(timedelta(hours=2))),
        datetime(2026, 12, 18, 12, 0, tzinfo=(timezone(timedelta(hours=-5)))),
    ],
)
def test_task_invalid_timestamp_timezone(invalid_timestamp):
    title = "DNS Issue"
    description = "Investigate"

    with pytest.raises(InvalidTaskConfiguration) as exc_info:
        Task(title, description, created_at=invalid_timestamp)

    assert str(exc_info.value) == "Task creation timestamp must be in UTC"


def test_task_successful_assignment():
    assigned_agent = uuid4()
    title = "DNS"
    description = "investigate"

    task = Task(title, description)

    task.assign(assigned_agent)

    assert isinstance(task.assigned_agent_id, UUID)
    assert task.assigned_agent_id == assigned_agent
    assert task.state == TaskState.PENDING
    assert task.started_at is None
    assert task.completed_at is None


@pytest.mark.parametrize("agent_id", [123, "", " ", str(uuid4()), True, []])
def test_task_assignment_rejects_invalid_agent_id(agent_id):
    title = "DNS Issue"
    description = "Investigate"

    task = Task(title, description)

    with pytest.raises(InvalidTaskConfiguration) as exc_info:
        task.assign(agent_id)

    assert str(exc_info.value) == "Assigned agent id must be a UUID"
    assert task.assigned_agent_id is None
    assert task.state == TaskState.PENDING
    assert task.started_at is None
    assert task.completed_at is None


def test_task_can_be_reassigned_while_pending():
    title = "DNS Issue"
    description = "Investigate"

    task = Task(title, description)

    agent1 = uuid4()
    agent2 = uuid4()

    task.assign(agent1)

    assert task.assigned_agent_id == agent1

    task.assign(agent2)

    assert task.assigned_agent_id == agent2
    assert task.state == TaskState.PENDING
    assert task.started_at is None
    assert task.completed_at is None


def test_task_cannot_be_reassigned_while_running():
    title = "DNS Issue"
    description = "Investigate"

    agent1 = uuid4()
    agent2 = uuid4()

    task = Task(title, description)

    task.assign(agent1)
    task.start()

    started_at = task.started_at

    with pytest.raises(InvalidStateTransition) as exc_info:
        task.assign(agent2)

    assert str(exc_info.value) == "Only pending tasks can be assigned"
    assert task.assigned_agent_id == agent1
    assert task.state == TaskState.RUNNING
    assert task.started_at == started_at
    assert task.completed_at is None


@pytest.mark.parametrize(
    "terminal_state", [TaskState.COMPLETED, TaskState.FAILED, TaskState.CANCELLED]
)
def test_task_cannot_be_assigned_in_terminal_state(terminal_state):
    title = "DNS Issue"
    description = "Investigate"

    agent1 = uuid4()
    agent2 = uuid4()

    task = Task(title, description)

    task.assign(agent1)
    task.start()

    if terminal_state == TaskState.COMPLETED:
        task.complete("Investigation successful")
    elif terminal_state == TaskState.FAILED:
        task.fail("DNS server unreachable")
    elif terminal_state == TaskState.CANCELLED:
        task.cancel()

    assert task.state == terminal_state

    with pytest.raises(InvalidStateTransition) as exc_info:
        task.assign(agent2)

    assert str(exc_info.value) == "Only pending tasks can be assigned"
    assert task.assigned_agent_id == agent1
    assert task.state == terminal_state


def test_task_can_be_started():
    title = "DNS"
    description = "investigate"

    agent = uuid4()

    task = Task(title, description)
    task.assign(agent)
    before = datetime.now(UTC)

    task.start()

    after = datetime.now(UTC)

    assert task.state == TaskState.RUNNING
    assert task.assigned_agent_id == agent
    assert isinstance(task.started_at, datetime)
    assert task.started_at.utcoffset() == timedelta(0)
    assert before <= task.started_at <= after
    assert task.completed_at is None
    assert task.result is None
    assert task.error is None


def test_task_cannot_start_without_assigned_agent():
    title = "DNS Issue"
    description = "Investigate"

    task = Task(title, description)

    with pytest.raises(InvalidTaskConfiguration) as exc_info:
        task.start()

    assert str(exc_info.value) == "Cannot start a task without an assigned agent"
    assert task.state == TaskState.PENDING
    assert task.assigned_agent_id is None
    assert task.started_at is None
    assert task.completed_at is None
    assert task.result is None
    assert task.error is None


def test_task_can_be_completed():
    title = "DNS Issue"
    description = "Investigate DNS"
    agent = uuid4()
    task = Task(title, description)

    task.assign(agent)

    task.start()

    started_at = task.started_at

    result = "completed successfully"
    before = datetime.now(UTC)
    task.complete(result)

    after = datetime.now(UTC)

    assert task.state == TaskState.COMPLETED
    assert task.assigned_agent_id == agent
    assert task.started_at == started_at
    assert isinstance(task.completed_at, datetime)
    assert task.completed_at.utcoffset() == timedelta(0)
    assert task.completed_at >= started_at
    assert before <= task.completed_at <= after
    assert task.result == result
    assert task.error is None


@pytest.mark.parametrize("invalid_result", ["", "  ", None, 123, True, []])
def test_task_cannot_complete_with_invalid_result(invalid_result):
    title = "DNS issue"
    description = "Investigate"
    agent = uuid4()

    task = Task(title, description)
    task.assign(agent)
    task.start()

    started_at = task.started_at

    with pytest.raises(InvalidTaskConfiguration) as exc_info:
        task.complete(invalid_result)

    assert str(exc_info.value) == "Task result must be a non-empty string"
    assert task.state == TaskState.RUNNING
    assert task.assigned_agent_id == agent
    assert task.started_at == started_at
    assert task.completed_at is None
    assert task.result is None
    assert task.error is None


def test_task_can_be_failed():
    title = "DNS issue"
    description = "Investigate"
    agent = uuid4()

    task = Task(title, description)
    task.assign(agent)
    task.start()

    started_at = task.started_at
    error = "DNS server unreachable"

    task.fail(error)

    assert task.state == TaskState.FAILED
    assert task.assigned_agent_id == agent
    assert task.started_at == started_at
    assert task.completed_at is None
    assert task.result is None
    assert task.error == error


@pytest.mark.parametrize("invalid_error", ["", "  ", 123, True, None, []])
def test_task_cannot_fail_with_invalid_error(invalid_error):
    agent = uuid4()
    task = Task("DNS Issue", "Investigate")

    task.assign(agent)
    task.start()

    started_at = task.started_at

    with pytest.raises(InvalidTaskConfiguration) as exc_info:
        task.fail(invalid_error)

    assert str(exc_info.value) == "Task error must be a non-empty string"
    assert task.state == TaskState.RUNNING
    assert task.assigned_agent_id == agent
    assert task.started_at == started_at
    assert task.completed_at is None
    assert task.result is None
    assert task.error is None


def test_pending_task_can_be_cancelled():
    task = Task("DNS Issue", "Investigate")
    task.cancel()

    assert task.state == TaskState.CANCELLED
    assert task.assigned_agent_id is None
    assert task.started_at is None
    assert task.completed_at is None
    assert task.result is None
    assert task.error is None


def test_running_task_can_be_cancelled():
    agent = uuid4()
    task = Task("DNS Issue", "Investigate")
    task.assign(agent)
    task.start()

    started_at = task.started_at
    task.cancel()

    assert task.state == TaskState.CANCELLED
    assert task.assigned_agent_id == agent
    assert task.started_at == started_at
    assert task.completed_at is None
    assert task.result is None
    assert task.error is None


def test_task_cannot_be_started_twice():
    agent = uuid4()
    task = Task("DNS Issue", "Investigate")
    task.assign(agent)
    task.start()

    started_at = task.started_at
    with pytest.raises(InvalidStateTransition) as exc_info:
        task.start()

    assert str(exc_info.value) == "Invalid task state transition: running -> running"
    assert task.state == TaskState.RUNNING
    assert task.assigned_agent_id == agent
    assert task.started_at == started_at
    assert task.completed_at is None
    assert task.result is None
    assert task.error is None


def test_pending_task_cannot_be_completed():
    agent = uuid4()
    task = Task("DNS Issue", "Investigate")
    task.assign(agent)

    with pytest.raises(InvalidStateTransition) as exc_info:
        task.complete("DNS Resolved")

    assert str(exc_info.value) == "Invalid task state transition: pending -> completed"
    assert task.state == TaskState.PENDING
    assert task.assigned_agent_id == agent
    assert task.started_at is None
    assert task.completed_at is None
    assert task.result is None
    assert task.error is None


def test_pending_task_cannot_be_failed():
    agent = uuid4()
    task = Task("DNS Issue", "Investigate")
    task.assign(agent)

    with pytest.raises(InvalidStateTransition) as exc_info:
        task.fail("DNS server unreachable")

    assert str(exc_info.value) == "Invalid task state transition: pending -> failed"
    assert task.state == TaskState.PENDING
    assert task.assigned_agent_id == agent
    assert task.started_at is None
    assert task.completed_at is None
    assert task.result is None
    assert task.error is None


@pytest.mark.parametrize(
    "terminal_state",
    [TaskState.COMPLETED, TaskState.FAILED, TaskState.CANCELLED],
)
@pytest.mark.parametrize(
    "target_state",
    [
        TaskState.RUNNING,
        TaskState.COMPLETED,
        TaskState.FAILED,
        TaskState.CANCELLED,
    ],
)
def test_task_terminal_states_are_final(terminal_state, target_state):
    agent = uuid4()
    task = Task("DNS Issue", "Investigate")
    task.assign(agent)
    task.start()

    if terminal_state == TaskState.COMPLETED:
        task.complete("DNS resolved")
    elif terminal_state == TaskState.FAILED:
        task.fail("DNS server unreachable")
    elif terminal_state == TaskState.CANCELLED:
        task.cancel()

    started_at = task.started_at
    completed_at = task.completed_at
    result = task.result
    error = task.error

    with pytest.raises(InvalidStateTransition) as exc_info:
        if target_state == TaskState.RUNNING:
            task.start()
        elif target_state == TaskState.COMPLETED:
            task.complete("New result")
        elif target_state == TaskState.FAILED:
            task.fail("New error")
        elif target_state == TaskState.CANCELLED:
            task.cancel()

    assert str(exc_info.value) == (
        f"Invalid task state transition: {terminal_state} -> {target_state}"
    )
    assert task.state == terminal_state
    assert task.assigned_agent_id == agent
    assert task.started_at == started_at
    assert task.completed_at == completed_at
    assert task.result == result
    assert task.error == error


@pytest.mark.parametrize(
    "attribute, value",
    [
        ("state", TaskState.RUNNING),
        ("assigned_agent_id", uuid4()),
        ("started_at", datetime.now(UTC)),
        ("completed_at", datetime.now(UTC)),
        ("result", "Fake result"),
        ("error", "Fake error"),
    ],
)
def test_task_properties_are_read_only(attribute, value):
    task = Task("DNS Issue", "Investigate")

    original_value = getattr(task, attribute)

    with pytest.raises(AttributeError):
        setattr(task, attribute, value)

    assert getattr(task, attribute) == original_value
