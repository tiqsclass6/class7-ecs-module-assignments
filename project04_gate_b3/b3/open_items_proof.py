"""Private proof for bank workload identity and one correlation id.

Prints statuses and correlation ids only. Never prints tokens or ledger fields.
"""
from __future__ import annotations

import os
import ssl
import sys

import httpx

MCP_URL = os.environ["PRIVATE_MCP_URL"]
TOKEN_URL = os.environ["ISSUER_TOKEN_URL"]
CLIENT_ID = os.environ["ISSUER_CLIENT_ID"]
CLIENT_SECRET = os.environ["ISSUER_CLIENT_SECRET"]
CA_PEM = os.environ["BANK_READ_CA_PEM"]
CORRELATION = os.environ["LIVE_CORRELATION_ID"]
MODE = os.environ.get("PROOF_MODE", "mcp")
failures = 0


def record(ok: bool, message: str) -> None:
    global failures
    if not ok:
        failures += 1
    print(("PASS  " if ok else "FAIL  ") + message, flush=True)


def classroom_tls() -> ssl.SSLContext:
    context = ssl.create_default_context()
    context.load_verify_locations(cadata=CA_PEM)
    return context


def mint() -> str:
    response = httpx.post(
        TOKEN_URL,
        data={
            "grant_type": "client_credentials",
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "lab_case": "valid",
        },
        timeout=15,
        trust_env=False,
    )
    if response.status_code != 200 or "access_token" not in response.json():
        raise SystemExit("issuer token request failed")
    return response.json()["access_token"]


def exchange(subject: str) -> str:
    response = httpx.post(
        TOKEN_URL,
        data={
            "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
            "client_id": os.environ["GATEWAY_CLIENT_ID"],
            "client_secret": os.environ["GATEWAY_CLIENT_SECRET"],
            "subject_token": subject,
            "subject_token_type": "urn:ietf:params:oauth:token-type:access_token",
            "audience": os.environ["BANK_AUDIENCE"],
        },
        timeout=15,
        trust_env=False,
    )
    if response.status_code != 200:
        raise SystemExit("bank token exchange failed")
    token = response.json().get("access_token")
    if not isinstance(token, str) or token == subject or token.count(".") != 2:
        raise SystemExit("bank token exchange returned an unusable token")
    return token


def mcp_call(token: str, account_id: int) -> httpx.Response:
    headers = {
        "content-type": "application/json",
        "accept": "application/json",
        "authorization": "Bearer " + token,
        "x-correlation-id": CORRELATION,
    }
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "get_account_summary",
            "arguments": {"account_id": account_id, "purpose": "investigation"},
        },
    }
    with httpx.Client(verify=classroom_tls(), follow_redirects=False, trust_env=False, timeout=20) as client:
        return client.post(MCP_URL, headers=headers, json=payload)


def bank_get(account_id: int, headers: dict[str, str]) -> httpx.Response:
    base = os.environ["BANK_READ_BASE_URL"].rstrip("/")
    with httpx.Client(verify=classroom_tls(), follow_redirects=False, trust_env=False, timeout=15) as client:
        return client.get(base + f"/internal/v1/accounts/{account_id}", headers=headers)


def prove_mcp() -> None:
    token = mint()
    allowed = mcp_call(token, 1001)
    record(allowed.status_code == 200, f"entitled account 1001 -> {allowed.status_code}")
    record(token not in allowed.text, "entitled response does not echo the access token")
    record('"isError":true' not in allowed.text.replace(" ", ""), "entitled response is not an MCP error")
    record(allowed.headers.get("x-correlation-id") == CORRELATION, "entitled response echoes the requested correlation id")
    denied = mcp_call(token, 9999)
    record(denied.status_code == 403, f"account 9999 -> {denied.status_code}")
    record(token not in denied.text, "denied response does not echo the access token")
    record(denied.headers.get("x-correlation-id") == CORRELATION, "denied response echoes the requested correlation id")
    print("CORRELATION " + CORRELATION, flush=True)


def prove_bank() -> None:
    subject = mint()
    bank_token = exchange(subject)
    allowed = bank_get(1001, {"Authorization": "Bearer " + bank_token, "X-Correlation-ID": CORRELATION})
    record(allowed.status_code == 200, f"bank workload token reads account 1001 -> {allowed.status_code}")
    record(allowed.headers.get("x-correlation-id") == CORRELATION, "bank echoes the requested correlation id")
    denied = bank_get(9999, {"Authorization": "Bearer " + bank_token, "X-Correlation-ID": CORRELATION})
    record(denied.status_code == 403, f"bank workload token cannot read account 9999 -> {denied.status_code}")
    mcp_denied = bank_get(1001, {"Authorization": "Bearer " + subject})
    record(mcp_denied.status_code in (401, 403), f"MCP audience token rejected by bank -> {mcp_denied.status_code}")
    missing = bank_get(1001, {})
    record(missing.status_code in (401, 403), f"missing bank token rejected -> {missing.status_code}")
    shared = os.environ.get("SHARED_BANK_TOKEN", "")
    if shared:
        bearer = bank_get(1001, {"Authorization": "Bearer " + shared})
        header = bank_get(1001, {"X-Internal-Service-Token": shared})
        record(bearer.status_code in (401, 403), f"shared token bearer rejected -> {bearer.status_code}")
        record(header.status_code in (401, 403), f"shared service header rejected -> {header.status_code}")
    else:
        record(False, "shared bank token was not supplied for the negative check")
    print("CORRELATION " + CORRELATION, flush=True)


def main() -> None:
    if not MCP_URL.startswith("https://mcp-auth.seir-b3.internal:") or "BEGIN CERTIFICATE" not in CA_PEM:
        raise SystemExit("proof configuration missing")
    if MODE == "mcp":
        prove_mcp()
    elif MODE == "bank":
        prove_bank()
    else:
        raise SystemExit("unknown proof mode")
    if failures:
        raise SystemExit(f"{failures} checks failed")
    print("OPEN_ITEMS_PROOF_OK " + MODE, flush=True)


if __name__ == "__main__":
    main()
