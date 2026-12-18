from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from artemis.core.exceptions import InvalidAgentConfiguration
from artemis.core.state import (
    AgentState,
    validate_agent_transition,
)


@dataclass
class Agent:
    name: str
    role: str
    description: str = ""
    id: UUID = field(default_factory=uuid4)
    capabilities: set[str] = field(default_factory=set)
    _state: AgentState = field(
        default=AgentState.IDLE,
        init=False,
        repr=False,
    )
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    # Configuration Validation
    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise InvalidAgentConfiguration("Agent name must be a non-empty string")
        if not isinstance(self.role, str) or not self.role.strip():
            raise InvalidAgentConfiguration("Agent role must be a non-empty string")
        if not isinstance(self.capabilities, set):
            raise InvalidAgentConfiguration("Agent capabilities must be a set")
        if any(
            not isinstance(capability, str) or not capability.strip()
            for capability in self.capabilities
        ):
            raise InvalidAgentConfiguration(
                "Agent capabilities must contain only non-empty strings"
            )
        if not isinstance(self.description, str):
            raise InvalidAgentConfiguration("Agent description must be a string")
        if not isinstance(self.id, UUID):
            raise InvalidAgentConfiguration("Agent id must be a UUID")
        if not isinstance(self.created_at, datetime):
            raise InvalidAgentConfiguration(
                "Agent creation timestamp must be a datetime object"
            )
        if self.created_at.utcoffset() != timedelta(0):
            raise InvalidAgentConfiguration("Agent creation timestamp must be in UTC")

    @property
    def state(self) -> AgentState:
        return self._state

    def transition_to(self, target: AgentState) -> None:
        validate_agent_transition(self.state, target)
        self._state = target
