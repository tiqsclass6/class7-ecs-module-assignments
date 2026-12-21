"""Gate A2 LOCAL STDIO MCP, never a publicly listening HTTP service."""
from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from gateway.backend import BankingClient
from gateway.request_context import current_correlation
from contracts.models import ToolEnvelope
from contracts.audit import parse_id

mcp = MCPServer("SEIR Synthetic Banking Read Gateway")


def _correlation(ctx: Context):
    # Prefer the header captured by the loopback middleware. The SDK context is
    # only a fallback. A correlation label is not an identity assertion.
    bound = current_correlation()
    if bound is not None:
        return bound
    headers = ctx.headers or {}
    return parse_id(headers.get("x-correlation-id"))


@mcp.tool()
def get_account_summary(account_id: int, ctx: Context) -> ToolEnvelope:
    """Read account summary for one synthetic classroom account. No balance changes."""
    return BankingClient().get_account(account_id, correlation_id=_correlation(ctx))

@mcp.tool()
def get_transaction_history(account_id: int, ctx: Context, limit: int = 20, cursor: str | None = None) -> ToolEnvelope:
    """Read the newest synthetic transactions, using bounded keyset pagination."""
    return BankingClient().get_history(account_id, limit, cursor, correlation_id=_correlation(ctx))

if __name__ == "__main__":
    mcp.run(transport="stdio")
