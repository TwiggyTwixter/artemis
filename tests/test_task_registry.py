from uuid import uuid4

import pytest

from artemis.core.exceptions import (
    DuplicateTaskError,
    InvalidTaskRegistration,
    TaskNotFoundError,
    TaskRegistryError,
    TaskRemovalError,
)
from artemis.core.state import TaskState
from artemis.core.task import Task
from artemis.core.task_registry import TaskRegistry


@pytest.fixture
def registry() -> TaskRegistry:
    return TaskRegistry()


@pytest.fixture
def dns() -> Task:
    return Task("DNS Check", "Investigate DNS resolution")


@pytest.fixture
def firewall() -> Task:
    return Task("Firewall Review", "Review firewall rules")


def test_task_registry_initialisation(registry: TaskRegistry) -> None:
    assert len(registry) == 0
    assert registry.list_tasks() == []
    assert registry.get_pending_tasks() == []
    assert registry.find_by_state(TaskState.PENDING) == []
    assert registry.find_by_agent(uuid4()) == []
    assert uuid4() not in registry


def test_task_registry_instances_are_independent(
    registry: TaskRegistry, dns: Task
) -> None:
    registry2 = TaskRegistry()

    registry.register(dns)

    assert len(registry) == 1
    assert len(registry2) == 0
    assert dns.id not in registry2


def test_task_registry_can_register_tasks(
    registry: TaskRegistry, dns: Task, firewall: Task
) -> None:
    registry.register(dns)
    registry.register(firewall)

    assert len(registry) == 2
    assert dns.id in registry
    assert firewall.id in registry
    assert dns in registry.list_tasks()
    assert firewall in registry.list_tasks()
    assert dns.state == TaskState.PENDING
    assert dns.assigned_agent_id is None
    assert firewall.state == TaskState.PENDING
    assert firewall.assigned_agent_id is None
    assert registry.get(dns.id) is dns
    assert registry.get(firewall.id) is firewall


@pytest.mark.parametrize("invalid_task", [None, 123, "DNS Check", True, [], {}])
def test_task_registry_rejects_invalid_task(
    registry: TaskRegistry, invalid_task: object
) -> None:
    with pytest.raises(InvalidTaskRegistration) as exc_info:
        registry.register(invalid_task)

    assert str(exc_info.value) == "Only Task instances can be registered"
    assert len(registry) == 0


def test_task_registry_rejects_duplicate_uuid(
    dns: Task, registry: TaskRegistry
) -> None:
    registry.register(dns)
    task = Task("Check Hostname", "Is this valid?", id=dns.id)

    with pytest.raises(DuplicateTaskError) as exc_inf:
        registry.register(task)

    assert str(exc_inf.value) == f"Task with id {task.id} is already registered"
    assert len(registry) == 1
    assert registry.get(dns.id) is dns


def test_task_registry_rejects_missing_task(registry: TaskRegistry) -> None:
    task_id = uuid4()

    with pytest.raises(TaskNotFoundError) as exc_info:
        registry.get(task_id)

    assert str(exc_info.value) == f"Task id {task_id} was not found"
    assert len(registry) == 0


@pytest.mark.parametrize("invalid_id", [None, 123, "invalid", True, [], str(uuid4())])
def test_task_registry_rejects_invalid_lookup_id(
    registry: TaskRegistry, invalid_id: object
) -> None:
    with pytest.raises(TaskRegistryError) as exc_info:
        registry.get(invalid_id)

    assert str(exc_info.value) == "Task id must be a UUID"
    assert len(registry) == 0


@pytest.mark.parametrize("invalid_id", [None, 123, "invalid", True, [], str(uuid4())])
def test_task_registry_membership_rejects_invalid_id(
    registry: TaskRegistry, invalid_id: object
) -> None:
    assert invalid_id not in registry


def test_task_registry_list_is_independent(
    registry: TaskRegistry, dns: Task, firewall: Task
) -> None:
    registry.register(dns)
    registry.register(firewall)

    task_list = registry.list_tasks()

    assert len(task_list) == 2

    task_list.clear()

    assert len(task_list) == 0
    assert len(registry) == 2
    assert firewall.id in registry
    assert dns.id in registry
    assert registry.get(dns.id) is dns
    assert registry.get(firewall.id) is firewall


def test_task_registry_finds_tasks_by_state(
    registry: TaskRegistry, dns: Task, firewall: Task
) -> None:
    routing = Task("Routing Check", "Inspect routes")
    monitoring = Task("Monitoring", "Check system health")
    security = Task("Security Scan", "Review security logs")

    registry.register(dns)
    registry.register(firewall)
    registry.register(routing)
    registry.register(monitoring)
    registry.register(security)

    firewall.assign(uuid4())
    firewall.start()

    routing.assign(uuid4())
    routing.start()
    routing.complete("Routes are correct")

    monitoring.assign(uuid4())
    monitoring.start()
    monitoring.fail("Computer died")

    security.cancel()

    assert registry.find_by_state(TaskState.PENDING) == [dns]
    assert registry.find_by_state(TaskState.RUNNING) == [firewall]
    assert registry.find_by_state(TaskState.COMPLETED) == [routing]
    assert registry.find_by_state(TaskState.FAILED) == [monitoring]
    assert registry.find_by_state(TaskState.CANCELLED) == [security]
    assert len(registry) == 5


@pytest.mark.parametrize(
    "invalid_state", ["pending", "running", "", None, 123, True, []]
)
def test_task_registry_rejects_invalid_state(
    registry: TaskRegistry, invalid_state: object
) -> None:
    with pytest.raises(TaskRegistryError) as exc_info:
        registry.find_by_state(invalid_state)

    assert str(exc_info.value) == "State must be a TaskState"
    assert len(registry) == 0


def test_task_registry_finds_tasks_by_agent(
    registry: TaskRegistry, dns: Task, firewall: Task
) -> None:
    athena_id = uuid4()
    apollo_id = uuid4()

    routing = Task("Routing", "Inspect Routes")
    monitoring = Task("System Health", "Check hostname")

    registry.register(dns)
    dns.assign(athena_id)
    registry.register(firewall)
    firewall.assign(apollo_id)
    registry.register(routing)
    routing.assign(athena_id)
    registry.register(monitoring)

    assert registry.find_by_agent(athena_id) == [dns, routing]
    assert registry.find_by_agent(apollo_id) == [firewall]
    assert registry.find_by_agent(uuid4()) == []
    assert len(registry) == 4


@pytest.mark.parametrize("invalid_id", [None, 123, "invalid", True, [], str(uuid4())])
def test_task_registry_rejects_invalid_agent_id(
    registry: TaskRegistry, invalid_id: object
) -> None:
    with pytest.raises(TaskRegistryError) as exc_info:
        registry.find_by_agent(invalid_id)

    assert str(exc_info.value) == "Agent id must be a UUID"
    assert len(registry) == 0


def test_task_registry_reflects_task_state_changes(
    registry: TaskRegistry, dns: Task
) -> None:
    registry.register(dns)
    assert registry.get_pending_tasks() == [dns]
    dns.assign(uuid4())
    assert registry.get_pending_tasks() == [dns]
    dns.start()
    dns.complete("DNS resolved")

    assert registry.find_by_state(TaskState.COMPLETED) == [dns]
    assert len(registry) == 1
    assert registry.get(dns.id) is dns


def test_task_registry_reflects_task_reassignment(
    registry: TaskRegistry, dns: Task
) -> None:
    agent_id1 = uuid4()
    agent_id2 = uuid4()

    registry.register(dns)
    dns.assign(agent_id1)

    assert registry.find_by_agent(agent_id1) == [dns]
    assert registry.find_by_agent(agent_id2) == []

    dns.assign(agent_id2)

    assert registry.find_by_agent(agent_id1) == []
    assert registry.find_by_agent(agent_id2) == [dns]
    assert len(registry) == 1
    assert dns.state == TaskState.PENDING


@pytest.mark.parametrize(
    "state", [TaskState.COMPLETED, TaskState.FAILED, TaskState.CANCELLED]
)
def test_task_registry_can_unregister_terminal_task(
    registry: TaskRegistry, dns: Task, state: TaskState
) -> None:
    registry.register(dns)
    dns.assign(uuid4())
    dns.start()

    if state == TaskState.COMPLETED:
        dns.complete("DNS Resolved")
    elif state == TaskState.FAILED:
        dns.fail("DNS unreachable")
    elif state == TaskState.CANCELLED:
        dns.cancel()

    result = dns.result
    error = dns.error

    registry.unregister(dns.id)

    assert dns.state == state
    assert dns.result == result
    assert dns.error == error
    assert len(registry) == 0
    assert dns.id not in registry
    assert registry.list_tasks() == []


@pytest.mark.parametrize("state", [TaskState.PENDING, TaskState.RUNNING])
def test_task_registry_cannot_unregister_active_task(
    registry: TaskRegistry, state: TaskState, dns: Task
) -> None:
    registry.register(dns)

    if state == TaskState.RUNNING:
        dns.assign(uuid4())
        dns.start()

    assigned_agent_id = dns.assigned_agent_id
    started_at = dns.started_at

    with pytest.raises(TaskRemovalError) as exc_info:
        registry.unregister(dns.id)

    assert (
        str(exc_info.value)
        == f"Cannot remove task with id {dns.id} while in state {state}"
    )
    assert len(registry) == 1
    assert dns.id in registry
    assert registry.get(dns.id) is dns
    assert dns.assigned_agent_id == assigned_agent_id
    assert dns.started_at == started_at
    assert dns.state == state


def test_task_registry_cannot_unregister_missing_task(
    registry: TaskRegistry, dns: Task
) -> None:
    registry.register(dns)
    task_id = uuid4()

    with pytest.raises(TaskNotFoundError) as exc_info:
        registry.unregister(task_id)

    assert str(exc_info.value) == f"Task id {task_id} was not found"
    assert len(registry) == 1
    assert dns.id in registry
    assert registry.get(dns.id) is dns


@pytest.mark.parametrize("invalid_id", [None, 123, "invalid", True, [], str(uuid4())])
def test_task_registry_rejects_invalid_removal_id(
    registry: TaskRegistry, dns: Task, invalid_id: object
) -> None:
    registry.register(dns)

    with pytest.raises(TaskRegistryError) as exc_info:
        registry.unregister(invalid_id)

    assert str(exc_info.value) == "Task id must be a UUID"
    assert len(registry) == 1
    assert dns.id in registry
    assert registry.get(dns.id) is dns
