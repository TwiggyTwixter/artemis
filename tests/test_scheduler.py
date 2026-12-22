from datetime import UTC, datetime
from uuid import uuid4

import pytest

from artemis.core.agent import Agent
from artemis.core.exceptions import (
    AgentNotFoundError,
    InvalidSchedulerConfiguration,
    InvalidTaskConfiguration,
    SchedulerError,
    TaskNotFoundError,
    TaskRegistryError,
)
from artemis.core.registry import AgentRegistry
from artemis.core.scheduler import TaskScheduler
from artemis.core.state import AgentState, TaskState
from artemis.core.task import Task
from artemis.core.task_registry import TaskRegistry


@pytest.fixture
def agent_registry() -> AgentRegistry:
    return AgentRegistry()


@pytest.fixture
def task_registry() -> TaskRegistry:
    return TaskRegistry()


@pytest.fixture
def scheduler(
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
) -> TaskScheduler:
    return TaskScheduler(agent_registry, task_registry)


@pytest.fixture
def athena() -> Agent:
    return Agent("Athena", "Network Engineer", capabilities={"dns", "routing"})


@pytest.fixture
def apollo() -> Agent:
    return Agent(
        "Apollo", "Security Analyst", capabilities={"firewall", "log_analysis"}
    )


@pytest.fixture
def dns() -> Task:
    return Task(
        "DNS Investigation",
        "Investigate DNS resolution failure",
        required_capabilities={"dns"},
    )


def test_scheduler_initialization(
    scheduler: TaskScheduler, agent_registry: AgentRegistry, task_registry: TaskRegistry
) -> None:
    assert isinstance(scheduler, TaskScheduler)
    assert isinstance(agent_registry, AgentRegistry)
    assert isinstance(task_registry, TaskRegistry)
    assert scheduler._agent_registry is agent_registry
    assert scheduler._task_registry is task_registry
    assert len(agent_registry) == 0
    assert len(task_registry) == 0


@pytest.mark.parametrize("invalid_registry", [None, 123, "invalid", True, [], {}])
def test_scheduler_rejects_invalid_agent_registry(
    task_registry: TaskRegistry, invalid_registry: object
) -> None:
    with pytest.raises(InvalidSchedulerConfiguration) as exc_info:
        TaskScheduler(invalid_registry, task_registry)

    assert str(exc_info.value) == "Agent registry must be an AgentRegistry instance"


@pytest.mark.parametrize("invalid_registry", [None, 123, "invalid", True, [], {}])
def test_scheduler_rejects_invalid_task_registry(
    agent_registry: AgentRegistry, invalid_registry: object
) -> None:
    with pytest.raises(InvalidSchedulerConfiguration) as exc_info:
        TaskScheduler(agent_registry, invalid_registry)

    assert str(exc_info.value) == "Task registry must be a TaskRegistry instance"


def test_scheduler_selects_qualified_agent(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    athena: Agent,
    apollo: Agent,
    dns: Task,
) -> None:
    agent_registry.register(apollo)
    agent_registry.register(athena)

    agent = scheduler.select_agent(dns)

    assert agent is athena
    assert athena.state == AgentState.IDLE
    assert apollo.state == AgentState.IDLE
    assert dns.state == TaskState.PENDING
    assert dns.assigned_agent_id is None


def test_scheduler_returns_none_when_no_agents_registered(
    scheduler: TaskScheduler, dns: Task
) -> None:
    assert scheduler.select_agent(dns) is None
    assert dns.state == TaskState.PENDING
    assert dns.assigned_agent_id is None


def test_scheduler_returns_none_when_no_agent_qualifies(
    scheduler: TaskScheduler, agent_registry: AgentRegistry, apollo: Agent, dns: Task
) -> None:
    agent_registry.register(apollo)

    assert len(agent_registry) == 1
    assert scheduler.select_agent(dns) is None
    assert apollo.state == AgentState.IDLE
    assert dns.state == TaskState.PENDING
    assert dns.assigned_agent_id is None


@pytest.mark.parametrize("state", [AgentState.BUSY, AgentState.DISABLED])
def test_scheduler_does_not_select_unavailable_agent(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    athena: Agent,
    dns: Task,
    state: object,
) -> None:
    agent_registry.register(athena)
    athena.transition_to(state)

    assert scheduler.select_agent(dns) is None
    assert athena.state == state
    assert dns.state == TaskState.PENDING
    assert dns.assigned_agent_id is None


def test_scheduler_requires_all_task_capabilities(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    athena: Agent,
    apollo: Agent,
) -> None:
    agent_registry.register(athena)
    agent_registry.register(apollo)

    task = Task(
        "DNS Compromised",
        "Investigate dns and firewall rules",
        required_capabilities={"dns", "firewall"},
    )

    assert scheduler.select_agent(task) is None

    athena.capabilities.add("firewall")

    assert scheduler.select_agent(task) is athena


def test_scheduler_selects_agent_for_unrestricted_task(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    athena: Agent,
    apollo: Agent,
) -> None:
    agent_registry.register(apollo)
    agent_registry.register(athena)

    task = Task("Test Task", "This is a test")

    assert scheduler.select_agent(task) is apollo


def test_scheduler_selects_first_qualified_agent(
    scheduler: TaskScheduler, agent_registry: AgentRegistry, athena: Agent, dns: Task
) -> None:
    zeus = Agent("Zeus", "SkyDaddy", capabilities={"dns"})

    agent_registry.register(zeus)
    agent_registry.register(athena)

    selection = scheduler.select_agent(dns)

    assert selection is zeus

    new_selection = scheduler.select_agent(dns)

    assert new_selection is zeus
    assert zeus.state is AgentState.IDLE
    assert athena.state is AgentState.IDLE


@pytest.mark.parametrize("invalid_task", [None, 123, "invalid", True, [], {}])
def test_scheduler_rejects_invalid_task_selection(
    scheduler: TaskScheduler, invalid_task: object
) -> None:

    with pytest.raises(SchedulerError) as exc_info:
        scheduler.select_agent(invalid_task)

    assert str(exc_info.value) == "Only Task instances can be scheduled"


def test_scheduler_can_assign_task(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)

    agent = scheduler.assign_task(dns.id)

    assert agent is athena
    assert dns.assigned_agent_id == athena.id
    assert dns.state is TaskState.PENDING
    assert agent.state is AgentState.IDLE
    assert dns.started_at is None
    assert agent_registry.get(athena.id) is athena
    assert task_registry.get(dns.id) is dns


def test_scheduler_leaves_task_unassigned_when_no_agent_qualifies(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    apollo: Agent,
    dns: Task,
) -> None:
    agent_registry.register(apollo)
    task_registry.register(dns)

    assert scheduler.assign_task(dns.id) is None
    assert dns.assigned_agent_id is None
    assert apollo.state is AgentState.IDLE
    assert dns.started_at is None
    assert dns.state == TaskState.PENDING


def test_scheduler_rejects_already_assigned_task(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)

    scheduler.assign_task(dns.id)

    with pytest.raises(SchedulerError) as exc_info:
        scheduler.assign_task(dns.id)

    assert str(exc_info.value) == "Task already has an assigned agent"
    assert dns.assigned_agent_id == athena.id
    assert dns.state is TaskState.PENDING
    assert athena.state is AgentState.IDLE


@pytest.mark.parametrize(
    "state",
    [TaskState.RUNNING, TaskState.COMPLETED, TaskState.FAILED, TaskState.CANCELLED],
)
def test_scheduler_cannot_assign_non_pending_task(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
    state: object,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)

    scheduler.assign_task(dns.id)
    scheduler.start_task(dns.id)

    if state == TaskState.COMPLETED:
        scheduler.complete_task(dns.id, "DNS Resolved")
    elif state == TaskState.FAILED:
        scheduler.fail_task(dns.id, "DNS server unreachable")
    elif state == TaskState.CANCELLED:
        scheduler.cancel_task(dns.id)

    assigned_agent_id = dns.assigned_agent_id
    started_at = dns.started_at
    completed_at = dns.completed_at
    result = dns.result
    error = dns.error
    agent_state = athena.state

    with pytest.raises(SchedulerError) as exc_info:
        scheduler.assign_task(dns.id)

    assert str(exc_info.value) == "Only pending tasks can be scheduled"
    assert dns.state == state
    assert athena.state == agent_state
    assert dns.assigned_agent_id == assigned_agent_id
    assert dns.started_at == started_at
    assert dns.completed_at == completed_at
    assert dns.result == result
    assert dns.error == error


def test_scheduler_cannot_assign_missing_task(scheduler: TaskScheduler) -> None:
    task = Task("This is a new one", "Tesing")

    with pytest.raises(TaskNotFoundError) as exc_info:
        scheduler.assign_task(task.id)

    assert str(exc_info.value) == f"Task id {task.id} was not found"


@pytest.mark.parametrize("task_id", [None, "invalid"])
def test_scheduler_rejects_invalid_assignment_id(
    scheduler: TaskScheduler, task_id: object
) -> None:
    with pytest.raises(TaskRegistryError) as exc_info:
        scheduler.assign_task(task_id)

    assert str(exc_info.value) == "Task id must be a UUID"


def test_scheduler_can_start_task(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)

    scheduler.assign_task(dns.id)

    before = datetime.now(UTC)
    scheduler.start_task(dns.id)
    after = datetime.now(UTC)

    assert dns.state is TaskState.RUNNING
    assert athena.state is AgentState.BUSY
    assert dns.assigned_agent_id == athena.id
    assert before <= dns.started_at <= after
    assert dns.completed_at is None
    assert dns.result is None
    assert dns.error is None
    assert len(agent_registry) == 1
    assert len(task_registry) == 1
    assert agent_registry.get(athena.id) is athena
    assert task_registry.get(dns.id) is dns


@pytest.mark.parametrize(
    "state",
    [TaskState.RUNNING, TaskState.COMPLETED, TaskState.FAILED, TaskState.CANCELLED],
)
def test_scheduler_cannot_start_non_pending_task(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
    state: TaskState,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)

    scheduler.assign_task(dns.id)
    scheduler.start_task(dns.id)

    if state == TaskState.COMPLETED:
        scheduler.complete_task(dns.id, "DNS Resolved")
    elif state == TaskState.FAILED:
        scheduler.fail_task(dns.id, "DNS server unreachable")
    elif state == TaskState.CANCELLED:
        scheduler.cancel_task(dns.id)

    assigned_agent_id = dns.assigned_agent_id
    started_at = dns.started_at
    completed_at = dns.completed_at
    result = dns.result
    error = dns.error
    agent_state = athena.state

    with pytest.raises(SchedulerError) as exc_info:
        scheduler.start_task(dns.id)

    assert str(exc_info.value) == "Only pending tasks can be started"
    assert dns.state == state
    assert dns.assigned_agent_id == assigned_agent_id
    assert dns.started_at == started_at
    assert dns.completed_at == completed_at
    assert dns.result == result
    assert dns.error == error
    assert athena.state == agent_state


def test_scheduler_cannot_start_unassigned_task(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)

    with pytest.raises(SchedulerError) as exc_info:
        scheduler.start_task(dns.id)

    assert str(exc_info.value) == "Cannot start a task without an assigned agent"
    assert dns.state is TaskState.PENDING
    assert dns.assigned_agent_id is None
    assert athena.state is AgentState.IDLE
    assert dns.started_at is None


def test_scheduler_cannot_start_task_with_missing_agent(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)

    scheduler.assign_task(dns.id)
    agent_registry.unregister(athena.id)

    with pytest.raises(AgentNotFoundError) as exc_info:
        scheduler.start_task(dns.id)

    assert str(exc_info.value) == f"Agent with id {athena.id} was not found"
    assert dns.state == TaskState.PENDING
    assert dns.assigned_agent_id == athena.id
    assert dns.started_at is None
    assert athena.state == AgentState.IDLE
    assert athena.id not in agent_registry
    assert len(agent_registry) == 0
    assert task_registry.get(dns.id) is dns


@pytest.mark.parametrize("state", [AgentState.BUSY, AgentState.DISABLED])
def test_scheduler_cannot_start_task_with_unavailable_agent(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
    state: AgentState,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)
    scheduler.assign_task(dns.id)

    athena.transition_to(state)

    with pytest.raises(SchedulerError) as exc_info:
        scheduler.start_task(dns.id)

    assert str(exc_info.value) == "Assigned agent is not available"
    assert dns.state is TaskState.PENDING
    assert athena.state is state
    assert dns.assigned_agent_id == athena.id
    assert dns.started_at is None


def test_scheduler_cannot_start_task_when_capabilities_change(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)

    scheduler.assign_task(dns.id)
    athena.capabilities.remove("dns")

    with pytest.raises(SchedulerError) as exc_info:
        scheduler.start_task(dns.id)

    assert str(exc_info.value) == "Assigned agent lacks required capabilities"
    assert athena.state is AgentState.IDLE
    assert dns.state is TaskState.PENDING
    assert dns.assigned_agent_id == athena.id
    assert dns.started_at is None


def test_scheduler_rolls_back_failed_task_start(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)

    scheduler.assign_task(dns.id)

    def simulated_failure() -> None:
        assert athena.state == AgentState.BUSY
        raise RuntimeError("Simulated startup failure")

    monkeypatch.setattr(dns, "start", simulated_failure)

    with pytest.raises(RuntimeError) as exc_info:
        scheduler.start_task(dns.id)

    assert str(exc_info.value) == "Simulated startup failure"
    assert athena.state == AgentState.IDLE
    assert dns.state == TaskState.PENDING
    assert dns.assigned_agent_id == athena.id
    assert dns.started_at is None
    assert dns.completed_at is None
    assert dns.result is None
    assert dns.error is None


def test_scheduler_can_complete_task(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)
    scheduler.assign_task(dns.id)
    scheduler.start_task(dns.id)

    started_at = dns.started_at
    result = "DNS resolved"
    before = datetime.now(UTC)

    scheduler.complete_task(dns.id, result)

    after = datetime.now(UTC)

    assert dns.state is TaskState.COMPLETED
    assert athena.state is AgentState.IDLE
    assert isinstance(dns.completed_at, datetime)
    assert dns.assigned_agent_id == athena.id
    assert dns.started_at == started_at
    assert before <= dns.completed_at <= after
    assert dns.result == result
    assert dns.error is None


def test_scheduler_can_fail_task(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)
    scheduler.assign_task(dns.id)
    scheduler.start_task(dns.id)

    started_at = dns.started_at
    error = "DNS server unreachable"

    scheduler.fail_task(dns.id, error)

    assert dns.state is TaskState.FAILED
    assert athena.state is AgentState.IDLE
    assert dns.assigned_agent_id == athena.id
    assert dns.started_at == started_at
    assert dns.completed_at is None
    assert dns.result is None
    assert dns.error == error


def test_scheduler_can_cancel_unassigned_task(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)

    scheduler.cancel_task(dns.id)

    assert dns.state is TaskState.CANCELLED
    assert athena.state is AgentState.IDLE
    assert dns.assigned_agent_id is None
    assert dns.completed_at is None
    assert dns.started_at is None
    assert dns.result is None
    assert dns.error is None


def test_scheduler_cancelling_pending_task_preserves_busy_agent(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)

    task = Task(
        "Routing Issue", "Investigate Router", required_capabilities={"routing"}
    )
    task_registry.register(task)

    scheduler.assign_task(dns.id)
    scheduler.assign_task(task.id)
    scheduler.start_task(dns.id)
    started_at = dns.started_at

    scheduler.cancel_task(task.id)

    assert task.state is TaskState.CANCELLED
    assert dns.state is TaskState.RUNNING
    assert athena.state is AgentState.BUSY
    assert task.assigned_agent_id == athena.id
    assert dns.assigned_agent_id == athena.id
    assert task.started_at is None
    assert dns.started_at == started_at


def test_scheduler_can_cancel_running_task(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)

    scheduler.assign_task(dns.id)
    scheduler.start_task(dns.id)

    started_at = dns.started_at

    scheduler.cancel_task(dns.id)

    assert dns.state is TaskState.CANCELLED
    assert athena.state is AgentState.IDLE
    assert dns.assigned_agent_id == athena.id
    assert dns.started_at == started_at
    assert dns.completed_at is None
    assert dns.result is None
    assert dns.error is None


@pytest.mark.parametrize(
    "state",
    [
        TaskState.PENDING,
        TaskState.COMPLETED,
        TaskState.FAILED,
        TaskState.CANCELLED,
    ],
)
@pytest.mark.parametrize(
    "operation, message",
    [
        ("complete", "Only running tasks can be completed"),
        ("fail", "Only running tasks can be failed"),
    ],
)
def test_scheduler_cannot_finish_non_running_task(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
    state: TaskState,
    operation: str,
    message: str,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)
    scheduler.assign_task(dns.id)

    if state is not TaskState.PENDING:
        scheduler.start_task(dns.id)

        if state == TaskState.COMPLETED:
            scheduler.complete_task(dns.id, "DNS resolved")
        elif state == TaskState.FAILED:
            scheduler.fail_task(dns.id, "DNS server unreachable")
        elif state == TaskState.CANCELLED:
            scheduler.cancel_task(dns.id)

    assigned_agent_id = dns.assigned_agent_id
    started_at = dns.started_at
    completed_at = dns.completed_at
    result = dns.result
    error = dns.error
    agent_state = athena.state

    with pytest.raises(SchedulerError) as exc_info:
        if operation == "complete":
            scheduler.complete_task(dns.id, "New result")
        elif operation == "fail":
            scheduler.fail_task(dns.id, "New error")

    assert str(exc_info.value) == message
    assert dns.state == state
    assert dns.assigned_agent_id == assigned_agent_id
    assert dns.started_at == started_at
    assert dns.completed_at == completed_at
    assert dns.result == result
    assert dns.error == error
    assert athena.state == agent_state


@pytest.mark.parametrize(
    "state",
    [
        TaskState.COMPLETED,
        TaskState.FAILED,
        TaskState.CANCELLED,
    ],
)
def test_scheduler_cannot_cancel_terminal_task(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
    state: TaskState,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)
    scheduler.assign_task(dns.id)
    scheduler.start_task(dns.id)

    if state is TaskState.COMPLETED:
        scheduler.complete_task(dns.id, "DNS Resolved")
    elif state is TaskState.FAILED:
        scheduler.fail_task(dns.id, "DNS unreachable")
    elif state is TaskState.CANCELLED:
        scheduler.cancel_task(dns.id)

    assigned_agent_id = dns.assigned_agent_id
    started_at = dns.started_at
    completed_at = dns.completed_at
    result = dns.result
    error = dns.error
    agent_state = athena.state

    with pytest.raises(SchedulerError) as exc_info:
        scheduler.cancel_task(dns.id)

    assert str(exc_info.value) == "Only pending or running tasks can be cancelled"
    assert dns.state is state
    assert dns.assigned_agent_id == assigned_agent_id
    assert dns.started_at == started_at
    assert dns.completed_at == completed_at
    assert dns.result == result
    assert dns.error == error
    assert athena.state == agent_state


@pytest.mark.parametrize(
    "operation, message",
    [
        ("complete", "Cannot complete a task without an assigned agent"),
        ("fail", "Cannot fail a task without an assigned agent"),
        ("cancel", "Cannot cancel a running task without an assigned agent"),
    ],
)
def test_scheduler_cannot_finish_task_without_assigned_agent(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
    operation: str,
    message: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)
    scheduler.assign_task(dns.id)
    scheduler.start_task(dns.id)

    started_at = dns.started_at

    monkeypatch.setattr(dns, "_assigned_agent_id", None)

    with pytest.raises(SchedulerError) as exc_info:
        if operation == "complete":
            scheduler.complete_task(dns.id, "DNS resolved")
        elif operation == "fail":
            scheduler.fail_task(dns.id, "DNS unreachable")
        elif operation == "cancel":
            scheduler.cancel_task(dns.id)

    assert str(exc_info.value) == message
    assert dns.state is TaskState.RUNNING
    assert dns.assigned_agent_id is None
    assert dns.started_at == started_at
    assert dns.completed_at is None
    assert dns.result is None
    assert dns.error is None
    assert athena.state is AgentState.BUSY


@pytest.mark.parametrize("operation", ["complete", "fail", "cancel"])
def test_scheduler_cannot_finish_task_when_agent_is_not_busy(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
    operation: str,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)

    scheduler.assign_task(dns.id)
    scheduler.start_task(dns.id)

    started_at = dns.started_at

    athena.transition_to(AgentState.IDLE)

    with pytest.raises(SchedulerError) as exc_info:
        if operation == "complete":
            scheduler.complete_task(dns.id, "DNS resolved")
        elif operation == "fail":
            scheduler.fail_task(dns.id, "DNS unreachable")
        elif operation == "cancel":
            scheduler.cancel_task(dns.id)

    assert str(exc_info.value) == "Assigned agent is not busy"
    assert dns.state is TaskState.RUNNING
    assert dns.assigned_agent_id == athena.id
    assert dns.started_at == started_at
    assert dns.completed_at is None
    assert dns.result is None
    assert dns.error is None
    assert athena.state is AgentState.IDLE


@pytest.mark.parametrize(
    "operation, message",
    [
        ("complete", "Task result must be a non-empty string"),
        ("fail", "Task error must be a non-empty string"),
    ],
)
def test_scheduler_preserves_running_task_on_invalid_payload(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
    operation: str,
    message: str,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)

    scheduler.assign_task(dns.id)
    scheduler.start_task(dns.id)

    started_at = dns.started_at

    with pytest.raises(InvalidTaskConfiguration) as exc_info:
        if operation == "complete":
            scheduler.complete_task(dns.id, "")
        elif operation == "fail":
            scheduler.fail_task(dns.id, "")

    assert str(exc_info.value) == message
    assert dns.state is TaskState.RUNNING
    assert dns.assigned_agent_id == athena.id
    assert dns.started_at == started_at
    assert dns.completed_at is None
    assert dns.result is None
    assert dns.error is None
    assert athena.state is AgentState.BUSY


def test_scheduler_handles_empty_task_registry(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    athena: Agent,
) -> None:
    agent_registry.register(athena)

    assignments = scheduler.schedule_pending_tasks()

    assert assignments == {}
    assert athena.state is AgentState.IDLE


def test_scheduler_schedules_multiple_pending_tasks(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    apollo: Agent,
    dns: Task,
) -> None:
    firewall = Task(
        "Firewall Review",
        "Inspect firewall rules",
        required_capabilities={"firewall"},
    )
    database = Task(
        "Database Investigation",
        "Inspect database performance",
        required_capabilities={"sql"},
    )

    agent_registry.register(athena)
    agent_registry.register(apollo)

    task_registry.register(dns)
    task_registry.register(firewall)
    task_registry.register(database)

    assignments = scheduler.schedule_pending_tasks()

    assert assignments == {
        dns.id: athena.id,
        firewall.id: apollo.id,
    }

    assert dns.assigned_agent_id == athena.id
    assert firewall.assigned_agent_id == apollo.id
    assert database.assigned_agent_id is None

    for task in task_registry.list_tasks():
        assert task.state is TaskState.PENDING
        assert task.started_at is None

    assert athena.state is AgentState.IDLE
    assert apollo.state is AgentState.IDLE


def test_scheduler_skips_assigned_and_non_pending_tasks(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    apollo: Agent,
    dns: Task,
) -> None:
    routing = Task(
        "Routing Investigation",
        "Inspect routing table",
        required_capabilities={"routing"},
    )
    firewall = Task(
        "Firewall Review",
        "Inspect firewall rules",
        required_capabilities={"firewall"},
    )
    cancelled = Task("Cancelled Investigation", "Inspect logs")

    agent_registry.register(athena)
    agent_registry.register(apollo)

    task_registry.register(dns)
    task_registry.register(routing)
    task_registry.register(firewall)
    task_registry.register(cancelled)

    scheduler.assign_task(dns.id)

    scheduler.assign_task(routing.id)
    scheduler.start_task(routing.id)
    scheduler.complete_task(routing.id, "Routes verified")

    scheduler.cancel_task(cancelled.id)

    assignments = scheduler.schedule_pending_tasks()

    assert assignments == {firewall.id: apollo.id}

    assert dns.assigned_agent_id == athena.id
    assert dns.state is TaskState.PENDING

    assert routing.state is TaskState.COMPLETED
    assert routing.result == "Routes verified"

    assert cancelled.state is TaskState.CANCELLED
    assert cancelled.assigned_agent_id is None

    assert firewall.assigned_agent_id == apollo.id
    assert firewall.state is TaskState.PENDING

    assert athena.state is AgentState.IDLE
    assert apollo.state is AgentState.IDLE


def test_scheduler_does_not_duplicate_batch_assignments(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)

    first_assignments = scheduler.schedule_pending_tasks()
    second_assignments = scheduler.schedule_pending_tasks()

    assert first_assignments == {dns.id: athena.id}
    assert second_assignments == {}

    assert dns.assigned_agent_id == athena.id
    assert dns.state is TaskState.PENDING
    assert dns.started_at is None
    assert athena.state is AgentState.IDLE


def test_scheduler_can_schedule_previously_unmatched_task(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    apollo: Agent,
    dns: Task,
) -> None:
    agent_registry.register(apollo)
    task_registry.register(dns)

    first_assignments = scheduler.schedule_pending_tasks()

    assert first_assignments == {}
    assert dns.assigned_agent_id is None
    assert dns.state is TaskState.PENDING

    agent_registry.register(athena)

    second_assignments = scheduler.schedule_pending_tasks()

    assert second_assignments == {dns.id: athena.id}
    assert dns.assigned_agent_id == athena.id
    assert dns.state is TaskState.PENDING
    assert athena.state is AgentState.IDLE
    assert apollo.state is AgentState.IDLE


def test_scheduler_coordinates_sequential_tasks(
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
) -> None:
    routing = Task(
        "Routing Investigation",
        "Inspect routing table",
        required_capabilities={"routing"},
    )

    agent_registry.register(athena)
    task_registry.register(dns)
    task_registry.register(routing)

    assignments = scheduler.schedule_pending_tasks()

    assert assignments == {
        dns.id: athena.id,
        routing.id: athena.id,
    }

    scheduler.start_task(dns.id)

    assert dns.state is TaskState.RUNNING
    assert athena.state is AgentState.BUSY
    assert routing.state is TaskState.PENDING

    with pytest.raises(SchedulerError) as exc_info:
        scheduler.start_task(routing.id)

    assert str(exc_info.value) == "Assigned agent is not available"
    assert routing.state is TaskState.PENDING
    assert routing.started_at is None
    assert athena.state is AgentState.BUSY

    scheduler.complete_task(dns.id, "DNS resolved")

    assert dns.state is TaskState.COMPLETED
    assert athena.state is AgentState.IDLE

    scheduler.start_task(routing.id)

    assert routing.state is TaskState.RUNNING
    assert athena.state is AgentState.BUSY

    scheduler.complete_task(routing.id, "Routes verified")

    assert routing.state is TaskState.COMPLETED
    assert routing.result == "Routes verified"
    assert dns.result == "DNS resolved"
    assert athena.state is AgentState.IDLE

    assert task_registry.get_pending_tasks() == []
    assert len(task_registry) == 2
    assert scheduler.schedule_pending_tasks() == {}
