"""Start the A4 bank adapter and record only whether caller credentials were separated."""
from __future__ import annotations

import json
import os
from pathlib import Path

import uvicorn
from bank_read.app import app

LOG = Path(os.environ.get("B2_BANK_SPY", "/tmp/b2-bank-spy.jsonl"))


async def spy(scope, receive, send):
    if scope["type"] == "http":
        headers = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
        record = {
            "path": scope.get("path"),
            "authorization_present": "authorization" in headers,
            "service_token_present": "x-internal-service-token" in headers,
        }
        with LOG.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record) + "\n")
    await app(scope, receive, send)


if __name__ == "__main__":
    LOG.write_text("", encoding="utf-8")
    uvicorn.run(spy, host="127.0.0.1", port=8765, access_log=False)
