from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest

from artemis.core.agent import Agent
from artemis.core.exceptions import InvalidAgentConfiguration, InvalidStateTransition
from artemis.core.state import AgentState


def test_agent_default_initialisation() -> None:
    name = "Athena"
    role = "Network Engineer"

    athena = Agent(name, role)

    assert athena.name == name
    assert athena.role == role
    assert isinstance(athena.id, UUID)
    assert athena.description == ""
    assert athena.capabilities == set()
    assert athena.state == AgentState.IDLE
    assert athena.created_at.utcoffset() == timedelta()


def test_agent_ids_are_unique() -> None:
    firstName = "Athena"
    secondName = "Apollo"
    firstRole = "Network Engineer"
    secondRole = "Security Engineer"

    athena = Agent(firstName, firstRole)
    apollo = Agent(secondName, secondRole)

    assert athena.id != apollo.id


def test_agent_capabilities_are_independent() -> None:
    first_name = "Athena"
    second_name = "Apollo"
    first_role = "Network Engineer"
    second_role = "Security Engineer"

    athena = Agent(first_name, first_role)
    apollo = Agent(second_name, second_role)

    athena.capabilities.add("routing")

    assert "routing" in athena.capabilities
    assert apollo.capabilities == set()
    assert athena.capabilities is not apollo.capabilities


def test_agent_custom_initilisation() -> None:
    name = "Athena"
    role = "Network Engineer"
    description = "Network diagnostics and troubleshooting"
    agent_id = uuid4()
    capabilities = {"routing", "dns", "firewall"}
    created_at = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)

    athena = Agent(name, role, description, agent_id, capabilities, created_at)

    assert athena.name == name
    assert athena.role == role
    assert athena.description == description
    assert athena.id == agent_id
    assert athena.capabilities == capabilities
    assert athena.created_at == created_at
    assert athena.state == AgentState.IDLE


def test_agent_creation_timestamp() -> None:
    before = datetime.now(UTC)
    athena = Agent("Athena", "Network Engineer")
    after = datetime.now(UTC)

    assert isinstance(athena.created_at, datetime)
    assert athena.created_at >= before and athena.created_at <= after
    assert athena.created_at.utcoffset() == timedelta(0)


@pytest.mark.parametrize("name", ["", "  ", 123, None, True, []])
def test_agent_rejects_invalid_name(name: object) -> None:
    role = "Network Engineer"

    with pytest.raises(InvalidAgentConfiguration) as exc_info:
        Agent(name, role)

    assert str(exc_info.value) == "Agent name must be a non-empty string"


@pytest.mark.parametrize("role", ["", "  ", 123, None, True, []])
def test_agent_rejects_invalid_role(role: object) -> None:
    name = "Athena"

    with pytest.raises(InvalidAgentConfiguration) as exc_info:
        Agent(name, role)

    assert str(exc_info.value) == "Agent role must be a non-empty string"


@pytest.mark.parametrize(
    "capabilities", [[], {}, "routing", None, 123, ("routing", "dns")]
)
def test_agent_rejects_invalid_capabilities_type(capabilities: object) -> None:
    name = "Athena"
    role = "Network Engineer"

    with pytest.raises(InvalidAgentConfiguration) as exc_info:
        Agent(name, role, capabilities=capabilities)

    assert str(exc_info.value) == "Agent capabilities must be a set"


@pytest.mark.parametrize(
    "capabilities", [{""}, {"  "}, {123}, {None}, {"routing", 123}, {"routing", ""}]
)
def test_agent_rejects_invalid_capability_contents(capabilities: set[object]) -> None:
    name = "Athena"
    role = "Network Engineer"

    with pytest.raises(InvalidAgentConfiguration) as exc_info:
        Agent(name, role, capabilities=capabilities)

    assert (
        str(exc_info.value) == "Agent capabilities must contain only non-empty strings"
    )


@pytest.mark.parametrize("description", [123, None, True, [], {}, 3.14])
def test_agent_rejects_invalid_description(description: object) -> None:
    name = "Athena"
    role = "Network Engineer"

    with pytest.raises(InvalidAgentConfiguration) as exc_info:
        Agent(name, role, description=description)

    assert str(exc_info.value) == "Agent description must be a string"


@pytest.mark.parametrize("id", ["", "invalid-uuid", str(uuid4()), 123, None, True])
def test_agent_rejects_invalid_id(id: object) -> None:
    name = "Athena"
    role = "Network Engineer"

    with pytest.raises(InvalidAgentConfiguration) as exc_info:
        Agent(name, role, id=id)

    assert str(exc_info.value) == "Agent id must be a UUID"


@pytest.mark.parametrize(
    "created_at", ["2026-12-18T12:00:00Z", 1766059200, None, True, [], {}]
)
def test_agent_rejects_invalid_timestamp_type(created_at: object) -> None:
    name = "Athena"
    role = "Network Engineer"

    with pytest.raises(InvalidAgentConfiguration) as exc_info:
        Agent(name, role, created_at=created_at)

    assert str(exc_info.value) == "Agent creation timestamp must be a datetime object"


@pytest.mark.parametrize(
    "created_at",
    [
        datetime(2026, 12, 18, 12, 0),
        datetime(2026, 12, 18, 12, 0, tzinfo=timezone(timedelta(hours=2))),
        datetime(2026, 12, 18, 12, 0, tzinfo=(timezone(timedelta(hours=-5)))),
    ],
)
def test_agent_rejects_invalid_timestamp_timezone(
    created_at: datetime,
) -> None:
    name = "Athena"
    role = "Network Engineer"

    with pytest.raises(InvalidAgentConfiguration) as exc_info:
        Agent(name, role, created_at=created_at)

    assert str(exc_info.value) == "Agent creation timestamp must be in UTC"


def test_agent_valid_state_transition() -> None:
    name = "Athena"
    role = "Network Engineer"

    athena = Agent(name, role)

    athena.transition_to(AgentState.BUSY)

    assert athena.state == AgentState.BUSY


def test_agent_invalid_state_transition() -> None:
    name = "Athena"
    role = "Network Engineer"

    athena = Agent(name, role)

    athena.transition_to(AgentState.BUSY)

    with pytest.raises(InvalidStateTransition) as exc_info:
        athena.transition_to(AgentState.DISABLED)

    assert str(exc_info.value) == "Invalid agent state transition: busy - > disabled"
    assert athena.state == AgentState.BUSY


def test_agent_state_is_read_only() -> None:
    name = "Athena"
    role = "Network Engineer"

    athena = Agent(name, role)

    with pytest.raises(AttributeError):
        athena.state = AgentState.BUSY

    assert athena.state == AgentState.IDLE
