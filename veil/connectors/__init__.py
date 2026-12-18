"""AI provider connectors and local desktop command router for Veil."""

from .antigravity import AntigravityConnector
from .base import AgentAction, AgentTurn, ProviderStatus
from .codex import CodexConnector
from .local_commands import LocalCommandResult, match_local_command
from .openai_compat import OpenAICompatConnector
from .router import AgentRouter

__all__ = [
    "AgentAction",
    "AgentRouter",
    "AgentTurn",
    "AntigravityConnector",
    "CodexConnector",
    "LocalCommandResult",
    "OpenAICompatConnector",
    "ProviderStatus",
    "match_local_command",
]
