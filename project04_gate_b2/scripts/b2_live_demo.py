"""Gate B2 loopback proof against a real MCP server, OPA, and synthetic ledger."""
from __future__ import annotations

import asyncio
import json
import os
import socket
import time
from pathlib import Path

import httpx2
import jwt
from mcp import Client

ISSUER = os.environ["MCP_ISSUER"]
AUDIENCE = os.environ["MCP_AUDIENCE"]
KEY = Path("/tmp/b2-issuer/issuer.key").read_text(encoding="utf-8")
PROXY = "http://127.0.0.1:8000/mcp"
UPSTREAM = "http://127.0.0.1:8001/mcp"
AUDIT = Path(os.environ.get("B2_PROXY_LOG", "/tmp/b2-proxy.log"))
SPY = Path(os.environ.get("B2_BANK_SPY", "/tmp/b2-bank-spy.jsonl"))
failures = 0


def record(ok: bool, message: str) -> None:
    global failures
    if not ok:
        failures += 1
    print(("PASS  " if ok else "FAIL  ") + message)


class Bearer(httpx2.Auth):
    def __init__(self, token: str):
        self.token = token

    def auth_flow(self, request):
        request.headers["Authorization"] = "Bearer " + self.token
        yield request


def mint(**changes) -> str:
    now = int(time.time())
    payload = {
        "iss": ISSUER,
        "sub": "student01",
        "aud": AUDIENCE,
        "exp": now + 600,
        "iat": now,
        "nbf": now - 5,
        "client_id": "classroom",
        "scope": "banking:read",
        "roles": ["ledger_observer"],
        "account_ids": [1001],
    }
    payload.update(changes)
    return jwt.encode(payload, KEY, algorithm="RS256", headers={"kid": "b2-proof"})


def listening(port: int) -> str:
    """Return bind addresses in LISTEN state for this TCP port."""
    found = []
    with open("/proc/net/tcp", encoding="utf-8") as handle:
        next(handle)
        for line in handle:
            parts = line.split()
            local, state = parts[1], parts[3]
            if state != "0A":
                continue
            ip_hex, port_hex = local.split(":")
            if int(port_hex, 16) != port:
                continue
            raw = bytes.fromhex(ip_hex)
            address = socket.inet_ntoa(raw[::-1])
            found.append(address)
    return ",".join(found) if found else "closed"


def post(token: str | None, payload: dict) -> httpx2.Response:
    headers = {"content-type": "application/json", "accept": "application/json"}
    if token is not None:
        headers["authorization"] = "Bearer " + token
    return httpx2.post(PROXY, headers=headers, json=payload, timeout=10)


def tool_call(name: str, account_id: int) -> dict:
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": name, "arguments": {"account_id": account_id, "purpose": "investigation"}},
    }


async def sdk_read(token: str) -> None:
    async with Client(PROXY, auth=Bearer(token)) as client:
        listed = await client.list_tools()
        names = sorted(tool.name for tool in listed.tools)
        record(names == ["get_account_summary", "get_transaction_history"], "SDK lists exactly the two read tools: " + ",".join(names))
        account = await client.call_tool("get_account_summary", {"account_id": 1001})
        record(not account.is_error, "SDK get_account_summary for entitled account 1001")
        history = await client.call_tool("get_transaction_history", {"account_id": 1001, "limit": 2})
        record(not history.is_error, "SDK get_transaction_history for entitled account 1001")
        try:
            denied = await client.call_tool("get_account_summary", {"account_id": 1002})
            record(bool(denied.is_error), "SDK get_account_summary for account 1002 is denied")
        except Exception as exc:
            # The proxy returns HTTP 403 for a policy deny. The MCP SDK surfaces that as an error.
            record(True, "SDK get_account_summary for account 1002 is denied: " + type(exc).__name__)


def main() -> None:
    token = mint()
    record(listening(8000) == "127.0.0.1", "proxy bind address is " + listening(8000))
    record(listening(8001) == "127.0.0.1", "MCP upstream bind address is " + listening(8001))
    record(listening(8181) == "127.0.0.1", "OPA bind address is " + listening(8181))

    missing = post(None, tool_call("get_account_summary", 1001))
    record(missing.status_code == 401, f"missing bearer token -> {missing.status_code}")
    wrong_aud = post(mint(aud="https://bank.seir-b3.internal/bank-read"), tool_call("get_account_summary", 1001))
    record(wrong_aud.status_code == 401, f"bank audience on MCP request -> {wrong_aud.status_code}")
    expired = post(mint(exp=int(time.time()) - 120), tool_call("get_account_summary", 1001))
    record(expired.status_code == 401, f"expired token -> {expired.status_code}")
    other = post(token, tool_call("get_account_summary", 1002))
    record(other.status_code == 403, f"entitled only to 1001, read 1002 -> {other.status_code}")
    unknown = post(token, tool_call("transfer_funds", 1001))
    record(unknown.status_code == 400, f"transfer_funds -> {unknown.status_code}")

    allowed = post(token, tool_call("get_account_summary", 1001))
    record(allowed.status_code == 200, f"authorized account summary -> {allowed.status_code}")
    record('"isError":true' not in allowed.text.replace(" ", ""), "authorized account summary is not an MCP error")
    record(token not in allowed.text, "proxy response does not echo the access token")

    bypass = httpx2.post(
        UPSTREAM,
        headers={"content-type": "application/json", "accept": "application/json"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
        timeout=10,
    )
    record(bypass.status_code == 200, "loopback MCP upstream still answers without a JWT; exposure control is the loopback bind")

    asyncio.run(sdk_read(token))

    spy_rows = [json.loads(line) for line in SPY.read_text(encoding="utf-8").splitlines() if line.strip()]
    business = [row for row in spy_rows if str(row.get("path", "")).startswith("/internal/v1/")]
    record(bool(business), f"bank adapter received {len(business)} business reads")
    record(all(row["service_token_present"] for row in business), "every bank business read carried the service token")
    record(all(not row["authorization_present"] for row in business), "no bank business read carried the client Authorization header")

    audit = AUDIT.read_text(encoding="utf-8", errors="replace")
    record("correlation_id" in audit and "mcp_auth_proxy" in audit, "proxy audit contains correlation IDs")
    record(token not in audit, "proxy audit does not contain the access token")
    record("balance" not in audit.lower() and "Synthetic" not in audit, "proxy audit does not contain account balance or display name")

    if failures:
        raise SystemExit(f"{failures} checks failed")
    print("B2_LOOPBACK_PROOF_OK")


if __name__ == "__main__":
    main()
