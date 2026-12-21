"""Student test (A3, T.I.Q.S.): safe backend errors reach the MCP client as ToolError text."""
import uuid
import pytest
from mcp.server.mcpserver.exceptions import ToolError
from gateway import server
from gateway.backend import BackendError


def test_backend_error_becomes_safe_tool_error(monkeypatch):
    cid = uuid.uuid4()
    def boom(self, account_id):
        raise BackendError("NOT_FOUND", cid)
    monkeypatch.setattr(server.BankingClient, "get_account", boom)
    with pytest.raises(ToolError) as info:
        server._safe(lambda: server.BankingClient().get_account(9999))
    msg = str(info.value)
    assert "[NOT_FOUND]" in msg and str(cid) in msg
    assert "http" not in msg.lower() and "token" not in msg.lower()


def test_other_exceptions_are_not_converted():
    with pytest.raises(ZeroDivisionError):
        server._safe(lambda: 1 / 0)  # unexpected bugs stay masked by the SDK, not re-worded
