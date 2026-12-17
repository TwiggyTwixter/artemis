# Project Artemis

**Personal intelligence. Controlled autonomy.**

Artemis is a local-first, security-focused multi-agent framework designed for personal creativity, knowledge management and technical production.

The project explores the engineering principles behind AI agents, including orchestration, structured communication, tool execution, persistent memory and human-controlled autonomy.

## Project Objectives

- Build a modular multi-agent framework from scratch.
- Support interchangeable AI reasoning providers.
- Enable collaboration between personal and technical agents.
- Enforce resource limits and execution permissions.
- Provide transparent and auditable agent operations.
- Minimise unnecessary AI usage and operational costs.

## Planned Capabilities

### Personal Workspace

- Creative brainstorming
- Interactive mind mapping
- Research and knowledge management
- Project planning
- Multi-agent discussion workshops
- Personal learning assistance

### Production Workspace

- Software development
- Linux system administration
- Network engineering
- Cybersecurity analysis
- Automated testing and quality assurance

## Design Principles

- Local-first architecture
- Human-in-the-loop execution
- Principle of least privilege
- Provider independence
- Controlled resource consumption
- Structured inter-agent communication
- Security by design

## Technology Stack

- Python 3.12+
- Asyncio
- SQLite (planned)
- FastAPI (planned)
- Pytest
- Ruff

## Project Status

Version: 0.0.1

Artemis is currently in early development. The initial milestone focuses on deterministic agent communication without requiring an external AI provider.

## Development Setup

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

## Testing

```bash
python -m pytest
```

## Code Quality

```bash
ruff check .
ruff format --check .
```

## Security

See [SECURITY.md](SECURITY.md) for the project's security principles.

## Licence

To be determined.
