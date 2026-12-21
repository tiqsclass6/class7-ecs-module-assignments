"""OPA adjudicates closure. Unavailable or inconsistent policy fails closed."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path

POLICY = Path(__file__).resolve().parents[1] / "policies" / "banking.rego"


class ClosureDenied(Exception):
    pass


def policy_sha256() -> str:
    if not POLICY.is_file():
        raise ClosureDenied("closure policy missing")
    return hashlib.sha256(POLICY.read_bytes()).hexdigest()


def _decide(account_id: int) -> bool:
    payload = {
        "principal": {
            "subject": "student01",
            "issuer": os.environ.get("MCP_ISSUER", "https://mcp-auth.seir-b3.internal/classroom"),
            "client_id": "classroom-observer",
            "scopes": ["banking:read"],
            "roles": ["ledger_observer"],
            "account_ids": [1001],
        },
        "request": {
            "tool": "get_account_summary",
            "account_id": account_id,
            "purpose": "investigation",
        },
    }
    if not POLICY.is_file():
        raise ClosureDenied("closure policy missing")
    try:
        completed = subprocess.run(
            ["opa", "eval", "--format", "json", "--stdin-input", "--data", str(POLICY), "data.seir.mcp.decision"],
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ClosureDenied("closure policy unavailable") from exc
    if completed.returncode != 0:
        raise ClosureDenied("closure policy unavailable")
    try:
        document = json.loads(completed.stdout)
        value = document["result"][0]["expressions"][0]["value"]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise ClosureDenied("closure policy invalid") from exc
    if not isinstance(value, dict) or type(value.get("allow")) is not bool:
        raise ClosureDenied("closure policy invalid")
    return value["allow"] is True


def _live_boundary() -> dict[str, bool] | None:
    # The B3 OPA sidecar listens on loopback only. Closure rechecks the live
    # gateway decision path instead of opening port 8181.
    if not os.environ.get("PRIVATE_MCP_URL"):
        return None
    from workflows.live_mcp import call_account_summary, mint_observer_token

    try:
        token = mint_observer_token()
        allowed = call_account_summary(token, 1001)
        denied = call_account_summary(token, 9999)
    except Exception as exc:
        raise ClosureDenied("live gateway closure check unavailable") from exc
    if token in allowed.text or token in denied.text:
        raise ClosureDenied("live gateway echoed the access token")
    if allowed.status_code != 200 or denied.status_code != 403:
        raise ClosureDenied("live gateway did not confirm the account boundary")
    return {"live_gateway_allow_1001": True, "live_gateway_deny_9999": True}


def adjudicate_closure() -> dict:
    # Closure is allowed only while the classroom principal can read 1001 and cannot read 9999.
    if _decide(1001) is not True or _decide(9999) is not False:
        raise ClosureDenied("OPA did not confirm the account boundary")
    receipt = {
        "local_policy_sha256": policy_sha256(),
        "local_allow_1001": True,
        "local_deny_9999": True,
        "sidecar_queried": False,
        "live_gateway_allow_1001": None,
        "live_gateway_deny_9999": None,
    }
    live = _live_boundary()
    if live is not None:
        receipt.update(live)
    return receipt
