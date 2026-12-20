from uuid import UUID

from artemis.core.agent import Agent
from artemis.core.exceptions import (
    AgentNotFoundError,
    AgentRegistryError,
    AgentRemovalError,
    DuplicateAgentError,
    InvalidAgentRegistration,
)
from artemis.core.state import AgentState


class AgentRegistry:
    """Manages registered agents within the Artemis framework."""

    def __init__(self) -> None:
        self._agents: dict[UUID, Agent] = {}

    def __len__(self) -> int:
        return len(self._agents)

    def __contains__(self, agent_id: object) -> bool:
        if not isinstance(agent_id, UUID):
            return False

        return agent_id in self._agents

    def register(self, agent: Agent) -> None:
        if not isinstance(agent, Agent):
            raise InvalidAgentRegistration("Only Agent instances can be registered")
        if agent.id in self._agents:
            raise DuplicateAgentError(f"Agent with id {agent.id} is already registered")

        self._agents[agent.id] = agent

    def get(self, agent_id: UUID) -> Agent:
        if not isinstance(agent_id, UUID):
            raise AgentRegistryError("Agent id must be a UUID")
        if agent_id not in self._agents:
            raise AgentNotFoundError(f"Agent with id {agent_id} was not found")

        return self._agents[agent_id]

    def list_agents(self) -> list[Agent]:
        return list(self._agents.values())

    def find_by_capability(self, capability: str) -> list[Agent]:
        if not isinstance(capability, str) or not capability.strip():
            raise AgentRegistryError("Capability must be a non-empty string")

        matching_agents: list[Agent] = []

        for agent in self._agents.values():
            if capability in agent.capabilities:
                matching_agents.append(agent)

        return matching_agents

    def get_available_agents(self) -> list[Agent]:
        available_agents: list[Agent] = []

        for agent in self._agents.values():
            if agent.state == AgentState.IDLE:
                available_agents.append(agent)

        return available_agents

    def unregister(self, agent_id: UUID) -> None:
        agent = self.get(agent_id)

        if agent.state == AgentState.BUSY:
            raise AgentRemovalError(f"Cannot remove busy agent with id {agent_id}")

        del self._agents[agent_id]
