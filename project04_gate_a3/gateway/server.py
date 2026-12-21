"""Gate A2 LOCAL STDIO MCP, never a publicly listening HTTP service."""
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from gateway.backend import BankingClient, BackendError
from contracts.models import ToolEnvelope

mcp = MCPServer("SEIR Synthetic Banking Read Gateway")


def _safe(call):
    """Student change (A3, T.I.Q.S.): MCP SDK v2 hides the message of any exception that is
    not a ToolError, so the client only saw "Error executing tool ...". BackendError messages
    are safe by construction (reason code + correlation ID, no URL, token or bank payload),
    so they are re-raised as ToolError to let the caller quote the correlation ID."""
    try:
        return call()
    except BackendError as exc:
        raise ToolError(str(exc)) from None


@mcp.tool()
def get_account_summary(account_id: int) -> ToolEnvelope:
    """Read account summary for one synthetic classroom account. No balance changes."""
    return _safe(lambda: BankingClient().get_account(account_id))

@mcp.tool()
def get_transaction_history(account_id: int, limit: int = 20, cursor: str | None = None) -> ToolEnvelope:
    """Read the newest synthetic transactions, using bounded keyset pagination."""
    return _safe(lambda: BankingClient().get_history(account_id,limit,cursor))

if __name__ == "__main__":
    mcp.run(transport="stdio")
