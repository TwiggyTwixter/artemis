# Security Policy

## Security Philosophy

Artemis is designed around controlled autonomy, least privilege and explicit trust boundaries.

AI-generated instructions and responses must be treated as untrusted input.

## Security Requirements

- Agents must not receive unrestricted system access by default.
- Tool permissions must be enforced programmatically.
- Privileged operations must require explicit human approval.
- Agent inputs and outputs must be validated.
- Execution time and resource consumption must be bounded.
- Sensitive information must not be exposed unnecessarily to external providers.
- Credentials must never be committed to version control.
- Agent actions and delegation must be auditable.
- Paid AI providers must not be enabled automatically.

## Threat Model

Artemis will progressively address the following security risks:

- Prompt injection
- Command injection
- Unauthorised tool execution
- Privilege escalation
- Sensitive data disclosure
- Resource exhaustion
- Uncontrolled agent recursion
- Memory poisoning
- Insecure inter-agent communication
- Dependency and supply-chain compromise

## Current Limitations

Artemis is an early-stage experimental framework.

The security requirements described above represent design objectives and are not yet fully implemented.

Artemis should not be trusted with sensitive production environments until appropriate security controls have been implemented and independently tested.
