"""Gate A3 live proof (student addition, T.I.Q.S.).

Runs INSIDE a disposable container on the synthetic Lab 03 database network.

    python scripts/a3_live_demo.py normal   # database up
    python scripts/a3_live_demo.py outage   # database stopped by the driver script
    python scripts/a3_live_demo.py scan     # privacy + schema check of every audit line

Audit logs are written by scripts/audit_runner.py to $AUDIT_DIR/bank.jsonl and gateway.jsonl.
Secrets come from the environment and are never printed.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import subprocess
import sys
import time
import uuid

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from contracts.audit import AuditEvent  # noqa: E402

BASE = "http://127.0.0.1:8765"
AUDIT_DIR = os.environ.get("AUDIT_DIR", "/audit")
BANK_LOG = os.path.join(AUDIT_DIR, "bank.jsonl")
GW_LOG = os.path.join(AUDIT_DIR, "gateway.jsonl")
TOKEN = os.environ["BANK_READ_TOKEN"]
RUNNER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "audit_runner.py")
CID_RE = re.compile(r"correlation_id=([0-9a-f-]{36})")
results: list[bool] = []


def check(ok: bool, text: str) -> None:
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {text}")


def events(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def by_cid(path: str, cid: str) -> list[dict]:
    return [e for e in events(path) if e["correlation_id"] == cid]


def wait_for_cid(path: str, cid: str, timeout_s: float = 15) -> list[dict]:
    """Bank audit lines are written when the adapter finishes. A stopped database can
    outlast the gateway's 3s HTTP timeout, so the proof waits for that later event."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        found = by_cid(path, cid)
        if found:
            return found
        time.sleep(0.25)
    return by_cid(path, cid)


def start_adapter() -> subprocess.Popen:
    env = dict(os.environ, AUDIT_LOG_FILE=BANK_LOG)
    p = subprocess.Popen([sys.executable, RUNNER, "bank"], env=env, stderr=subprocess.DEVNULL)
    for _ in range(40):
        try:
            if httpx.get(BASE + "/internal/health", timeout=1, trust_env=False).status_code == 200:
                return p
        except httpx.HTTPError:
            time.sleep(0.25)
    raise SystemExit("adapter did not start")


async def with_gateway(env_overrides: dict, fn):
    env = dict(os.environ, AUDIT_LOG_FILE=GW_LOG, **env_overrides)
    params = StdioServerParameters(command=sys.executable, args=[RUNNER, "gateway"], env=env)
    with open(os.devnull, "w") as quiet:  # audit lines also go to the file; keep the console readable
        async with stdio_client(params, errlog=quiet) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                return await fn(session)


async def call(session, tool, args):
    r = await session.call_tool(tool, args)
    structured = getattr(r, "structured_content", None)
    is_error = bool(getattr(r, "is_error", False))
    text = " ".join(getattr(c, "text", "") for c in r.content)
    return is_error, structured, text


async def normal_phase() -> None:
    async def main_session(s):
        print("--- DoD 2: the gateway's correlation ID is the one the bank adapter logs and returns")
        for tool, args in (("get_account_summary", {"account_id": 1001}),
                           ("get_transaction_history", {"account_id": 1001, "limit": 3})):
            err, body, _ = await call(s, tool, args)
            cid = body["correlation_id"]
            gw, bank = by_cid(GW_LOG, cid), by_cid(BANK_LOG, cid)
            check(not err and [e["reason_code"] for e in gw] == ["OK"] and [e["status_code"] for e in bank] == [200],
                  f"{tool}: envelope correlation_id {cid[:8]}… = gateway 'allow/OK' event = bank 'http_read 200' event")

        print("\n--- DoD 5: invalid tool input is denied before any HTTP call")
        bank_before = len(events(BANK_LOG))
        for tool, args in (("get_account_summary", {"account_id": -5}),
                           ("get_transaction_history", {"account_id": 1001, "limit": 500})):
            err, _, text = await call(s, tool, args)
            m = CID_RE.search(text)
            gw = by_cid(GW_LOG, m.group(1)) if m else []
            check(err and m is not None and [e["reason_code"] for e in gw] == ["INVALID_INPUT"],
                  f"{tool}{args}: isError, gateway event INVALID_INPUT/422")
        check(len(events(BANK_LOG)) == bank_before, "bank adapter logged no request for either invalid call (no HTTP made)")

        print("\n--- DoD 4: backend 404 becomes a safe error with no internal payload")
        err, _, text = await call(s, "get_account_summary", {"account_id": 9999})
        cid = CID_RE.search(text).group(1) if CID_RE.search(text) else ""
        check(err and "[NOT_FOUND]" in text and "account not found" not in text and "http" not in text.lower(),
              f"account 9999 -> {text.strip()[:110]}")
        check([e["status_code"] for e in by_cid(BANK_LOG, cid)] == [404] and
              [e["reason_code"] for e in by_cid(GW_LOG, cid)] == ["NOT_FOUND"],
              "same correlation ID in the gateway 'deny/NOT_FOUND' and bank '404' events")

    await with_gateway({}, main_session)

    print("\n--- DoD 4 + 3: gateway with a WRONG service token")
    async def wrong_token(s):
        err, _, text = await call(s, "get_account_summary", {"account_id": 1001})
        cid = CID_RE.search(text).group(1) if CID_RE.search(text) else ""
        check(err and "[UNAUTHORIZED]" in text, f"safe error: {text.strip()[:110]}")
        bank_latest = events(BANK_LOG)[-1]
        check(bank_latest["status_code"] == 403 and bank_latest["correlation_id"] != cid,
              "bank logged 403 under its OWN new ID: an unauthenticated caller cannot plant a correlation ID")
    await with_gateway({"BANK_READ_TOKEN": "w" * 40}, wrong_token)

    print("\n--- Fail closed on bad configuration: non-loopback plain-HTTP bank URL")
    async def bad_url(s):
        before = len(events(BANK_LOG))
        err, _, text = await call(s, "get_account_summary", {"account_id": 1001})
        check(err and "[INVALID_CONFIGURATION]" in text and len(events(BANK_LOG)) == before,
              f"refused before any request: {text.strip()[:100]}")
    await with_gateway({"BANK_READ_BASE_URL": "http://10.0.0.5:8765"}, bad_url)

    print("\n--- DoD 3: only an authenticated service header can set the correlation ID (direct HTTP)")
    supplied = str(uuid.uuid4())
    with httpx.Client(timeout=5, trust_env=False) as c:
        def echoed(headers):
            return c.get(BASE + "/internal/v1/accounts/1001", headers=headers).headers.get("X-Correlation-ID")
        check(echoed({"X-Correlation-ID": supplied}) != supplied, "no token + valid UUID -> header ignored, new ID issued")
        check(echoed({"X-Correlation-ID": supplied, "X-Internal-Service-Token": "x" * 40}) != supplied,
              "wrong token + valid UUID -> header ignored")
        check(echoed({"X-Correlation-ID": supplied, "X-Internal-Service-Token": TOKEN}) == supplied,
              "valid token + canonical UUID -> propagated")
        check(echoed({"X-Correlation-ID": supplied.upper(), "X-Internal-Service-Token": TOKEN}) == supplied,
              "valid token + upper-case UUID -> normalized to lower case and propagated (by design)")
        for bad in ("{" + supplied + "}", "not-a-uuid", supplied + "-extra", supplied.replace("-", "")):
            check(echoed({"X-Correlation-ID": bad, "X-Internal-Service-Token": TOKEN}) not in (bad, supplied),
                  f"valid token + non-canonical '{bad[:24]}…' -> replaced")


async def outage_phase() -> None:
    print("--- DoD 4: database outage becomes DEPENDENCY_UNAVAILABLE with no internal detail")
    async def s_fn(s):
        err, _, text = await call(s, "get_account_summary", {"account_id": 1001})
        cid = CID_RE.search(text).group(1) if CID_RE.search(text) else ""
        leaked = [w for w in ("psycopg", "connection", "5432", "db:", "OperationalError", "Traceback") if w in text]
        check(err and "[DEPENDENCY_UNAVAILABLE]" in text and not leaked, f"safe error: {text.strip()[:110]}")
        bank = wait_for_cid(BANK_LOG, cid)
        bank_ms = bank[0]["duration_ms"] if bank else None
        check([(e["status_code"], e["outcome"]) for e in bank] == [(503, "error")] and
              [e["reason_code"] for e in by_cid(GW_LOG, cid)] == ["DEPENDENCY_UNAVAILABLE"],
              f"bank 503/error ({bank_ms} ms) and gateway DEPENDENCY_UNAVAILABLE share one correlation ID")
    await with_gateway({}, s_fn)


def scan_phase() -> None:
    print("--- DoD 1 + 6: every audit line matches the strict schema and holds no sensitive data")
    lines = events(BANK_LOG) + events(GW_LOG)
    fields = set(AuditEvent.model_fields)
    bad_schema = 0
    for e in lines:
        try:
            AuditEvent.model_validate_json(json.dumps(e))
            bad_schema += set(e) != fields
        except Exception:
            bad_schema += 1
    check(bad_schema == 0, f"{len(lines)} audit events, all valid AuditEvent with exactly {len(fields)} fields")
    try:
        AuditEvent(correlation_id=uuid.uuid4(), component="bank_read", operation="http_read", outcome="allow",
                   reason_code="OK", status_code=200, duration_ms=1, account_id=1001)
        check(False, "AuditEvent rejected an unknown field (account_id)")
    except Exception:
        check(True, "AuditEvent rejects an unknown field (account_id=1001)")
    blob = "\n".join(json.dumps(e) for e in lines)
    secrets = [os.environ[k] for k in ("BANK_READ_TOKEN", "CURSOR_SIGNING_KEY") if os.environ.get(k)]
    secrets += [os.environ["BANK_READ_DSN"].split(":")[2].split("@")[0]]  # the reader password
    forbidden = {"service token / cursor key / DB password": any(s in blob for s in secrets),
                 "SQL text": bool(re.search(r"\b(SELECT|INSERT|UPDATE|DELETE)\b", blob)),
                 "URL or query string": bool(re.search(r"https?://|\?\w+=|/internal/", blob)),
                 "account data (names, balances)": bool(re.search(r"Synthetic|display_name|balance|997\.50|1000\.00", blob)),
                 "exception text": bool(re.search(r"Traceback|Error\(|psycopg", blob))}
    for what, found in forbidden.items():
        check(not found, f"no {what} in any audit line")
    counts: dict[str, int] = {}
    for e in lines:
        k = f"{e['component']}:{e['outcome']}:{e['reason_code']}"
        counts[k] = counts.get(k, 0) + 1
    print("\nAudit event counts:", json.dumps(dict(sorted(counts.items())), indent=1))


def main() -> None:
    phase = sys.argv[1] if len(sys.argv) > 1 else "normal"
    if phase == "scan":
        scan_phase()
    else:
        adapter = start_adapter()
        try:
            asyncio.run(normal_phase() if phase == "normal" else outage_phase())
        finally:
            adapter.terminate()
            adapter.wait(timeout=10)
    print(f"\nPhase '{phase}': {results.count(True)} PASS, {results.count(False)} FAIL")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
