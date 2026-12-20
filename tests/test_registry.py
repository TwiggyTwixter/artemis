from uuid import uuid4

import pytest

from artemis.core.agent import Agent
from artemis.core.exceptions import (
    AgentNotFoundError,
    AgentRegistryError,
    AgentRemovalError,
    DuplicateAgentError,
    InvalidAgentRegistration,
)
from artemis.core.registry import AgentRegistry
from artemis.core.state import AgentState


@pytest.fixture
def registry() -> AgentRegistry:
    return AgentRegistry()


@pytest.fixture
def athena() -> Agent:
    return Agent("Athena", "Network Engineer", capabilities={"routing", "dns"})


@pytest.fixture
def apollo() -> Agent:
    return Agent(
        "Apollo", "Security Analyst", capabilities={"firewall", "log_analysis"}
    )


def test_registry_initialisation(registry: AgentRegistry) -> None:
    assert len(registry) == 0
    assert registry.list_agents() == []
    assert registry.get_available_agents() == []
    assert registry.find_by_capability("dns") == []
    assert uuid4() not in registry


def test_registry_instances_are_independent(
    registry: AgentRegistry, athena: Agent
) -> None:
    registry2 = AgentRegistry()

    registry.register(athena)

    assert len(registry) == 1
    assert len(registry2) == 0
    assert athena.id not in registry2


def test_registry_can_register_agents(
    registry: AgentRegistry, athena: Agent, apollo: Agent
) -> None:
    registry.register(athena)
    registry.register(apollo)

    assert len(registry) == 2
    assert athena.id in registry
    assert apollo.id in registry
    assert registry.get(athena.id) is athena
    assert registry.get(apollo.id) is apollo
    assert athena in registry.list_agents()
    assert apollo in registry.list_agents()


@pytest.mark.parametrize("invalid_agent", [None, 123, "Athena", True, [], {}])
def test_registry_rejects_invalid_agent(
    registry: AgentRegistry, invalid_agent: object
) -> None:
    with pytest.raises(InvalidAgentRegistration) as exc_info:
        registry.register(invalid_agent)

    assert str(exc_info.value) == "Only Agent instances can be registered"
    assert len(registry) == 0


def test_registry_rejects_duplicate_uuid(
    registry: AgentRegistry, athena: Agent
) -> None:
    registry.register(athena)

    dupe_agent = Agent("Twiggy", "Overlord", id=athena.id)

    with pytest.raises(DuplicateAgentError) as exc_info:
        registry.register(dupe_agent)

    assert str(exc_info.value) == f"Agent with id {dupe_agent.id} is already registered"
    assert len(registry) == 1
    assert registry.get(athena.id) is athena


def test_registry_rejects_missing_agent(
    registry: AgentRegistry,
) -> None:
    agent_id = uuid4()

    with pytest.raises(AgentNotFoundError) as exc_info:
        registry.get(agent_id)

    assert str(exc_info.value) == f"Agent with id {agent_id} was not found"
    assert len(registry) == 0


@pytest.mark.parametrize("invalid_id", [None, 123, "invalid", True, [], str(uuid4())])
def test_registry_rejects_invalid_lookup_id(
    registry: AgentRegistry, invalid_id: object
) -> None:
    with pytest.raises(AgentRegistryError) as exc_info:
        registry.get(invalid_id)

    assert str(exc_info.value) == "Agent id must be a UUID"
    assert len(registry) == 0


@pytest.mark.parametrize("invalid_id", [None, 123, "invalid", True, [], str(uuid4())])
def test_registry_membership_rejects_invalid_id(
    registry: AgentRegistry, invalid_id: object
) -> None:
    assert invalid_id not in registry


def test_registry_list_is_independent(
    registry: AgentRegistry, athena: Agent, apollo: Agent
) -> None:
    registry.register(athena)
    registry.register(apollo)

    agents = registry.list_agents()

    assert len(agents) == 2

    agents.clear()

    assert len(agents) == 0
    assert agents == []
    assert len(registry) == 2
    assert registry.get(athena.id) is athena
    assert registry.get(apollo.id) is apollo


def test_registry_finds_agents_by_capability(
    registry: AgentRegistry, athena: Agent, apollo: Agent
) -> None:
    zeus = Agent("Zeus", "SkyDaddy", capabilities={"dns", "monitoring"})

    registry.register(athena)
    registry.register(apollo)
    registry.register(zeus)

    assert registry.find_by_capability("dns") == [athena, zeus]
    assert registry.find_by_capability("firewall") == [apollo]
    assert registry.find_by_capability("nonexistent") == []
    assert registry.find_by_capability("DNS") == []
    assert len(registry) == 3


@pytest.mark.parametrize("invalid_capability", ["", "  ", None, 123, True, []])
def test_registry_rejects_invalid_capability(
    registry: AgentRegistry, invalid_capability: object
) -> None:
    with pytest.raises(AgentRegistryError) as exc_info:
        registry.find_by_capability(invalid_capability)

    assert str(exc_info.value) == "Capability must be a non-empty string"
    assert len(registry) == 0


def test_registry_finds_available_agents(
    registry: AgentRegistry, athena: Agent, apollo: Agent
) -> None:
    hermes = Agent("Hermes", "Messenger")

    registry.register(athena)
    registry.register(apollo)
    registry.register(hermes)

    apollo.transition_to(AgentState.BUSY)
    hermes.transition_to(AgentState.DISABLED)

    assert registry.get_available_agents() == [athena]
    assert len(registry) == 3
    assert apollo.id in registry
    assert hermes.id in registry


def test_registry_reflects_agent_state_changes(
    registry: AgentRegistry, athena: Agent
) -> None:
    registry.register(athena)

    assert registry.get_available_agents() == [athena]

    athena.transition_to(AgentState.BUSY)

    assert registry.get_available_agents() == []

    athena.transition_to(AgentState.IDLE)

    assert registry.get_available_agents() == [athena]

    athena.transition_to(AgentState.DISABLED)

    assert registry.get_available_agents() == []
    assert len(registry) == 1
    assert registry.get(athena.id) is athena
    assert registry.find_by_capability("dns") == [athena]


@pytest.mark.parametrize("state", [AgentState.IDLE, AgentState.DISABLED])
def test_registry_can_unregister_agent(
    registry: AgentRegistry, athena: Agent, state: AgentState
) -> None:
    registry.register(athena)

    if state == AgentState.DISABLED:
        athena.transition_to(state)

    registry.unregister(athena.id)

    assert len(registry) == 0
    assert athena.id not in registry
    assert registry.list_agents() == []
    assert isinstance(athena, Agent)
    assert athena.state == state


def test_registry_cannot_unregister_busy_agent(
    registry: AgentRegistry, athena: Agent
) -> None:
    registry.register(athena)

    athena.transition_to(AgentState.BUSY)

    with pytest.raises(AgentRemovalError) as exc_info:
        registry.unregister(athena.id)

    assert str(exc_info.value) == f"Cannot remove busy agent with id {athena.id}"
    assert len(registry) == 1
    assert athena.id in registry
    assert registry.get(athena.id) is athena
    assert athena.state == AgentState.BUSY


def test_registry_cannot_unregister_missing_agent(
    registry: AgentRegistry, athena: Agent
) -> None:
    registry.register(athena)
    agent_id = uuid4()

    with pytest.raises(AgentNotFoundError) as exc_info:
        registry.unregister(agent_id)

    assert str(exc_info.value) == f"Agent with id {agent_id} was not found"
    assert registry.get(athena.id) is athena


@pytest.mark.parametrize("invalid_id", [None, 123, "invalid", True, [], str(uuid4())])
def test_registry_rejects_invalid_removal_id(
    registry: AgentRegistry, athena: Agent, invalid_id: object
) -> None:
    registry.register(athena)

    with pytest.raises(AgentRegistryError) as exc_info:
        registry.unregister(invalid_id)

    assert str(exc_info.value) == "Agent id must be a UUID"
    assert len(registry) == 1
    assert registry.get(athena.id) is athena
