from uuid import UUID

from artemis.core.agent import Agent
from artemis.core.exceptions import InvalidSchedulerConfiguration, SchedulerError
from artemis.core.registry import AgentRegistry
from artemis.core.state import AgentState, TaskState
from artemis.core.task import Task
from artemis.core.task_registry import TaskRegistry


class TaskScheduler:
    """Manages the scheduling of agent and task registries"""

    def __init__(
        self, agent_registry: AgentRegistry, task_registry: TaskRegistry
    ) -> None:
        if not isinstance(agent_registry, AgentRegistry):
            raise InvalidSchedulerConfiguration(
                "Agent registry must be an AgentRegistry instance"
            )
        if not isinstance(task_registry, TaskRegistry):
            raise InvalidSchedulerConfiguration(
                "Task registry must be a TaskRegistry instance"
            )

        self._agent_registry = agent_registry
        self._task_registry = task_registry

    @property
    def agent_registry(self) -> AgentRegistry:
        return self._agent_registry

    @property
    def task_registry(self) -> TaskRegistry:
        return self._task_registry

    def _get_busy_assigned_agent(
        self,
        task: Task,
        missing_assignment_message: str,
    ) -> Agent:
        if task.assigned_agent_id is None:
            raise SchedulerError(missing_assignment_message)

        agent = self._agent_registry.get(task.assigned_agent_id)

        if agent.state != AgentState.BUSY:
            raise SchedulerError("Assigned agent is not busy")

        return agent

    def select_agent(self, task: Task) -> Agent | None:
        if not isinstance(task, Task):
            raise SchedulerError("Only Task instances can be scheduled")

        agents = self._agent_registry.get_available_agents()
        for agent in agents:
            if task.required_capabilities.issubset(agent.capabilities):
                return agent

        return None

    def assign_task(self, task_id: UUID) -> Agent | None:
        task = self._task_registry.get(task_id)

        if task.state != TaskState.PENDING:
            raise SchedulerError("Only pending tasks can be scheduled")

        if task.assigned_agent_id is not None:
            raise SchedulerError("Task already has an assigned agent")

        agent = self.select_agent(task)

        if agent is None:
            return None

        task.assign(agent.id)

        return agent

    def start_task(self, task_id: UUID) -> None:
        task = self._task_registry.get(task_id)

        if task.state != TaskState.PENDING:
            raise SchedulerError("Only pending tasks can be started")

        if task.assigned_agent_id is None:
            raise SchedulerError("Cannot start a task without an assigned agent")

        agent = self._agent_registry.get(task.assigned_agent_id)

        if agent.state != AgentState.IDLE:
            raise SchedulerError("Assigned agent is not available")

        if not task.required_capabilities.issubset(agent.capabilities):
            raise SchedulerError("Assigned agent lacks required capabilities")

        agent.transition_to(AgentState.BUSY)

        try:
            task.start()
        except Exception:
            agent.transition_to(AgentState.IDLE)
            raise

    def complete_task(self, task_id: UUID, result: str) -> None:
        task = self._task_registry.get(task_id)

        if task.state != TaskState.RUNNING:
            raise SchedulerError("Only running tasks can be completed")

        agent = self._get_busy_assigned_agent(
            task, "Cannot complete a task without an assigned agent"
        )

        task.complete(result)
        agent.transition_to(AgentState.IDLE)

    def fail_task(self, task_id: UUID, error: str) -> None:
        task = self._task_registry.get(task_id)

        if task.state != TaskState.RUNNING:
            raise SchedulerError("Only running tasks can be failed")

        agent = self._get_busy_assigned_agent(
            task, "Cannot fail a task without an assigned agent"
        )

        task.fail(error)
        agent.transition_to(AgentState.IDLE)

    def cancel_task(self, task_id: UUID) -> None:
        task = self._task_registry.get(task_id)

        if task.state not in {TaskState.PENDING, TaskState.RUNNING}:
            raise SchedulerError("Only pending or running tasks can be cancelled")

        if task.state == TaskState.PENDING:
            task.cancel()
            return

        agent = self._get_busy_assigned_agent(
            task, "Cannot cancel a running task without an assigned agent"
        )

        task.cancel()
        agent.transition_to(AgentState.IDLE)

    def schedule_pending_tasks(self) -> dict[UUID, UUID]:
        assignments: dict[UUID, UUID] = {}

        tasks = self._task_registry.get_pending_tasks()

        for task in tasks:
            if task.assigned_agent_id is None:
                assigned_agent = self.assign_task(task.id)
                if assigned_agent is not None:
                    assignments[task.id] = assigned_agent.id

        return assignments
