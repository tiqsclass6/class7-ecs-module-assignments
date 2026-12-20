"""Gate A2 live proof (student addition, T.I.Q.S.).

Runs INSIDE a disposable container that can reach the synthetic Lab 03 database.
1. Starts the private bank read adapter on loopback (127.0.0.1:8765).
2. Checks the adapter's authentication and input validation directly.
3. Launches the MCP gateway over stdio with a real MCP client, lists tools and
   calls both tools, including keyset paging and invalid arguments.

Secrets (service token, DSN, cursor key) come from the environment and are never printed.
"""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import time

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

BASE = "http://127.0.0.1:8765"
TOKEN = os.environ["BANK_READ_TOKEN"]


def show(title: str, value) -> None:
    print(f"\n--- {title}")
    print(value if isinstance(value, str) else json.dumps(value, indent=2, default=str))


def adapter_checks() -> None:
    with httpx.Client(timeout=5, trust_env=False) as c:
        def code(path, token=None, **params):
            headers = {"X-Internal-Service-Token": token} if token is not None else {}
            return c.get(BASE + path, headers=headers, params=params).status_code

        rows = [
            ("no service token", "/internal/v1/accounts/1001", None, {}, 403),
            ("wrong service token", "/internal/v1/accounts/1001", "x" * 40, {}, 403),
            ("valid token, account 1001", "/internal/v1/accounts/1001", TOKEN, {}, 200),
            ("unknown account 9999", "/internal/v1/accounts/9999", TOKEN, {}, 404),
            ("account 0", "/internal/v1/accounts/0", TOKEN, {}, 422),
            ("history limit 51 (max 50)", "/internal/v1/accounts/1001/transactions", TOKEN, {"limit": 51}, 422),
            ("tampered cursor", "/internal/v1/accounts/1001/transactions", TOKEN, {"cursor": "AAAA.BBBB"}, 400),
            ("no OpenAPI/docs exposed", "/openapi.json", TOKEN, {}, 404),
            ("no write route (POST transfers)", None, TOKEN, {}, 405),
        ]
        print("--- Bank read adapter: authentication and validation (direct HTTP)")
        ok = True
        for name, path, token, params, expected in rows:
            if path is None:
                got = c.post(BASE + "/internal/v1/transfers", headers={"X-Internal-Service-Token": TOKEN}, json={}).status_code
                expected_set = {404, 405}
            else:
                got = code(path, token, **params)
                expected_set = {expected} if name != "tampered cursor" else {400, 403, 422}
            result = "PASS" if got in expected_set else "FAIL"
            ok &= result == "PASS"
            print(f"{result}  {name:<34} HTTP {got} (expected {'/'.join(map(str, sorted(expected_set)))})")
        print("Adapter checks:", "PASS" if ok else "FAIL")

        # A cursor issued for account 1001 must not work for account 1002 (account-scoped HMAC).
        page = c.get(BASE + "/internal/v1/accounts/1001/transactions", params={"limit": 1},
                     headers={"X-Internal-Service-Token": TOKEN}).json()
        cur = page.get("next_cursor")
        if cur:
            got = c.get(BASE + "/internal/v1/accounts/1002/transactions", params={"cursor": cur},
                        headers={"X-Internal-Service-Token": TOKEN}).status_code
            print(f"{'PASS' if got in (400, 403, 422) else 'FAIL'}  cursor from 1001 replayed on 1002   HTTP {got}")


async def mcp_checks() -> None:
    params = StdioServerParameters(command=sys.executable, args=["-m", "gateway.server"], env=dict(os.environ))
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            names = sorted(t.name for t in tools.tools)
            show("MCP tools/list", names)
            print("PASS  exactly two read-only tools" if names == ["get_account_summary", "get_transaction_history"] else "FAIL  unexpected tool list")

            async def call(tool, args):
                r = await session.call_tool(tool, args)
                # MCP SDK v2 uses snake_case fields (structured_content / is_error); v1 used camelCase.
                structured = getattr(r, "structured_content", getattr(r, "structuredContent", None))
                is_error = bool(getattr(r, "is_error", getattr(r, "isError", False)))
                body = structured if structured is not None else [getattr(c, "text", str(c)) for c in r.content]
                return is_error, body

            for acct in (1001, 1002):
                err, body = await call("get_account_summary", {"account_id": acct})
                show(f"tools/call get_account_summary({acct})  isError={err}", body)

            err, page1 = await call("get_transaction_history", {"account_id": 1001, "limit": 2})
            show("tools/call get_transaction_history(1001, limit=2)  page 1", page1)
            cursor = (page1.get("result", page1).get("data") or {}).get("next_cursor") if isinstance(page1, dict) else None
            if cursor:
                err, page2 = await call("get_transaction_history", {"account_id": 1001, "limit": 2, "cursor": cursor})
                show("tools/call get_transaction_history(1001, limit=2, cursor=<page 1 cursor>)  page 2", page2)
                ids1 = {i["transfer_id"] for i in page1.get("result", page1)["data"]["items"]}
                ids2 = {i["transfer_id"] for i in page2.get("result", page2)["data"]["items"]}
                print("PASS  page 2 has no overlap with page 1" if ids1.isdisjoint(ids2) else "FAIL  pages overlap")

            print("\n--- Invalid MCP arguments (each must be rejected, isError=True)")
            bad = [
                ("negative account", "get_account_summary", {"account_id": -5}),
                ("account as text", "get_account_summary", {"account_id": "1001; DROP TABLE accounts"}),
                ("limit 500", "get_transaction_history", {"account_id": 1001, "limit": 500}),
                ("forged cursor", "get_transaction_history", {"account_id": 1001, "cursor": "forged.cursor"}),
                ("unknown tool (transfer)", "submit_transfer", {"from_account": 1001, "to_account": 1002, "amount": "5.00"}),
            ]
            for name, tool, args in bad:
                try:
                    err, body = await call(tool, args)
                except Exception as exc:  # protocol-level rejection also counts as a denial
                    err, body = True, type(exc).__name__
                text = json.dumps(body, default=str)[:110]
                print(f"{'PASS' if err else 'FAIL'}  {name:<26} isError={err}  {text}")


def main() -> None:
    adapter = subprocess.Popen([sys.executable, "-m", "uvicorn", "bank_read.app:app", "--host", "127.0.0.1",
                                "--port", "8765", "--log-level", "warning"])
    try:
        for _ in range(40):
            try:
                if httpx.get(BASE + "/internal/health", timeout=1, trust_env=False).status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.25)
        adapter_checks()
        asyncio.run(mcp_checks())
    finally:
        adapter.terminate()
        adapter.wait(timeout=10)


if __name__ == "__main__":
    main()
