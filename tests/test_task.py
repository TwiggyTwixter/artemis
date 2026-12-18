from datetime import UTC, datetime, timedelta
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


def test_task_custom_initialization():
    title = "Network Outage"
    description = "Investigate connectivity failure"
    task_id = uuid4()
    created_at = datetime.now(UTC)

    task = Task(title=title, description=description, id=task_id, created_at=created_at)

    assert task.title == title
    assert task.description == description
    assert task.id == task_id
    assert task.created_at == created_at
    assert task.state == TaskState.PENDING
    assert task.assigned_agent_id is None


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
        Task(title,invalid_description)

    assert str(exc_info.value) == "Task description must be a non-empty string"

@pytest.mark.parametrize("invalid_id", ["invalid", str(uuid4()), 123, None, True, []])
def test_task_invalid_id(invalid_id):
    title = "DNS"
    description = "Investigate"

    with pytest.raises(InvalidTaskConfiguration) as exc_info:
        Task(title, description, id=invalid_id)

    assert str(exc_info.value) == "Task id must be a UUID"


@pytest.mark.parametrize("invalid_timestamp", ["invalid", "2026-01-01T12:00:00+00:00", None, 123, True, []])
def test_task_invalid_timestamp_type(invalid_timestamp):
    title = "DNS"
    description = "Investigate"

    with pytest.raises(InvalidTaskConfiguration) as exc_info:
        Task(title, description, created_at=invalid_timestamp)

    assert str(exc_info.value) == "Task creation timestamp must be a datetime object"