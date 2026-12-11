"""Business logic. Plain functions taking a sqlite3 connection, no MCP code,
so they can be unit tested and reused outside the server."""


class OmniChainError(ValueError):
    """Bad input or a guardrail refusal. The message is shown to the AI client."""
