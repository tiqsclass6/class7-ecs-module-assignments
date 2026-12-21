"""Private VPC client for Gate B3 positive authorization and TLS checks."""
from __future__ import annotations

import asyncio
import os
import ssl

import httpx
import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

MCP_URL = os.environ["PRIVATE_MCP_URL"]
TOKEN_URL = os.environ["ISSUER_TOKEN_URL"]
CLIENT_ID = os.environ["ISSUER_CLIENT_ID"]
CLIENT_SECRET = os.environ["ISSUER_CLIENT_SECRET"]
AUDIENCE = os.environ["MCP_AUDIENCE"]
CA_PEM = os.environ["BANK_READ_CA_PEM"]
MODE = os.environ.get("B3_SMOKE_MODE", "positive")
failures = 0


def record(ok: bool, message: str) -> None:
    global failures
    if not ok:
        failures += 1
    print(("PASS  " if ok else "FAIL  ") + message, flush=True)


def tls_context() -> ssl.SSLContext:
    context = ssl.create_default_context()
    context.load_verify_locations(cadata=CA_PEM)
    return context


def mint(lab_case: str = "valid") -> str:
    response = httpx.post(
        TOKEN_URL,
        data={
            "grant_type": "client_credentials",
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "lab_case": lab_case,
        },
        timeout=15,
    )
    if response.status_code != 200 or "access_token" not in response.json():
        raise SystemExit(f"issuer token request failed: {response.status_code}")
    return response.json()["access_token"]


def post(token: str | None, payload: dict) -> httpx.Response:
    headers = {"content-type": "application/json", "accept": "application/json"}
    if token is not None:
        headers["authorization"] = "Bearer " + token
    with httpx.Client(verify=tls_context(), follow_redirects=False, trust_env=False, timeout=15) as client:
        return client.post(MCP_URL, headers=headers, json=payload)


def tool_call(name: str, account_id: int) -> dict:
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": name, "arguments": {"account_id": account_id, "purpose": "investigation"}},
    }


class Bearer(httpx2.Auth):
    def __init__(self, token: str):
        self.token = token

    def auth_flow(self, request):
        request.headers["Authorization"] = "Bearer " + self.token
        yield request


async def sdk_checks(token: str) -> None:
    context = tls_context()
    async with httpx2.AsyncClient(verify=context, auth=Bearer(token), timeout=20, trust_env=False) as http:
        transport = streamable_http_client(MCP_URL, http_client=http)
        async with Client(transport) as client:
            listed = await client.list_tools()
            names = sorted(tool.name for tool in listed.tools)
            record(names == ["get_account_summary", "get_transaction_history"], "SDK lists the two read tools")
            account = await client.call_tool("get_account_summary", {"account_id": 1001})
            record(not account.is_error, "SDK get_account_summary for entitled account 1001")
            history = await client.call_tool("get_transaction_history", {"account_id": 1001, "limit": 2})
            record(not history.is_error, "SDK get_transaction_history for entitled account 1001")
            try:
                denied = await client.call_tool("get_account_summary", {"account_id": 9999})
                record(bool(denied.is_error), "SDK get_account_summary for account 9999 is denied")
            except Exception as exc:
                record(True, "SDK get_account_summary for account 9999 is denied: " + type(exc).__name__)


def positive() -> None:
    try:
        with httpx.Client(verify=True, follow_redirects=False, trust_env=False, timeout=10) as client:
            client.post(MCP_URL, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        record(False, "public CA trust must not accept the classroom certificate")
    except httpx.HTTPError:
        record(True, "public CA trust rejects the classroom certificate")

    metadata = httpx.get(
        MCP_URL.removesuffix("/mcp") + "/.well-known/oauth-protected-resource",
        verify=tls_context(),
        timeout=10,
        trust_env=False,
    )
    body = metadata.json() if metadata.status_code == 200 else {}
    record(metadata.status_code == 200 and body.get("resource") == AUDIENCE, "protected resource metadata advertises the MCP audience")

    missing = post(None, tool_call("get_account_summary", 1001))
    record(missing.status_code == 401, f"missing bearer token -> {missing.status_code}")

    token = mint("valid")
    wrong = post(mint("wrong_audience"), tool_call("get_account_summary", 1001))
    record(wrong.status_code == 401, f"bank audience on MCP request -> {wrong.status_code}")
    expired = post(mint("expired"), tool_call("get_account_summary", 1001))
    record(expired.status_code == 401, f"expired token -> {expired.status_code}")
    forged = token[:-4] + ("A" if token[-4] != "A" else "B") + token[-3:]
    forged_response = post(forged, tool_call("get_account_summary", 1001))
    record(forged_response.status_code == 401, f"forged token -> {forged_response.status_code}")

    allowed = post(token, tool_call("get_account_summary", 1001))
    record(allowed.status_code == 200, f"authorized account summary -> {allowed.status_code}")
    record('"isError":true' not in allowed.text.replace(" ", ""), "authorized account summary is not an MCP error")
    record(token not in allowed.text, "proxy response does not echo the access token")
    correlation = allowed.headers.get("x-correlation-id", "")
    record(bool(correlation), "authorized response returns a correlation id")
    if correlation:
        print("CORRELATION " + correlation, flush=True)

    history = post(token, {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {"name": "get_transaction_history", "arguments": {"account_id": 1001, "limit": 2, "purpose": "investigation"}},
    })
    record(history.status_code == 200, f"authorized transaction history -> {history.status_code}")

    denied = post(token, tool_call("get_account_summary", 9999))
    record(denied.status_code == 403, f"account 9999 -> {denied.status_code}")
    reviewer = post(mint("compliance_reviewer"), tool_call("get_account_summary", 1001))
    record(reviewer.status_code == 403, f"compliance_reviewer -> {reviewer.status_code}")
    unknown = post(token, tool_call("transfer_funds", 1001))
    record(unknown.status_code == 400, f"transfer_funds -> {unknown.status_code}")

    import asyncio as _asyncio
    _asyncio.run(sdk_checks(token))


def opa_down() -> None:
    token = mint("valid")
    response = post(token, tool_call("get_account_summary", 1001))
    record(response.status_code == 503, f"OPA unavailable -> {response.status_code}")
    record(token not in response.text, "OPA outage response does not echo the access token")


def main() -> None:
    if not MCP_URL.startswith("https://mcp-auth.seir-b3.internal:") or "BEGIN CERTIFICATE" not in CA_PEM:
        raise SystemExit("B3 positive smoke configuration missing")
    if MODE == "opa_down":
        opa_down()
    elif MODE == "positive":
        positive()
    else:
        raise SystemExit("unknown smoke mode")
    if failures:
        raise SystemExit(f"{failures} checks failed")
    print("B3_POSITIVE_SMOKE_OK" if MODE == "positive" else "B3_OPA_OUTAGE_OK")


if __name__ == "__main__":
    main()
