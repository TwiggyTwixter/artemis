from uuid import UUID

from artemis.core.exceptions import (
    DuplicateTaskError,
    InvalidTaskRegistration,
    TaskNotFoundError,
    TaskRegistryError,
    TaskRemovalError,
)
from artemis.core.state import TaskState
from artemis.core.task import Task


class TaskRegistry:
    """Manages registered tasks within the Artemis framework."""

    def __init__(self) -> None:
        self._tasks: dict[UUID, Task] = {}

    def __len__(self) -> int:
        return len(self._tasks)

    def __contains__(self, task_id: object) -> bool:
        if not isinstance(task_id, UUID):
            return False

        return task_id in self._tasks

    def register(self, task: Task) -> None:
        if not isinstance(task, Task):
            raise InvalidTaskRegistration("Only Task instances can be registered")
        if task.id in self._tasks:
            raise DuplicateTaskError(f"Task with id {task.id} is already registered")

        self._tasks[task.id] = task

    def get(self, task_id: UUID) -> Task:
        if not isinstance(task_id, UUID):
            raise TaskRegistryError("Task id must be a UUID")
        if task_id not in self._tasks:
            raise TaskNotFoundError(f"Task id {task_id} was not found")

        return self._tasks[task_id]

    def list_tasks(self) -> list[Task]:
        return list(self._tasks.values())

    def find_by_state(self, state: TaskState) -> list[Task]:
        if not isinstance(state, TaskState):
            raise TaskRegistryError("State must be a TaskState")

        matching_tasks = []
        for task in self._tasks.values():
            if task.state == state:
                matching_tasks.append(task)

        return matching_tasks

    def find_by_agent(self, agent_id: UUID) -> list[Task]:
        if not isinstance(agent_id, UUID):
            raise TaskRegistryError("Agent id must be a UUID")

        matching_tasks = []
        for task in self._tasks.values():
            if task.assigned_agent_id == agent_id:
                matching_tasks.append(task)

        return matching_tasks

    def get_pending_tasks(self) -> list[Task]:
        return self.find_by_state(TaskState.PENDING)

    def unregister(self, task_id: UUID) -> None:
        task = self.get(task_id)

        if task.state in {TaskState.PENDING, TaskState.RUNNING}:
            raise TaskRemovalError(
                f"Cannot remove task with id {task_id} while in state {task.state}"
            )

        del self._tasks[task_id]
