from __future__ import annotations


class AgentCredentialError(Exception):
    """Base for agent-credential domain errors."""


class CredentialNotFoundError(AgentCredentialError):
    pass


class CredentialAlreadyRevokedError(AgentCredentialError):
    pass
