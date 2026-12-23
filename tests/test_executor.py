from uuid import uuid4

import pytest

from artemis.core.agent import Agent
from artemis.core.exceptions import (
    DuplicateHandlerError,
    HandlerNotFoundError,
    InvalidExecutorConfiguration,
    InvalidHandlerRegistration,
    SchedulerError,
    TaskExecutionError,
    TaskNotFoundError,
)
from artemis.core.executor import TaskExecutor
from artemis.core.registry import AgentRegistry
from artemis.core.scheduler import TaskScheduler
from artemis.core.state import AgentState, TaskState
from artemis.core.task import Task
from artemis.core.task_registry import TaskRegistry


@pytest.fixture
def task_registry() -> TaskRegistry:
    return TaskRegistry()


@pytest.fixture
def agent_registry() -> AgentRegistry:
    return AgentRegistry()


@pytest.fixture
def scheduler(
    agent_registry: AgentRegistry, task_registry: TaskRegistry
) -> TaskScheduler:
    return TaskScheduler(agent_registry, task_registry)


@pytest.fixture
def executor(scheduler: TaskScheduler) -> TaskExecutor:
    return TaskExecutor(scheduler)


@pytest.fixture
def athena() -> Agent:
    return Agent(
        "Athena", "Network Engineer", capabilities={"dns", "routing", "system_info"}
    )


@pytest.fixture
def dns() -> Task:
    return Task(
        "DNS Investigation",
        "Investigate DNS resolution failure",
        required_capabilities={"dns"},
    )


def diagnostic_handler(agent: Agent, task: Task) -> str:
    return f"{agent.name} completed {task.title}"


def test_executor_initialization(
    executor: TaskExecutor,
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
) -> None:
    assert isinstance(executor, TaskExecutor)
    assert executor._scheduler is scheduler
    assert executor.agent_registry is agent_registry
    assert executor.task_registry is task_registry
    assert len(agent_registry) == 0
    assert len(task_registry) == 0
    assert executor._handlers == {}


@pytest.mark.parametrize("invalid_scheduler", [None, 123, "invalid", True, [], {}])
def test_executor_rejects_invalid_scheduler(invalid_scheduler: object) -> None:
    with pytest.raises(InvalidExecutorConfiguration) as exc_info:
        TaskExecutor(invalid_scheduler)

    assert str(exc_info.value) == "Task scheduler must be an instance of TaskScheduler"


def test_executor_can_register_handler(executor: TaskExecutor) -> None:
    executor.register_handler("diagnostic", diagnostic_handler)

    assert len(executor._handlers) == 1
    assert "diagnostic" in executor._handlers
    assert executor.get_handler("diagnostic") is diagnostic_handler


@pytest.mark.parametrize("invalid_operation", ["", "  ", None, 123, True])
def test_executor_rejects_invalid_handler_operation(
    executor: TaskExecutor, invalid_operation: object
) -> None:
    with pytest.raises(InvalidHandlerRegistration) as exc_info:
        executor.register_handler(invalid_operation, diagnostic_handler)

    assert str(exc_info.value) == "Operation must be a non-empty string"
    assert len(executor._handlers) == 0


@pytest.mark.parametrize("invalid_handler", [None, 123])
def test_executor_rejects_non_callable_handler(
    executor: TaskExecutor, invalid_handler: object
) -> None:
    with pytest.raises(InvalidHandlerRegistration) as exc_info:
        executor.register_handler("invalid_handler", invalid_handler)

    assert str(exc_info.value) == "Handler must be callable"
    assert len(executor._handlers) == 0


def test_executor_rejects_duplicate_handler(executor: TaskExecutor) -> None:

    def alternative_handler(agent: Agent, task: Task) -> str:
        return "Alternative result"

    executor.register_handler("diagnostic", diagnostic_handler)

    with pytest.raises(DuplicateHandlerError) as exc_info:
        executor.register_handler("diagnostic", alternative_handler)

    assert (
        str(exc_info.value) == "Handler for operation diagnostic is already registered"
    )
    assert len(executor._handlers) == 1
    assert executor.get_handler("diagnostic") is diagnostic_handler


def test_executor_can_retrieve_handler(
    executor: TaskExecutor, athena: Agent, dns: Task
) -> None:
    executor.register_handler("diagnostic", diagnostic_handler)

    handler = executor.get_handler("diagnostic")

    result = handler(athena, dns)

    assert handler is diagnostic_handler
    assert result == "Athena completed DNS Investigation"
    assert athena.state is AgentState.IDLE
    assert dns.state is TaskState.PENDING


def test_executor_cannot_retrieve_missing_handler(executor: TaskExecutor) -> None:
    executor.register_handler("diagnostic", diagnostic_handler)

    with pytest.raises(HandlerNotFoundError) as exc_info:
        executor.get_handler("nonexistent")

    handler = executor.get_handler("diagnostic")

    assert str(exc_info.value) == "Handler for operation nonexistent was not found"
    assert len(executor._handlers) == 1
    assert handler is diagnostic_handler


@pytest.mark.parametrize("invalid_operation", ["", "  ", None, 123, True, []])
def test_executor_rejects_invalid_handler_lookup(
    executor: TaskExecutor, invalid_operation: object
) -> None:
    with pytest.raises(TaskExecutionError) as exc_info:
        executor.get_handler(invalid_operation)

    assert str(exc_info.value) == "Operation must be a non-empty string"
    assert executor._handlers == {}


def test_executor_can_execute_task(
    executor: TaskExecutor,
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)
    executor.register_handler("diagnostic", diagnostic_handler)
    scheduler.assign_task(dns.id)

    result = executor.execute_task(dns.id, "diagnostic")

    assert result == "Athena completed DNS Investigation"
    assert dns.result == result
    assert dns.state is TaskState.COMPLETED
    assert dns.assigned_agent_id == athena.id
    assert dns.started_at is not None
    assert dns.completed_at is not None
    assert dns.started_at <= dns.completed_at
    assert dns.error is None
    assert athena.state is AgentState.IDLE


def test_executor_sets_running_states_before_handler_execution(
    executor: TaskExecutor,
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
) -> None:
    def inspect_execution_state(agent: Agent, task: Task) -> str:
        assert agent is athena
        assert task is dns
        assert agent.state is AgentState.BUSY
        assert task.state is TaskState.RUNNING
        assert task.started_at is not None
        assert task.completed_at is None

        return "Execution states verified"

    agent_registry.register(athena)
    task_registry.register(dns)

    executor.register_handler("inspect", inspect_execution_state)
    scheduler.assign_task(dns.id)

    result = executor.execute_task(dns.id, "inspect")

    assert result == "Execution states verified"
    assert dns.state is TaskState.COMPLETED
    assert athena.state is AgentState.IDLE


def test_executor_cannot_execute_missing_task(
    executor: TaskExecutor, task_registry: TaskRegistry
) -> None:
    executor.register_handler("diagnostic", diagnostic_handler)
    task_id = uuid4()

    with pytest.raises(TaskNotFoundError) as exc_info:
        executor.execute_task(task_id, "diagnostic")

    assert str(exc_info.value) == f"Task id {task_id} was not found"
    assert len(task_registry) == 0


def test_executor_cannot_execute_without_handler(
    executor: TaskExecutor,
    agent_registry: AgentRegistry,
    scheduler: TaskScheduler,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)
    scheduler.assign_task(dns.id)

    with pytest.raises(HandlerNotFoundError) as exc_info:
        executor.execute_task(dns.id, "nonexistant")

    assert str(exc_info.value) == "Handler for operation nonexistant was not found"
    assert dns.state is TaskState.PENDING
    assert athena.state is AgentState.IDLE
    assert dns.assigned_agent_id == athena.id
    assert dns.started_at is None
    assert dns.completed_at is None
    assert dns.result is None
    assert dns.error is None


def test_executor_cannot_execute_unassigned_task(
    executor: TaskExecutor,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)

    executor.register_handler("diagnostic", diagnostic_handler)

    with pytest.raises(TaskExecutionError) as exc_info:
        executor.execute_task(dns.id, "diagnostic")

    assert str(exc_info.value) == "Cannot execute a task without an assigned agent"
    assert dns.state is TaskState.PENDING
    assert dns.assigned_agent_id is None
    assert athena.state is AgentState.IDLE
    assert dns.started_at is None
    assert dns.completed_at is None
    assert dns.result is None
    assert dns.error is None


def test_executor_preserves_task_when_start_fails(
    executor: TaskExecutor,
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)
    executor.register_handler("diagnostic", diagnostic_handler)
    scheduler.assign_task(dns.id)
    athena.transition_to(AgentState.BUSY)

    with pytest.raises(SchedulerError) as exc_info:
        executor.execute_task(dns.id, "diagnostic")

    assert str(exc_info.value) == "Assigned agent is not available"
    assert athena.state is AgentState.BUSY
    assert dns.state is TaskState.PENDING
    assert dns.assigned_agent_id == athena.id
    assert dns.started_at is None
    assert dns.completed_at is None
    assert dns.result is None
    assert dns.error is None


def test_executor_handles_handler_failure(
    executor: TaskExecutor,
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
) -> None:
    def failing_handler(agent: Agent, task: Task) -> str:
        raise RuntimeError("DNS server unreachable")

    agent_registry.register(athena)
    task_registry.register(dns)
    executor.register_handler("diagnostic", failing_handler)
    scheduler.assign_task(dns.id)

    with pytest.raises(TaskExecutionError) as exc_info:
        executor.execute_task(dns.id, "diagnostic")

    assert str(exc_info.value) == (
        f"Execution of task {dns.id} failed: DNS server unreachable"
    )

    assert isinstance(exc_info.value.__cause__, RuntimeError)
    assert str(exc_info.value.__cause__) == "DNS server unreachable"

    assert dns.state is TaskState.FAILED
    assert dns.assigned_agent_id == athena.id
    assert dns.started_at is not None
    assert dns.completed_at is None
    assert dns.result is None
    assert dns.error == "DNS server unreachable"
    assert athena.state is AgentState.IDLE


def failing_handler(
    executor: TaskExecutor,
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
) -> None:
    def failing_handler(agent: Agent, task: Task) -> str:
        raise RuntimeError()

        agent_registry.register(athena)

    task_registry.register(dns)
    executor.register_handler("diagnostic", failing_handler)
    scheduler.assign_task(dns.id)

    with pytest.raises(TaskExecutionError) as exc_info:
        executor.execute_task(dns.id, "diagnostic")

    assert str(exc_info.value) == (
        f"Execution of task {dns.id} failed: DNS server unreachable"
    )

    assert isinstance(exc_info.value.__cause__, RuntimeError)
    assert str(exc_info.value.__cause__) == "DNS server unreachable"

    assert dns.state is TaskState.FAILED
    assert dns.assigned_agent_id == athena.id
    assert dns.started_at is not None
    assert dns.completed_at is None
    assert dns.result is None
    assert dns.error == "DNS server unreachable"
    assert athena.state is AgentState.IDLE


@pytest.mark.parametrize("invalid_result", [None, 123, "", "  "])
def test_executor_rejects_invalid_handler_result(
    executor: TaskExecutor,
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    invalid_result: object,
    athena: Agent,
    dns: Task,
) -> None:
    def invalid_handler(agent: Agent, task: Task) -> object:
        return invalid_result

    agent_registry.register(athena)
    task_registry.register(dns)
    scheduler.assign_task(dns.id)

    executor.register_handler("invalid_handler", invalid_handler)

    with pytest.raises(TaskExecutionError) as exc_info:
        executor.execute_task(dns.id, "invalid_handler")

    assert (
        str(exc_info.value)
        == f"Execution of task {dns.id} failed: Handler result must be a non-empty string"
    )
    assert dns.state is TaskState.FAILED
    assert dns.error == "Handler result must be a non-empty string"
    assert dns.result is None
    assert dns.started_at is not None
    assert dns.completed_at is None
    assert dns.assigned_agent_id == athena.id
    assert athena.state is AgentState.IDLE


def test_executor_handles_empty_exception_message(
    executor: TaskExecutor,
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
) -> None:
    def failing_handler(agent: Agent, task: Task) -> str:
        raise RuntimeError()

    agent_registry.register(athena)
    task_registry.register(dns)
    executor.register_handler("diagnostic", failing_handler)
    scheduler.assign_task(dns.id)

    with pytest.raises(TaskExecutionError) as exc_info:
        executor.execute_task(dns.id, "diagnostic")

    assert str(exc_info.value) == (f"Execution of task {dns.id} failed: RuntimeError")
    assert isinstance(exc_info.value.__cause__, RuntimeError)

    assert dns.state is TaskState.FAILED
    assert dns.assigned_agent_id == athena.id
    assert dns.started_at is not None
    assert dns.completed_at is None
    assert dns.result is None
    assert dns.error == "RuntimeError"
    assert athena.state is AgentState.IDLE


def test_executor_reflects_shared_registry_changes(
    executor: TaskExecutor,
    scheduler: TaskScheduler,
    agent_registry: AgentRegistry,
    task_registry: TaskRegistry,
    athena: Agent,
    dns: Task,
) -> None:
    agent_registry.register(athena)
    task_registry.register(dns)

    assert scheduler.agent_registry is agent_registry
    assert scheduler.task_registry is task_registry

    assert executor.agent_registry.get(athena.id) is athena
    assert executor.task_registry.get(dns.id) is dns

    scheduler.assign_task(dns.id)

    assert executor.task_registry.get(dns.id).assigned_agent_id == athena.id


@pytest.mark.parametrize(
    "property_name, registry_type",
    [
        ("agent_registry", AgentRegistry),
        ("task_registry", TaskRegistry),
    ],
)
def test_registry_properties_are_read_only(
    executor: TaskExecutor,
    scheduler: TaskScheduler,
    property_name: str,
    registry_type: type,
) -> None:
    original_registry = getattr(scheduler, property_name)
    replacement_registry = registry_type()

    with pytest.raises(AttributeError):
        setattr(scheduler, property_name, replacement_registry)

    with pytest.raises(AttributeError):
        setattr(executor, property_name, replacement_registry)

    assert getattr(scheduler, property_name) is original_registry
    assert getattr(executor, property_name) is original_registry
