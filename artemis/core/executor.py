from collections.abc import Callable
from uuid import UUID

from artemis.core.agent import Agent
from artemis.core.exceptions import (
    DuplicateHandlerError,
    HandlerNotFoundError,
    InvalidExecutorConfiguration,
    InvalidHandlerRegistration,
    TaskExecutionError,
)
from artemis.core.registry import AgentRegistry
from artemis.core.scheduler import TaskScheduler
from artemis.core.task import Task
from artemis.core.task_registry import TaskRegistry

type ExecutionHandler = Callable[[Agent, Task], str]


class TaskExecutor:
    """Coordinates task execution within the Artemis framework."""

    def __init__(self, scheduler: TaskScheduler) -> None:
        if not isinstance(scheduler, TaskScheduler):
            raise InvalidExecutorConfiguration(
                "Task scheduler must be an instance of TaskScheduler"
            )

        self._scheduler = scheduler
        self._handlers: dict[str, ExecutionHandler] = {}

    @property
    def agent_registry(self) -> AgentRegistry:
        return self._scheduler.agent_registry

    @property
    def task_registry(self) -> TaskRegistry:
        return self._scheduler.task_registry

    def register_handler(self, operation: str, handler: ExecutionHandler) -> None:
        if not isinstance(operation, str) or not operation.strip():
            raise InvalidHandlerRegistration("Operation must be a non-empty string")
        if not callable(handler):
            raise InvalidHandlerRegistration("Handler must be callable")
        if operation in self._handlers:
            raise DuplicateHandlerError(
                f"Handler for operation {operation} is already registered"
            )

        self._handlers[operation] = handler

    def get_handler(self, operation: str) -> ExecutionHandler:
        if not isinstance(operation, str) or not operation.strip():
            raise TaskExecutionError("Operation must be a non-empty string")
        if operation not in self._handlers:
            raise HandlerNotFoundError(
                f"Handler for operation {operation} was not found"
            )

        return self._handlers[operation]

    def execute_task(self, task_id: UUID, operation: str) -> str:
        task = self.task_registry.get(task_id)
        handler = self.get_handler(operation)

        if task.assigned_agent_id is None:
            raise TaskExecutionError("Cannot execute a task without an assigned agent")

        agent = self.agent_registry.get(task.assigned_agent_id)
        self._scheduler.start_task(task_id)

        try:
            result = handler(agent, task)

            if not isinstance(result, str) or not result.strip():
                raise TaskExecutionError("Handler result must be a non-empty string")

        except Exception as exc:
            error = str(exc).strip() or type(exc).__name__

            self._scheduler.fail_task(task_id, error)

            raise TaskExecutionError(
                f"Execution of task {task_id} failed: {error}"
            ) from exc

        self._scheduler.complete_task(task_id, result)

        return result
