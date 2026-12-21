"""Private VPC client for the live denied-account trace. Never print tokens or response bodies."""
from __future__ import annotations

import os
import sys

import httpx

from b3.positive_smoke import MCP_URL, mint, tls_context, tool_call

INCIDENT = os.environ["LIVE_INCIDENT_ID"]
CORRELATION = os.environ["LIVE_CORRELATION_ID"]
ALLOW_CORRELATION = os.environ["LIVE_ALLOW_CORRELATION_ID"]


def post(token: str, account_id: int, correlation: str) -> httpx.Response:
    headers = {
        "content-type": "application/json",
        "accept": "application/json",
        "authorization": "Bearer " + token,
        "x-incident-id": INCIDENT,
        "x-correlation-id": correlation,
    }
    with httpx.Client(verify=tls_context(), follow_redirects=False, trust_env=False, timeout=20) as client:
        return client.post(MCP_URL, headers=headers, json=tool_call("get_account_summary", account_id))


def main() -> None:
    token = mint("valid")
    denied = post(token, 9999, CORRELATION)
    allowed = post(token, 1001, ALLOW_CORRELATION)
    deny_ok = denied.status_code == 403 and token not in denied.text
    allow_ok = (
        allowed.status_code == 200
        and token not in allowed.text
        and '"isError":true' not in allowed.text.replace(" ", "")
    )
    print(f"DENY_STATUS {denied.status_code}")
    print(f"DENY_CORRELATION {denied.headers.get('x-correlation-id', '')}")
    print(f"ALLOW_STATUS {allowed.status_code}")
    print(f"ALLOW_CORRELATION {allowed.headers.get('x-correlation-id', '')}")
    print("TOKEN_ECHO " + ("yes" if token in denied.text or token in allowed.text else "no"))
    if not deny_ok or not allow_ok:
        print("LIVE_INCIDENT_FAILED")
        sys.exit(1)
    print("LIVE_INCIDENT_OK")


if __name__ == "__main__":
    main()
